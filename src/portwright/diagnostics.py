"""Parse compiler, linker, CMake, Ninja, Meson, and Make build logs into structured diagnostics."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from typing import Any

# GCC / qcc / q++ standard diagnostic line:
#   path/to/file.cpp:42:10: fatal error: sys/epoll.h: No such file or directory
#   path/to/file.c:18:5: error: 'MAP_ANONYMOUS' undeclared [-Werror=...]
_GCC_DIAG_RE = re.compile(
    r"^(?P<file>[^:\n]+):(?P<line>\d+):(?:(?P<col>\d+):)?\s*"
    r"(?P<severity>fatal error|error|warning|note):\s*"
    r"(?P<message>.+?)(?:\s+\[(?P<code>-[^\]]+)\])?$"
)

# Linker undefined reference with object/source prefix:
#   /tmp/main.o: in function `main': main.cpp:(.text+0x15): undefined reference to `socket'
#   src/net.cpp:31: undefined reference to `std::__2::basic_string<...>'
_LD_UNDEF_FILE_RE = re.compile(
    r"^(?P<file>[^:\n]+?)(?::(?P<line>\d+)|:\([^)]+\))?:\s*"
    r"undefined reference to [`'](?P<symbol>[^'`]+)'"
)

_LD_UNDEF_BARE_RE = re.compile(
    r"undefined reference to [`'](?P<symbol>[^'`]+)'"
)

_LD_CANNOT_FIND_RE = re.compile(
    r"(?:^|\s)(?:[\w./+-]*ld|qcc|q\+\+):.*?cannot find (?P<lib>-l\S+)"
)

# Bare linker complaint without a driver prefix (some wrappers print only
# `cannot find -lpthread`).
_LD_CANNOT_FIND_BARE_RE = re.compile(r"^cannot find (?P<lib>-l\S+)")

_LD_MULTI_DEF_RE = re.compile(
    r"^(?:(?P<file>[^:\n]+):(?:\([^)]+\):)?\s*)?multiple definition of [`'](?P<symbol>[^'`]+)'"
)

_CMAKE_ERROR_RE = re.compile(
    r"^CMake Error(?:\s+at\s+(?P<file>[^:\n]+):(?P<line>\d+)(?:\s*\([^)]+\))?)?:\s*(?P<message>.*)$"
)

_MESON_ERROR_RE = re.compile(
    r"^(?P<file>[^:\n]+):(?P<line>\d+):(?P<col>\d+):\s*ERROR:\s*(?P<message>.+)$"
)

_MAKE_ERROR_RE = re.compile(
    r"^make(?:\[\d+\])?:\s*\*\*\*\s*\[(?P<file>[^:\]]+):(?P<line>\d+):[^\]]*\]\s*(?P<message>.+)$"
)

_NINJA_FAILED_RE = re.compile(
    r"^FAILED:\s*(?:\[code=\d+\]\s*)?(?P<target>.+?)\s*$"
)

_NINJA_PROGRESS_RE = re.compile(r"^\[\d+/\d+\]\s+")

_NINJA_ERROR_RE = re.compile(r"^ninja:\s*error:\s*(?P<message>.+)$")

_NINJA_STOPPED_RE = re.compile(r"^ninja:\s*build stopped:\s*(?P<message>.+)$")

_CONFIGURE_ERROR_RE = re.compile(r"^configure:\s*error:\s*(?P<message>.+)$")

_DRIVER_ERROR_RE = re.compile(
    r"^(?P<driver>(?:[\w./+-]*-)?(?:qcc|q\+\+|gcc|g\+\+|clang|clang\+\+|cc|c\+\+|ld|ar|ranlib|collect2)):"
    r"\s*(?P<severity>fatal error|error):\s*(?P<message>.+)$"
)

_AR_LD_ERROR_RE = re.compile(
    r"^(?P<driver>(?:[\w./+-]*-)?(?:ld|ar|ranlib)):\s*"
    r"(?P<message>(?:unrecognized|cannot |no input|relocation|incompatible|failed|creating|"
    r".+?:\s*(?:No such file|not found|truncated|file format not recognized|Error )).+)$"
)

# Archiver (ar/ranlib/libtool) object-not-found line inside a FAILED ninja block:
#   ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory
_MISSING_OBJ_RE = re.compile(
    r"(?P<obj>\S+\.o):\s*(?:No such file or directory|not found)", re.I
)


@dataclass(frozen=True)
class ArchiveMissingContext:
    """Evidence for a ninja archive step that failed on never-produced objects.

    When ninja stops on a static-library archive step because an object file is
    missing, the real cause is an earlier compile step (or a source that was
    never scheduled for compilation at all). This context preserves the
    verbatim compiler error lines that preceded the archive failure so log
    extracts and fixer prompts carry the root cause, not just `ar: ...: No
    such file or directory`.
    """

    target: str
    failed_block_line: int
    failed_block: tuple[str, ...]
    missing_objects: tuple[str, ...]
    compiler_errors: tuple[tuple[int, str], ...]
    object_sources: tuple[str, ...]

    @property
    def has_compiler_error(self) -> bool:
        return bool(self.compiler_errors)


def missing_objects_in_text(text: str) -> tuple[str, ...]:
    """Return unique `<obj>.o` paths reported as missing in `text` (archiver lines)."""
    return tuple(dict.fromkeys(m.group("obj") for m in _MISSING_OBJ_RE.finditer(text)))


def object_source_name(obj_path: str) -> str | None:
    """Derive the translation-unit source name from a CMake object path.

    `src/core/CMakeFiles/core.dir/array.cc.o` -> `array.cc`
    `CMakeFiles/demo.dir/src/net.cpp.o`        -> `src/net.cpp`
    Returns None for paths that do not look like a CMake object file.
    """
    p = obj_path.replace("\\", "/")
    base = p.rsplit("/", 1)[-1]
    if not base.endswith(".o"):
        return None
    # CMake keeps the source path after the `<target>.dir/` marker and appends
    # `.o`, so the source name is the marker tail minus the trailing `.o`.
    after_dir = p.rsplit(".dir/", 1)[-1] if ".dir/" in p else base
    return after_dir[: -len(".o")] or None


def _tu_matches_error(obj_source: str | None, error_file: str) -> bool:
    if not obj_source:
        return False
    err_base = error_file.replace("\\", "/").rsplit("/", 1)[-1]
    obj_base = obj_source.replace("\\", "/").rsplit("/", 1)[-1]
    return err_base == obj_base


def _iter_compiler_error_lines(log_text: str):
    for i, raw_line in enumerate(log_text.splitlines()):
        stripped = raw_line.strip()
        if not stripped:
            continue
        m = _GCC_DIAG_RE.match(stripped)
        if m and m.group("severity") in ("fatal error", "error"):
            yield i + 1, raw_line
            continue
        dm = _DRIVER_ERROR_RE.match(stripped)
        if dm and not dm.group("message").strip().isdigit():
            yield i + 1, raw_line


def archive_missing_context(log_text: str) -> ArchiveMissingContext | None:
    """Extract a ninja archive failure caused by missing objects, with the
    earlier compiler errors preserved verbatim.

    Returns None when the log contains no such archive failure (normal builds,
    plain compile errors, or link failures without missing objects).
    """
    lines = log_text.splitlines()
    compiler_errors_all = list(_iter_compiler_error_lines(log_text))
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        failed_match = _NINJA_FAILED_RE.match(stripped)
        if not failed_match:
            idx += 1
            continue
        # Collect the verbatim FAILED block (same block end rules as
        # parse_diagnostics: next progress/FAILED/ninja/cmake marker or 60 lines).
        block: list[str] = [stripped]
        j = idx + 1
        while j < len(lines) and len(block) < 60:
            nxt_s = lines[j].strip()
            if (
                _NINJA_PROGRESS_RE.match(nxt_s)
                or _NINJA_FAILED_RE.match(nxt_s)
                or _NINJA_ERROR_RE.match(nxt_s)
                or _NINJA_STOPPED_RE.match(nxt_s)
                or _CMAKE_ERROR_RE.match(nxt_s)
            ):
                break
            block.append(lines[j])
            j += 1
        block_text = "\n".join(block)
        missing = list(missing_objects_in_text(block_text))
        if missing:
            obj_sources = [s for s in (object_source_name(o) for o in missing) if s]
            tu_errors = [
                (ln, line)
                for ln, line in compiler_errors_all
                if ln - 1 < idx
                and any(_tu_matches_error(src, _GCC_DIAG_RE.match(line.strip()).group("file"))
                        if _GCC_DIAG_RE.match(line.strip()) else False
                        for src in obj_sources)
            ]
            if not tu_errors:
                tu_errors = [(ln, line) for ln, line in compiler_errors_all if ln - 1 < idx][:20]
            return ArchiveMissingContext(
                target=failed_match.group("target").strip(),
                failed_block_line=idx + 1,
                failed_block=tuple(block),
                missing_objects=tuple(missing),
                compiler_errors=tuple(tu_errors),
                object_sources=tuple(obj_sources),
            )
        idx = j if j > idx else idx + 1
    return None


@dataclass(frozen=True)
class Diagnostic:
    """Structured representation of a single build error or warning."""

    severity: str
    message: str
    file: str | None = None
    line: int | None = None
    column: int | None = None
    code: str | None = None
    tool: str = "compiler"
    symbol: str | None = None
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize diagnostic to a JSON/YAML-friendly dictionary."""
        return asdict(self)


