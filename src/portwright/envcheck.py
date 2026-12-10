"""Separate environment/dependency failures from code-porting failures.

A QNX port attempt can fail for three very different reasons, and mixing them
wastes fixer iterations:

1. external-dependency -- a third-party dependency (header-only library, system
   library, git submodule) is absent from the QNX build environment entirely.
   Editing the project's own source cannot conjure the dependency; the honest
   moves are disabling the dependent feature (-D<FEATURE>=OFF style flags) or
   vendoring the dependency. A Find<Dep>.cmake FATAL_ERROR that fires 7 times in
   a row is this case, not a porting bug.
   CMake "set to NOTFOUND" variables (e.g. *_LIBRARY / *_INCLUDE_DIR) are a
   weaker, non-blocking external signal: they are produced by the project's own
   find_library/find_path logic in its CMakeLists.txt or included .cmake files,
   so a guarded QNX branch in that logic is a legitimate fix and the fixer is
   still allowed to attempt it. Only signals that cannot be fixed by editing
   the tree (absent Find module dependency, linker cannot locate -l<lib>)
   mark the attempt blocked.

2. platform-support -- the project's own build logic refuses the platform
   outright ("not yet available on QNX platform" style FATAL_ERROR from its
   platform switch). The fix is a guarded QNX branch in the project's platform
   dispatch, not a dependency hunt.

3. code-port -- ordinary compiler/linker diagnostics pointing inside the
   project tree (missing header, undeclared symbol, wrong platform guard).

Classification is purely generic: patterns are matched against parsed
diagnostics, never against project names.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from portwright.diagnostics import Diagnostic

CATEGORY_EXTERNAL = "external-dependency"
CATEGORY_PLATFORM = "platform-support"
CATEGORY_CODE_PORT = "code-port"

# Vendored dependencies commonly live in third_party/thirdparty/vendor/external/
# _deps subtrees, so those directories MUST stay searchable when looking for a
# header-only dependency inside the source tree. Only build outputs and VCS
# internals are skipped.
_SKIP_DIRS = {".git", "build"}

# CMake: "Could NOT find ZLIB" / "Could not find a package configuration file
# provided by \"libunwind\"" -> the dependency is simply absent.
_CMAKE_COULD_NOT_FIND_RE = re.compile(
    r"Could (?:NOT|not) find (?:a package configuration file provided by [\"']?)?[\w.\"'-]*?([A-Za-z][\w-]*)"
)

_CMAKE_FIND_MODULE_RE = re.compile(r"Find([A-Za-z][\w-]*)\.cmake")

# "The following variables are used in this project, but they are set to NOTFOUND."
# followed by variable names such as EXECINFO_LIBRARY / ZLIB_INCLUDE_DIR.
# Mixed-case module variables (e.g. Foo_INCLUDE_DIR from CMake's own
# FindBacktrace.cmake) must be caught too.
_CMAKE_NOTFOUND_RE = re.compile(r"set to NOTFOUND")
_CMAKE_NOTFOUND_VAR_RE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9_]*(?:_LIBRARY|_LIBRARIES|_LIB|_INCLUDE_DIR|_INCLUDE_DIRS|_INCLUDE|_EXE))\b"
)

# Call-stack line naming the sub-CMake file that ran the failing detection:
#   Build.cmake:107 (FIND_PACKAGE)
# CMake-shipped module paths (/usr/share/cmake-*/Modules/FindBacktrace.cmake)
# are excluded: they are not part of the project tree.
_CMAKE_CALL_STACK_FILE_RE = re.compile(
    r"^\s*(?P<file>[A-Za-z0-9_./-]+\.(?:cmake|txt)):(?P<line>\d+)\s*\(", re.M
)

# "used as include directory in directory <dir>" lines from the NOTFOUND summary;
# <dir> is usually the project root, so the detection logic hides in the .cmake
# files included from there.
_CMAKE_INCLUDE_DIR_USAGE_RE = re.compile(
    r"used as include directory in directory (?P<dir>.+)"
)

# Project build logic refuses the platform outright.
_PLATFORM_REFUSAL_RE = re.compile(
    r"not (?:yet )?available on|unsupported platform|is not (?:currently )?supported"
    r"|no support for|cannot build on|do not (?:support|build)",
    re.I,
)

# Linker cannot locate a library at all (different from an undefined reference,
# which usually means "link the right QNX system library").
_LD_CANNOT_FIND_RE = re.compile(r"cannot find (?:library for )?-l([\w.+*-]+)")

# Linux/glibc system libraries whose symbols live inside QNX libc/libsocket
# (never an absent third-party dependency; fixable by conditioning -l<lib> on NOT QNX).
_QNX_LIBC_BUILTINS = {"pthread", "dl", "rt", "util", "nsl", "resolv", "anl"}

# Find_path/find_library style failures captured in CMake messages.
_FIND_PATH_FAIL_RE = re.compile(
    r"find_path|find_library|find_package|Failed to locate|could not be found|NOTFOUND",
    re.I,
)


@dataclass(frozen=True)
class DependencyVerdict:
    """Outcome of separating environment failures from code-port failures."""

    category: str  # CATEGORY_EXTERNAL | CATEGORY_PLATFORM | CATEGORY_CODE_PORT
    missing: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()
    blocked: bool = False  # True: editing project source cannot fix it
    notfound_vars: tuple[str, ...] = ()  # CMake variables set to NOTFOUND (fixable in-tree)
    cmake_refs: tuple[tuple[str, int | None], ...] = ()  # sub-CMake files (and lines) named by the failure
    notes: tuple[str, ...] = field(default_factory=tuple)

    def hint(self) -> str:
        """Generic guidance injected into fixer context (no project names)."""
        if self.category == CATEGORY_EXTERNAL and self.blocked:
            deps = ", ".join(self.missing) or "an external dependency"
            return (
                f"ENVIRONMENT ISSUE, not a code-porting bug: external third-party dependency"
                f" ({deps}) is not present in the QNX build environment and is not vendored"
                " in the source tree. Editing source files cannot fix it. Prefer disabling the"
                " dependent feature via its existing CMake option, or vendoring the dependency;"
                " if neither exists, report the port as blocked on the missing dependency."
            )
        if self.category == CATEGORY_EXTERNAL and self.notfound_vars and not self.blocked:
            vars_ = ", ".join(self.notfound_vars)
            files = ", ".join(f"{f}" + (f" line {ln}" if ln else "") for f, ln in self.cmake_refs)
            location = f" The failing detection logic lives in: {files}." if files else ""
            return (
                f"The CMake variables {vars_} are set to NOTFOUND by the project's own detection"
                " logic (find_library/find_path calls in its CMakeLists.txt or included .cmake /"
                f" Find modules).{location} This is not a hard blocker: add a guarded QNX branch in"
                " that CMake logic (map the variable to a QNX system library, point it at a vendored"
                " copy, or relax the check, and adjust the related option(...) declarations) instead"
                " of hunting for an external package or reporting the port as blocked."
            )
        if self.category == CATEGORY_EXTERNAL:
            deps = ", ".join(self.missing) or "an external dependency"
            return (
                f"Possible environment issue around external dependency ({deps}): check whether"
                " it is vendored in the tree before editing Find-module hints; a QNX guarded"
                " feature-off branch may be the minimal fix."
            )
        if self.category == CATEGORY_PLATFORM:
            return (
                "The project's own build logic refuses this platform. Add a guarded branch for"
                " the QNX system in its platform dispatch (CMake or C preprocessor) rather than"
                " hunting for a missing dependency."
            )
        return ""


def _find_header_in_tree(source_root: Path | None, name: str) -> bool:
    """Return True if <name>.h/.hpp exists inside the source tree (vendored dep)."""
    if source_root is None:
        return False
    for suffix in (".hpp", ".h"):
        target = f"{name}{suffix}"
        for dirpath, dirnames, filenames in os.walk(source_root):
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            if target in filenames:
                return True
    return False


def _notfound_var_base(var: str) -> str:
    stem = var
    for suffix in ("_INCLUDE_DIRS", "_INCLUDE_DIR", "_INCLUDE", "_LIBRARIES", "_LIBRARY", "_LIB", "_EXE"):
        if stem.endswith(suffix):
            return stem[: -len(suffix)]
    return stem


def _collect_cmake_refs(
    diagnostics: list[Diagnostic], source_root: Path | None, notfound_vars: list[str]
) -> tuple[tuple[str, int | None], ...]:
    """Name the sub-CMake files the failure points at.

    Two evidence sources, both generic: CMake call-stack lines
    (`Build.cmake:107 (FIND_PACKAGE)`) and `used as include directory in
    directory <dir>` summaries, for which the .cmake files in <dir> that
    mention the NOTFOUND variable's base name are listed first.
    """
    refs: list[tuple[str, int | None]] = []
    seen: set[tuple[str, int | None]] = set()
    dirs: list[str] = []
    for d in diagnostics:
        blob = f"{d.file or ''}\n{d.message or ''}\n{d.raw or ''}"
        for m in _CMAKE_CALL_STACK_FILE_RE.finditer(blob):
            path = m.group("file")
            if "/Modules/" in path or path.startswith(("/usr/", "/opt/")):
                continue
            entry = (path, int(m.group("line")))
            if entry not in seen:
                seen.add(entry)
                refs.append(entry)
        for m in _CMAKE_INCLUDE_DIR_USAGE_RE.finditer(blob):
            dirs.append(m.group("dir").strip())

    if dirs and source_root is not None:
        root_res = source_root.resolve()
        bases = [_notfound_var_base(v).lower() for v in notfound_vars if _notfound_var_base(v)]
        for dir_str in dirs[:4]:
            cand = Path(dir_str)
            if not cand.is_absolute():
                cand = root_res / cand
            try:
                cand = cand.resolve()
                cand.relative_to(root_res)
            except (ValueError, OSError):
                continue
            if not cand.is_dir():
                continue

            def _hits(p: Path) -> int:
                try:
                    text = p.read_text(errors="replace").lower()
                except OSError:
                    return 0
                return sum(text.count(b) for b in bases)

            files = sorted(p for p in cand.iterdir() if p.suffix == ".cmake" and p.is_file())
            files.sort(key=lambda p: (-_hits(p), p.name))
            for p in files[:4]:
                entry = (str(p.relative_to(root_res)), None)
                if entry not in seen:
                    seen.add(entry)
                    refs.append(entry)
    return tuple(refs[:8])


def classify_failure(
    diagnostics: list[Diagnostic], source_root: Path | None = None
) -> DependencyVerdict:
    """Classify the dominant failure mode of a build attempt.

    Generic rules only: CMake dependency-hunt patterns, platform refusal
    messages, and in-tree compiler diagnostics. Never keyed on project names.
    """
    missing: list[str] = []
    evidence: list[str] = []
    notes: list[str] = []

    external_hits = 0
    notfound_hits = 0
    notfound_vars: list[str] = []
    platform_hits = 0
    code_hits = 0
    vendored_found: list[str] = []

    for d in diagnostics:
        blob = f"{d.file or ''}\n{d.message or ''}\n{d.raw or ''}"
        loc = f"{d.file or d.tool or 'build'}"

        for m in _CMAKE_FIND_MODULE_RE.finditer(blob):
            dep = m.group(1)
            external_hits += 1
            if dep not in missing:
                missing.append(dep)
                evidence.append(f"[{loc}] failing Find module for dependency '{dep}'")

        for m in _CMAKE_COULD_NOT_FIND_RE.finditer(d.message or ""):
            dep = m.group(1)
            if dep.lower() in {"library", "file", "path", "package", "program"}:
                continue
            external_hits += 1
            if dep not in missing:
                missing.append(dep)
                evidence.append(f"[{loc}] CMake could not find dependency '{dep}'")
            # "Could NOT find Foo (missing: Foo_INCLUDE_DIR)" names
            # the in-tree variable that holds the failure: the project's own
            # detection logic (sub-CMake files) can guard it for QNX, so this
            # stays a fixable notfound signal, not a hard block.
            for vm in _CMAKE_NOTFOUND_VAR_RE.finditer(f"{d.message or ''} {d.raw or ''}"):
                var = vm.group(1)
                notfound_hits += 1
                if var not in notfound_vars:
                    notfound_vars.append(var)
                    evidence.append(f"[{loc}] variable {var} named by a failed find (in-tree detection logic, editable)")

        if _CMAKE_NOTFOUND_RE.search(d.message or ""):
            var_matches = list(_CMAKE_NOTFOUND_VAR_RE.finditer(d.raw or d.message or ""))
            for m in var_matches:
                notfound_hits += 1
                if m.group(1) not in missing:
                    missing.append(m.group(1))
                if m.group(1) not in notfound_vars:
                    notfound_vars.append(m.group(1))
                    evidence.append(f"[{loc}] variable {m.group(1)} set to NOTFOUND (set by in-tree CMake detection logic, editable)")
            if not var_matches:
                notfound_hits += 1
                evidence.append(f"[{loc}] CMake variables set to NOTFOUND (in-tree detection logic)")

        if d.tool == "cmake" and _PLATFORM_REFUSAL_RE.search(d.message or ""):
            platform_hits += 1
            evidence.append(f"[{loc}] project build logic refuses the platform: {d.message[:120]}")

        if d.tool == "linker":
            m = _LD_CANNOT_FIND_RE.search(d.message or "")
            if m:
                lib = m.group(1)
                if lib in _QNX_LIBC_BUILTINS:
                    code_hits += 1
                    notes.append(f"linker flag -l{lib} is unnecessary on QNX (built into libc; code-fixable)")
                else:
                    external_hits += 1
                    if lib not in missing:
                        missing.append(lib)
                        evidence.append(f"[{loc}] linker cannot locate -l{lib}")

        if d.tool in ("compiler",) and d.file:
            code_hits += 1  # in-tree compiler diagnostic: ordinary porting work

        if d.tool in ("meson", "make", "configure") and d.file:
            code_hits += 1

    cmake_refs = _collect_cmake_refs(diagnostics, source_root, notfound_vars)

    # Vendored check flips some external hits into "path problem" (fixable by code).
    for dep in list(missing):
        candidate = dep.lower().lstrip("_")
        if candidate.endswith(("library", "libraries", "lib", "include_dir", "include_dirs", "include")):
            candidate = candidate.rsplit("_", 1)[0]
        if candidate and _find_header_in_tree(source_root, candidate):
            vendored_found.append(dep)
            notes.append(f"dependency '{dep}' appears vendored in the source tree (path problem, code-fixable)")

    for dep in vendored_found:
        missing.remove(dep)

    if platform_hits and not code_hits:
        return DependencyVerdict(
            category=CATEGORY_PLATFORM,
            evidence=tuple(evidence),
            blocked=False,
            notes=tuple(notes),
        )

    if (external_hits or notfound_hits) and not code_hits:
        # NOTFOUND variables come from the project's own find_library/find_path
        # logic in included .cmake files, so they alone never mark the attempt
        # blocked: the fixer may still add a guarded QNX branch there. A failed
        # find that names its NOTFOUND variable is the same fixable case even
        # when it also trips a "Could NOT find <dep>" external signal.
        blocked = external_hits > 0 and notfound_hits == 0 and not vendored_found
        return DependencyVerdict(
            category=CATEGORY_EXTERNAL,
            missing=tuple(missing),
            evidence=tuple(evidence),
            blocked=blocked,
            notfound_vars=tuple(notfound_vars),
            cmake_refs=cmake_refs,
            notes=tuple(notes),
        )

    if (external_hits or notfound_hits) and code_hits:
        return DependencyVerdict(
            category=CATEGORY_CODE_PORT,
            missing=tuple(missing),
            evidence=tuple(evidence),
            blocked=False,
            notfound_vars=tuple(notfound_vars),
            cmake_refs=cmake_refs,
            notes=tuple(notes) + ("mixed failure: in-tree code errors dominate; external signals recorded as context",),
        )

    if platform_hits:
        return DependencyVerdict(
            category=CATEGORY_PLATFORM,
            evidence=tuple(evidence),
            notes=tuple(notes),
        )

    return DependencyVerdict(
        category=CATEGORY_CODE_PORT,
        evidence=tuple(evidence),
        notes=tuple(notes),
    )
