"""Parse compiler, linker, CMake, and Make build logs into structured diagnostics."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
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

    def _add(diag: Diagnostic) -> None:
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

    idx = 0
    while idx < len(lines):
        line = lines[idx].rstrip()
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue

        # 1. CMake multi-line error block
        cmake_match = _CMAKE_ERROR_RE.match(stripped)
        if cmake_match:
            msg_parts = [cmake_match.group("message").strip()] if cmake_match.group("message") else []
            lookahead = idx + 1
            while lookahead < len(lines):
                nxt = lines[lookahead]
                if not nxt.strip():
                    break
                if _GCC_DIAG_RE.match(nxt.strip()) or _CMAKE_ERROR_RE.match(nxt.strip()):
                    break
                if nxt.startswith("  ") or not ":" in nxt[:40]:
                    msg_parts.append(nxt.strip())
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

        # 3. Linker missing library (`cannot find -lsocket`, `cannot find -ldl`, etc.)
        cannot_find_match = _LD_CANNOT_FIND_RE.search(stripped)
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

        # 4. Linker undefined reference (check before generic GCC regex because ld lines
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

        # 5. Linker multiple definition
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

        # 6. GCC / qcc / q++ compiler diagnostic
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

        # 7. Make target failure line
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

        idx += 1

    return results