def _is_top_level_diag(stripped: str) -> bool:
    return bool(
        stripped.startswith("-- Configuring")
        or _GCC_DIAG_RE.match(stripped)
        or _CMAKE_ERROR_RE.match(stripped)
        or _MESON_ERROR_RE.match(stripped)
        or _MAKE_ERROR_RE.match(stripped)
        or _NINJA_FAILED_RE.match(stripped)
        or _NINJA_ERROR_RE.match(stripped)
        or _NINJA_STOPPED_RE.match(stripped)
        or _CONFIGURE_ERROR_RE.match(stripped)
    )


def parse_diagnostics(log_text: str, include_notes: bool = False) -> list[Diagnostic]:
    """Parse raw compiler/linker/build-tool output into structured Diagnostic entries.

    Args:
        log_text: Combined stdout/stderr from a build invocation.
        include_notes: Whether to retain GCC/qcc `note:` lines as diagnostics.

    Returns:
        Deduplicated list of Diagnostic objects preserving order of appearance.
    """
    lines = log_text.splitlines()
    results: list[Diagnostic] = []
    seen: set[tuple[Any, ...]] = set()
    active_failed: dict[str, Any] | None = None
    ninja_stopped_line: str | None = None

    def _add(diag: Diagnostic) -> None:
        nonlocal active_failed
        if active_failed is not None and diag.severity in ("error", "fatal"):
            active_failed["had_error"] = True
            block_raw = "\n".join(active_failed["raw_lines"]).strip()
            if block_raw and block_raw != (diag.raw or "").strip():
                joined = f"{block_raw}\n{diag.raw}".strip()[-4000:]
                diag = replace(diag, raw=joined)
        key = (
            diag.severity,
            diag.file,
            diag.line,
            diag.column,
            diag.message,
            diag.tool,
            diag.symbol,
        )
        if key not in seen:
            seen.add(key)
            results.append(diag)

    def _flush_failed() -> None:
        nonlocal active_failed
        if active_failed is None:
            return
        if not active_failed["had_error"]:
            target = active_failed["target"]
            raw_block = "\n".join(active_failed["raw_lines"]).strip()
            _add(
                Diagnostic(
                    severity="error",
                    message=f"ninja target failed: {target}",
                    tool="ninja",
                    raw=raw_block,
                )
            )
        active_failed = None

    idx = 0
    while idx < len(lines):
        line = lines[idx].rstrip()
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue

        if active_failed is not None and (
            _NINJA_PROGRESS_RE.match(stripped)
            or _NINJA_FAILED_RE.match(stripped)
            or _NINJA_ERROR_RE.match(stripped)
            or _NINJA_STOPPED_RE.match(stripped)
            or _CMAKE_ERROR_RE.match(stripped)
        ):
            _flush_failed()

        # 1. CMake multi-line error block
        cmake_match = _CMAKE_ERROR_RE.match(stripped)
        if cmake_match:
            msg_parts = [cmake_match.group("message").strip()] if cmake_match.group("message") else []
            is_notfound = "set to NOTFOUND" in " ".join(msg_parts)
            lookahead = idx + 1
            while lookahead < len(lines):
                nxt = lines[lookahead]
                nxt_s = nxt.strip()
                if not nxt_s:
                    peek = lookahead + 1
                    while peek < len(lines) and not lines[peek].strip():
                        peek += 1
                    if peek >= len(lines):
                        break
                    peek_raw = lines[peek]
                    peek_s = peek_raw.strip()
                    if _is_top_level_diag(peek_s):
                        break
                    if (
                        peek_raw.startswith(("  ", "\t"))
                        or peek_s.startswith(("Call Stack", "Please set them"))
                        or (is_notfound and not peek_s.startswith("ninja:"))
                    ):
                        lookahead = peek
                        continue
                    break
                if _is_top_level_diag(nxt_s):
                    break
                if (
                    nxt.startswith(("  ", "\t"))
                    or nxt_s.startswith(("Call Stack", "Please set them"))
                    or is_notfound
                    or ":" not in nxt[:40]
                ):
                    msg_parts.append(nxt_s)
                    if "set to NOTFOUND" in nxt_s:
                        is_notfound = True
                    lookahead += 1
                else:
                    break
            _add(
                Diagnostic(
                    severity="error",
                    message=" ".join(part for part in msg_parts if part) or "CMake Error",
                    file=cmake_match.group("file"),
                    line=int(cmake_match.group("line")) if cmake_match.group("line") else None,
                    tool="cmake",
                    raw="\n".join(lines[idx:lookahead]).strip(),
                )
            )
            idx = lookahead
            continue

        # 2. Meson error line
        meson_match = _MESON_ERROR_RE.match(stripped)
        if meson_match:
            _add(
                Diagnostic(
                    severity="error",
                    message=meson_match.group("message").strip(),
                    file=meson_match.group("file"),
                    line=int(meson_match.group("line")),
                    column=int(meson_match.group("col")),
                    tool="meson",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 3. Ninja FAILED: target header
        ninja_failed_match = _NINJA_FAILED_RE.match(stripped)
        if ninja_failed_match:
            _flush_failed()
            active_failed = {
                "target": ninja_failed_match.group("target").strip(),
                "raw_lines": [stripped],
                "had_error": False,
            }
            idx += 1
            continue

        # 4. Ninja fatal error line (e.g. missing build.ninja)
        ninja_err_match = _NINJA_ERROR_RE.match(stripped)
        if ninja_err_match:
            _add(
                Diagnostic(
                    severity="error",
                    message=ninja_err_match.group("message").strip(),
                    tool="ninja",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        ninja_stopped_match = _NINJA_STOPPED_RE.match(stripped)
        if ninja_stopped_match:
            ninja_stopped_line = stripped
            idx += 1
            continue

        # 5. Autotools configure error
        cfg_err_match = _CONFIGURE_ERROR_RE.match(stripped)
        if cfg_err_match:
            _add(
                Diagnostic(
                    severity="error",
                    message=cfg_err_match.group("message").strip(),
                    tool="configure",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 6. Linker missing library (`cannot find -lsocket`, `cannot find -ldl`, etc.)
        cannot_find_match = _LD_CANNOT_FIND_RE.search(stripped) or _LD_CANNOT_FIND_BARE_RE.match(
            stripped
        )
        if cannot_find_match:
            lib = cannot_find_match.group("lib")
            _add(
                Diagnostic(
                    severity="error",
                    message=f"cannot find {lib}",
                    tool="linker",
                    symbol=lib,
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 7. Linker undefined reference (check before generic GCC regex because ld lines
        #    also contain `file:line:` prefixes)
        undef_file_match = _LD_UNDEF_FILE_RE.search(stripped)
        if undef_file_match:
            sym = undef_file_match.group("symbol")
            file_part = undef_file_match.group("file")
            # Ignore `in function ...` prefix if captured inside file_part
            if ": in function " in file_part:
                file_part = file_part.split(": in function ", 1)[0]
            _add(
                Diagnostic(
                    severity="error",
                    message=f"undefined reference to `{sym}'",
                    file=file_part or None,
                    line=int(undef_file_match.group("line"))
                    if undef_file_match.group("line")
                    else None,
                    tool="linker",
                    symbol=sym,
                    raw=stripped,
                )
            )
            idx += 1
            continue

        undef_bare_match = _LD_UNDEF_BARE_RE.search(stripped)
        if undef_bare_match:
            sym = undef_bare_match.group("symbol")
            _add(
                Diagnostic(
                    severity="error",
                    message=f"undefined reference to `{sym}'",
                    tool="linker",
                    symbol=sym,
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 8. Linker multiple definition
        multi_match = _LD_MULTI_DEF_RE.search(stripped)
        if multi_match:
            sym = multi_match.group("symbol")
            _add(
                Diagnostic(
                    severity="error",
                    message=f"multiple definition of `{sym}'",
                    file=multi_match.group("file"),
                    tool="linker",
                    symbol=sym,
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 9. GCC / qcc / q++ compiler diagnostic
        gcc_match = _GCC_DIAG_RE.match(stripped)
        if gcc_match:
            severity = gcc_match.group("severity")
            if severity == "note" and not include_notes:
                idx += 1
                continue
            normalized_sev = "error" if severity == "fatal error" else severity
            _add(
                Diagnostic(
                    severity=normalized_sev,
                    message=gcc_match.group("message").strip(),
                    file=gcc_match.group("file"),
                    line=int(gcc_match.group("line")),
                    column=int(gcc_match.group("col")) if gcc_match.group("col") else None,
                    code=gcc_match.group("code"),
                    tool="compiler",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 10. Compiler/linker/archiver driver errors without file:line (ignore bare numeric exit codes like `qcc: error: 12`)
        driver_match = _DRIVER_ERROR_RE.match(stripped)
        if driver_match:
            msg = driver_match.group("message").strip()
            if not msg.isdigit():
                drv = driver_match.group("driver")
                drv_base = drv.rsplit("/", 1)[-1].rsplit("-", 1)[-1]
                tool = "linker" if drv_base in ("ld", "collect2") else "compiler"
                _add(
                    Diagnostic(
                        severity="error",
                        message=msg,
                        tool=tool,
                        raw=stripped,
                    )
                )
            idx += 1
            continue

        ar_ld_match = _AR_LD_ERROR_RE.match(stripped)
        if ar_ld_match:
            drv = ar_ld_match.group("driver")
            drv_base = drv.rsplit("/", 1)[-1].rsplit("-", 1)[-1]
            _add(
                Diagnostic(
                    severity="error",
                    message=ar_ld_match.group("message").strip(),
                    tool="linker" if drv_base == "ld" else "archiver",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        # 11. Make target failure line
        make_match = _MAKE_ERROR_RE.match(stripped)
        if make_match:
            _add(
                Diagnostic(
                    severity="error",
                    message=make_match.group("message").strip(),
                    file=make_match.group("file"),
                    line=int(make_match.group("line")),
                    tool="make",
                    raw=stripped,
                )
            )
            idx += 1
            continue

        if active_failed is not None and len(active_failed["raw_lines"]) < 60:
            active_failed["raw_lines"].append(stripped)

        idx += 1

    _flush_failed()

    if ninja_stopped_line and not any(d.severity in ("error", "fatal") for d in results):
        _add(
            Diagnostic(
                severity="error",
                message=ninja_stopped_line,
                tool="ninja",
                raw=ninja_stopped_line,
            )
        )

    return results
