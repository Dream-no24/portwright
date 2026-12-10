"""portwright autoport: build -> classify -> patch -> rebuild loop for QNX SDP 8.0.

Starts from an unmodified upstream tree. Every edit is produced by a recipe tied to a
rule in rules/qnx80.yaml (error-driven) or to a static "runtime hazard" scan (code that
compiles on QNX but misbehaves at run time, e.g. /proc/self/exe). Remaining errors with no
recipe are handed to an optional LLM provider (PORTWRIGHT_LLM=gemini + GEMINI_API_KEY);
without it they are reported as unresolved. Nothing is pushed anywhere.

Usage:
  python -m portwright.autoport --src DIR --build "cmake ... && cmake --build ..." \
      --out OUTDIR [--max-iter 6]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from portwright.diagnostics import Diagnostic, parse_diagnostics
from portwright.envcheck import CATEGORY_EXTERNAL, classify_failure
from portwright.rules import RuleKnowledgeBase
from portwright import llmfix as llm

SRC_EXT = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".ipp", ".inl"}
SKIP_DIRS = {".git", "build", "_deps", "third_party", "thirdparty", "vendor", "external"}

GNU_SOURCE_GUARD = (
    "#if defined(__QNX__) && !defined(_GNU_SOURCE)\n"
    "// QNX SDP 8.0 <unwind.h> declares _Unwind_Backtrace only under _GNU_SOURCE (portwright: qnx-unwind-gnu-source)\n"
    "#define _GNU_SOURCE\n"
    "#endif\n"
)

SELF_EXE_HELPER = """#if defined(__QNX__)
// portwright (qnx-proc-self-exe): QNX has no /proc/self/exe symlink; /proc/self/exefile holds the path as text
#include <stdio.h>
#include <sys/types.h>
static inline ssize_t portwright_readlink_self_exe(char* buf, size_t n) {
    FILE* f = fopen("/proc/self/exefile", "r");
    if(!f) return -1;
    size_t r = fread(buf, 1, n, f);
    fclose(f);
    while(r > 0 && (buf[r - 1] == '\\n' || buf[r - 1] == '\\0')) r--;
    return r > 0 ? (ssize_t)r : -1;
}
#else
#define portwright_readlink_self_exe(b, n) readlink("/proc/self/exe", (b), (n))
#endif
"""

PROC_MAPS_HELPER = """#if defined(__QNX__)
// portwright (qnx-proc-self-maps): QNX has no /proc/self/maps; build a Linux-format copy from /proc/self/pmap (CSV)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static inline const char* portwright_proc_self_maps(void) {
    static char path[64];
    snprintf(path, sizeof(path), "/tmp/portwright-maps-%d", (int)getpid());
    FILE* in = fopen("/proc/self/pmap", "r");
    FILE* out = fopen(path, "w");
    if(!in || !out) { if(in) fclose(in); if(out) fclose(out); return "/proc/self/pmap"; }
    char line[1024];
    if(fgets(line, sizeof(line), in)) { /* header */ }
    while(fgets(line, sizeof(line), in)) {
        unsigned long long f[4] = {0, 0, 0, 0};
        char* p = line;
        for(int i = 0; i < 4 && p; i++) { f[i] = strtoull(p, NULL, 16); p = strchr(p, ','); if(p) p++; }
        char* name = strrchr(line, ',');
        name = name ? name + 1 : (char*)"";
        name[strcspn(name, "\\r\\n")] = 0;
        fprintf(out, "%llx-%llx %c%c%cp 00000000 00:00 0 %s\\n", f[0], f[0] + f[1],
                (f[3] & 1) ? 'r' : '-', (f[3] & 2) ? 'w' : '-', (f[3] & 4) ? 'x' : '-', name);
    }
    fclose(in); fclose(out);
    return path;
}
#else
#define portwright_proc_self_maps() "/proc/self/maps"
#endif
"""


@dataclass
class Edit:
    rule: str
    file: str
    what: str


@dataclass
class Iteration:
    n: int
    rc: int
    seconds: float
    errors: int
    rules: list[str] = field(default_factory=list)
    edits: list[dict] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)


def source_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if Path(fn).suffix in SRC_EXT:
                yield Path(dirpath) / fn


def _insert_after_last_include_before(text: str, pos: int, block: str) -> str:
    head = text[:pos]
    m = None
    for m in re.finditer(r"^[ \t]*#[ \t]*include[^\n]*\n", head, flags=re.M):
        pass
    at = m.end() if m else 0
    return text[:at] + block + text[at:]


class Patcher:
    def __init__(self, root: Path):
        self.root = root
        self.edits: list[Edit] = []

    def _rw(self, path: Path, fn, rule: str, what: str) -> bool:
        old = path.read_text(errors="replace")
        new = fn(old)
        if new != old:
            path.write_text(new)
            self.edits.append(Edit(rule, str(path.relative_to(self.root)), what))
            return True
        return False

    def _resolve(self, f: str | None) -> Path | None:
        if not f:
            return None
        p = Path(f)
        if not p.is_absolute():
            p = self.root / p
        try:
            p = p.resolve()
            p.relative_to(self.root.resolve())
        except (ValueError, OSError):
            return None
        return p if p.exists() else None

    # --- error-driven recipes -------------------------------------------------
    def unexpected_platform(self, diag) -> bool:
        path = self._resolve(diag.file)
        if not path:
            return False

        def fix(t: str) -> str:
            pat = re.compile(r"^([ \t]*#[ \t]*(?:el)?if[ \t]+defined[ \t]*\(?[ \t]*__linux(?:__)?[ \t]*\)?)([^\n]*)$", re.M)
            def sub(m):
                if "__QNX__" in m.group(0):
                    return m.group(0)
                return m.group(1) + " || defined(__QNX__)" + m.group(2)
            return pat.sub(sub, t, count=1)
        return self._rw(path, fix, "qnx-unexpected-platform", "treat __QNX__ like __linux (ELF + POSIX) in the platform switch")

    def unwind_gnu_source(self, _diag=None) -> bool:
        changed = False
        for p in list(source_files(self.root)):
            def fix(t: str) -> str:
                if "<unwind.h>" not in t or "portwright: qnx-unwind-gnu-source" in t:
                    return t
                i = t.index("#include <unwind.h>") if "#include <unwind.h>" in t else None
                if i is None:
                    return t
                # put the guard at the top of the file so it precedes every system header
                first = re.search(r"^[ \t]*#[ \t]*(include|if|ifdef|ifndef|define)", t, re.M)
                at = first.start() if first else 0
                if t[at:].startswith("#ifndef") or t[at:].startswith("#ifdef"):
                    nl = t.find("\n", at)
                    # keep include guards / feature #ifdef first, insert right after
                    at = nl + 1
                    if t[at:].startswith("#define"):
                        at = t.find("\n", at) + 1
                return t[:at] + GNU_SOURCE_GUARD + t[at:]
            changed |= self._rw(p, fix, "qnx-unwind-gnu-source", "define _GNU_SOURCE before <unwind.h> on QNX")
        return changed

    def _header_swap(self, header: str, qnx_header: str, rule: str) -> bool:
        changed = False
        for p in list(source_files(self.root)):
            def fix(t: str) -> str:
                pat = re.compile(r"^([ \t]*)#[ \t]*include[ \t]*<" + re.escape(header) + r">([^\n]*)$", re.M)
                if f"<{qnx_header}>" in t:
                    return t
                return pat.sub(lambda m: f"{m.group(1)}#if defined(__QNX__)\n{m.group(1)}#include <{qnx_header}>\n"
                               f"{m.group(1)}#else\n{m.group(1)}#include <{header}>{m.group(2)}\n{m.group(1)}#endif", t)
            changed |= self._rw(p, fix, rule, f"use <{qnx_header}> on QNX instead of <{header}>")
        return changed

    def link_h(self, _d=None) -> bool:
        return self._header_swap("link.h", "sys/link.h", "qnx-link-h-location")

    def elf_h(self, _d=None) -> bool:
        return self._header_swap("elf.h", "sys/elf.h", "qnx-elf-h-location")

    def _top_cmake(self) -> Path | None:
        top = self.root / "CMakeLists.txt"
        if top.exists():
            return top
        cands = [p for p in sorted(self.root.rglob("CMakeLists.txt"))
                 if not any(s in p.parts for s in SKIP_DIRS)
                 and "windows" not in str(p).lower()
                 and re.search(r"^[ \t]*project\s*\(", p.read_text(errors="replace"), re.M | re.I)]
        cands.sort(key=lambda p: (0 if "posix-h4" in str(p).lower() else 1 if "posix" in str(p).lower() else 2, len(p.parts), len(str(p)), str(p)))
        return cands[0] if cands else None

    def link_socket(self, _d=None) -> bool:
        top = self._top_cmake()
        if not top:
            return False
        def fix(t: str) -> str:
            if "portwright: qnx-missing-lsocket" in t:
                return t
            m = re.search(r"^[ \t]*project[ \t]*\([^)]*\)[^\n]*\n", t, re.M | re.I)
            if not m:
                return t
            block = ("# portwright: qnx-missing-lsocket - BSD socket API lives in libsocket on QNX\n"
                     "if(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n  link_libraries(socket)\nendif()\n")
            return t[:m.end()] + block + t[m.end():]
        return self._rw(top, fix, "qnx-missing-lsocket", f"link libsocket on QNX ({top.relative_to(self.root)})")

    def _cmake_qnx_block(self, rule: str, comment: str, body: str, what: str) -> bool:
        top = self._top_cmake()
        if not top:
            return False
        def fix(t: str) -> str:
            if f"portwright: {rule}" in t:
                return t
            m = re.search(r"^[ \t]*project[ \t]*\([^)]*\)[^\n]*\n", t, re.M | re.I)
            if not m:
                return t
            block = f"# portwright: {rule} - {comment}\nif(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n  {body}\nendif()\n"
            return t[:m.end()] + block + t[m.end():]
        return self._rw(top, fix, rule, what)

    def link_libm(self, _d=None) -> bool:
        return self._cmake_qnx_block("qnx-link-libm", "math helpers live in libm on QNX", "link_libraries(m)", "link libm on QNX (top-level CMakeLists)")

    def sys_syslog_h(self, _d=None) -> bool:
        return self._header_swap("sys/syslog.h", "syslog.h", "qnx-sys-syslog-h")

    def sys_errno_h(self, _d=None) -> bool:
        return self._header_swap("sys/errno.h", "errno.h", "qnx-sys-errno-h")

    def _cmake_files_for_libc_rules(self) -> list[Path]:
        cands: list[Path] = []
        for pat in ("CMakeLists.txt", "*.cmake"):
            for p in sorted(self.root.rglob(pat)):
                if p.is_file() and not any(s in p.parts for s in SKIP_DIRS):
                    cands.append(p)
        seen: set[Path] = set()
        unique: list[Path] = []
        for p in cands:
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                unique.append(p)
        return unique

    def dl_pthread_in_libc(self, _d=None) -> bool:
        # Generic across the whole tree (library and TEST subdirectories alike):
        # condition link_libraries/target_link_libraries entries and bare
        # -lpthread/-ldl/-lrt linker flags on NOT QNX; pthread, dl and rt live
        # inside libc on QNX, so the flags must simply not be passed there.
        # Token boundaries are whitespace, parentheses or quotes only, so a path
        # component (/opt/pthread, -I/x/dl) or hyphenated flag (-pthread, foo-dl)
        # is never treated as a library name and stays untouched.
        tok_l, tok_r = r"(?<=[\s(\"])", r"(?=[\s)\"])"
        flag_re = re.compile(tok_l + r"-(?:lpthread|ldl|lrt)" + tok_r + r"[ \t]?")
        # Bare library names are only meaningful as link_libraries() items.
        bare_re = re.compile(tok_l + r"(?:pthread|dl)" + tok_r + r"[ \t]?")
        call_re = re.compile(
            r"^([ \t]*)((?:target_)?link_libraries[ \t]*\([^)\n]*\))([^\n]*)$", re.M
        )
        flag_cmd_re = re.compile(
            r"^([ \t]*)(\w*(?:compile|link)_options[ \t]*\([^)\n]*\)|set[ \t]*\(\s*CMAKE_\w*FLAGS[^)\n]*\))([^\n]*)$", re.M | re.I
        )

        scope_kw = {"PRIVATE", "PUBLIC", "INTERFACE", "LINK_PRIVATE", "LINK_PUBLIC", "BEFORE"}
        arg_call_re = re.compile(r"^(\w+)([ \t]*)\(([^)]*)\)(.*)$", re.S)
        tok_re = re.compile(r'"[^"]*"|\S+')
        # Calls whose arguments are a plain item list (optionally with scope keywords).
        list_call_re = re.compile(r"(?:target_)?(?:link_libraries|link_options|compile_options)$|add_(?:link|compile)_options$", re.I)

        def is_link_call(call: str) -> bool:
            return bool(re.match(r"(?:target_)?link_libraries\b", call))

        def split_call(call: str):
            m = arg_call_re.match(call)
            if not m or not list_call_re.match(m.group(1)):
                return None
            name = m.group(1)
            toks = tok_re.findall(m.group(3))
            head = toks[:1] if name.lower().startswith("target_") else []
            return name, m.group(2), head, toks[len(head):], m.group(4)

        def tidy_items(call: str) -> str:
            # After removal: drop empty "" items and scope keywords (PRIVATE/PUBLIC/...)
            # that no longer have any item behind them.
            parts = split_call(call)
            if not parts:
                return call
            name, sp, head, items, tail = parts
            items = [i for i in items if i != '""']
            kept = [
                it for n, it in enumerate(items)
                if not (it in scope_kw and (n + 1 == len(items) or items[n + 1] in scope_kw))
            ]
            return f"{name}{sp}({' '.join(head + kept)}){tail}"

        def strip_flags(call: str) -> str:
            stripped = flag_re.sub("", call)
            if is_link_call(stripped):
                stripped = bare_re.sub("", stripped)
            stripped = re.sub(r"[ \t]+", " ", stripped).replace("( ", "(").replace(" )", ")")
            stripped = stripped.replace(' ")', '")').replace(' " ', '" ')
            stripped = stripped.strip()
            if not stripped:
                return call
            return tidy_items(stripped) if stripped != call else call

        def empty_link_call(call: str) -> bool:
            # link_libraries()/target_link_libraries(t [PRIVATE])/add_link_options()/
            # target_link_options(t PRIVATE)/add_compile_options()/set(CMAKE_*_FLAGS "")
            # with nothing left: drop the call on QNX instead of emitting it.
            parts = split_call(call)
            if parts:
                return all(i in scope_kw or i == '""' for i in parts[3])
            m = re.match(r"set[ \t]*\(\s*CMAKE_\w*FLAGS\s+((?:\"\"\s*)*)\)", call, re.I)
            return bool(m)

        changed = False
        for path in self._cmake_files_for_libc_rules():
            def fix(t: str) -> str:
                if "portwright: qnx-dl-pthread-in-libc" in t:
                    return t

                def sub(m: re.Match) -> str:
                    indent, call, rest = m.group(1), m.group(2), m.group(3)
                    qnx_call = strip_flags(call)
                    if qnx_call == call:
                        return m.group(0)
                    header = f"{indent}# portwright: qnx-dl-pthread-in-libc - pthread/dl/rt are built into libc on QNX\n"
                    if empty_link_call(qnx_call):
                        return f"{header}{indent}if(NOT CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n{indent}  {call}\n{indent}endif(){rest}"
                    return (
                        f"{header}{indent}if(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n{indent}  {qnx_call}\n"
                        f"{indent}else()\n{indent}  {call}\n{indent}endif(){rest}"
                    )

                new = call_re.sub(sub, t)
                new = flag_cmd_re.sub(sub, new)
                return new

            changed |= self._rw(path, fix, "qnx-dl-pthread-in-libc", f"omit -lpthread/-ldl/-lrt on QNX ({path.relative_to(self.root)})")
        return changed

    def termios_crtscts(self, diag=None) -> bool:
        guard = (
            "#if defined(__QNX__) && !defined(CRTSCTS)\n"
            "/* portwright: qnx-termios-crtscts: QNX <termios.h> uses IHFLOW | OHFLOW */\n"
            "#define CRTSCTS (IHFLOW | OHFLOW)\n"
            "#endif\n"
        )
        targets = [p for p in [self._resolve(getattr(diag, "file", None))] if p] or list(source_files(self.root))
        changed = False
        for p in targets:
            def fix(t: str) -> str:
                if "portwright: qnx-termios-crtscts" in t or "CRTSCTS" not in t:
                    return t
                m = re.search(r"^[ \t]*#[ \t]*include[ \t]*<termios\.h>[^\n]*\n", t, re.M)
                if not m:
                    return t
                return t[:m.end()] + guard + t[m.end():]
            changed |= self._rw(p, fix, "qnx-termios-crtscts", "map CRTSCTS to QNX IHFLOW|OHFLOW after <termios.h>")
        return changed

    def freebsd_netif_guard(self, diag=None) -> bool:
        path = self._resolve(getattr(diag, "file", None))
        if not path:
            return False
        def fix(t: str) -> str:
            pat = re.compile(r"defined\(__FreeBSD__\)(?![^\n]*__QNX__)")
            return pat.sub("defined(__FreeBSD__) || defined(__QNX__)", t)
        return self._rw(path, fix, "qnx-freebsd-netif-guard", "include __QNX__ in FreeBSD io-sock network guards")

    def link_regex(self, _d=None) -> bool:
        return self._cmake_qnx_block("qnx-missing-lregex", "POSIX regex lives in libregex on QNX",
                                     "link_libraries(regex)", "link libregex on QNX (top-level CMakeLists)")

    def netbyte(self, _d=None) -> bool:
        return self._cmake_qnx_block("qnx-endian-netbyte", "htobe32/be32toh & co. are declared in <net/netbyte.h> on QNX",
                                     "add_compile_options(-include net/netbyte.h)",
                                     "make <net/netbyte.h> visible on QNX (top-level CMakeLists)")

    def qnx_source(self, _d=None) -> bool:
        top = self.root / "CMakeLists.txt"
        if not top.exists():
            return False
        probe = "  list(APPEND CMAKE_REQUIRED_DEFINITIONS -D_QNX_SOURCE)  # configure-time symbol checks must see the same API\n"
        def fix(t: str) -> str:
            if "portwright: qnx-feature-test-macros" in t:
                if "CMAKE_REQUIRED_DEFINITIONS -D_QNX_SOURCE" not in t:
                    t = t.replace("  add_compile_definitions(_QNX_SOURCE)\n", "  add_compile_definitions(_QNX_SOURCE)\n" + probe, 1)
                return t
            m = re.search(r"^[ \t]*project[ \t]*\([^)]*\)[^\n]*\n", t, re.M | re.I)
            if not m:
                return t
            block = ("# portwright: qnx-feature-test-macros - expose the full POSIX/QNX API under strict -std modes\n"
                     "if(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n  add_compile_definitions(_QNX_SOURCE)\n" + probe + "endif()\n")
            return t[:m.end()] + block + t[m.end():]
        return self._rw(top, fix, "qnx-feature-test-macros", "define _QNX_SOURCE on QNX (top-level CMakeLists)")

    # --- static runtime-hazard recipes --------------------------------------
    def proc_self_exe(self) -> bool:
        changed = False
        call = re.compile(r'readlink\s*\(\s*"/proc/self/exe"\s*,')
        for p in list(source_files(self.root)):
            def fix(t: str) -> str:
                m = call.search(t)
                if not m or "portwright_readlink_self_exe(char" in t:
                    return t
                t = call.sub("portwright_readlink_self_exe(", t)
                m = re.search(r"portwright_readlink_self_exe\(", t)
                return _insert_after_last_include_before(t, m.start(), SELF_EXE_HELPER)
            changed |= self._rw(p, fix, "qnx-proc-self-exe", "read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX")
        return changed

    def proc_self_maps(self) -> bool:
        changed = False
        lit = re.compile(r'"/proc/self/maps"')
        for p in list(source_files(self.root)):
            def fix(t: str) -> str:
                if not lit.search(t) or "portwright_proc_self_maps(void)" in t:
                    return t
                # only rewrite code, not comments: skip lines starting with //
                out = []
                for line in t.split("\n"):
                    s = line.lstrip()
                    out.append(line if s.startswith("//") or s.startswith("*") else lit.sub("portwright_proc_self_maps()", line))
                t2 = "\n".join(out)
                if t2 == t:
                    return t
                m = t2.find("portwright_proc_self_maps()")
                return _insert_after_last_include_before(t2, m, PROC_MAPS_HELPER)
            changed |= self._rw(p, fix, "qnx-proc-self-maps", "generate Linux-format maps from /proc/self/pmap on QNX")
        return changed


RECIPES = {
    "qnx-unexpected-platform": "unexpected_platform",
    "qnx-unwind-gnu-source": "unwind_gnu_source",
    "qnx-link-h-location": "link_h",
    "qnx-elf-h-location": "elf_h",
    "qnx-missing-lsocket": "link_socket",
    "qnx-feature-test-macros": "qnx_source",
    "qnx-probe-feature-macros": "qnx_source",
    "qnx-missing-lregex": "link_regex",
    "qnx-endian-netbyte": "netbyte",
    "qnx-link-libm": "link_libm",
    "qnx-sys-syslog-h": "sys_syslog_h",
    "qnx-sys-errno-h": "sys_errno_h",
    "qnx-termios-crtscts": "termios_crtscts",
    "qnx-freebsd-netif-guard": "freebsd_netif_guard",
    "qnx-dl-pthread-in-libc": "dl_pthread_in_libc",
}


def run_build(cmd: str, cwd: Path, log: Path) -> tuple[int, str, float]:
    t0 = time.time()
    p = subprocess.run(["bash", "-lc", cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    log.write_text(p.stdout)
    return p.returncode, p.stdout, time.time() - t0


def _collect_diagnostics(src: Path, rc: int, text: str) -> list[Diagnostic]:
    parsed = parse_diagnostics(text)
    diags = [d for d in parsed if d.severity in ("error", "fatal")]
    if rc != 0 and not diags:
        diags = parsed
    if rc != 0:
        cfg_log = src / "build-configure.log"
        if cfg_log.is_file() and (not diags or any(d.tool in ("cmake", "ninja") for d in diags)):
            cfg_diags = [d for d in parse_diagnostics(cfg_log.read_text(errors="replace")) if d.severity in ("error", "fatal")]
            if cfg_diags:
                merged: list[Diagnostic] = list(cfg_diags)
                for d in diags:
                    if d.tool == "cmake" and any(c.message.startswith(d.message) and len(c.message) > len(d.message) for c in cfg_diags):
                        continue
                    if d not in merged:
                        merged.append(d)
                diags = merged
        if not diags:
            tail = [ln for ln in text.splitlines()[-25:] if ln.strip()]
            if tail:
                diags = [Diagnostic(severity="error", message=tail[-1].strip()[:200], tool="build", raw="\n".join(tail))]
    return diags


def autoport(src: Path, build: str, out: Path, max_iter: int = 6) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    kb = RuleKnowledgeBase.from_yaml()
    off = {x.strip() for x in os.environ.get("PORTWRIGHT_DISABLE_RULES", "").split(",") if x.strip()}
    if off:  # ablation: pretend these rules were never learned
        kb = RuleKnowledgeBase(kb.version, [r for r in kb.rules if r.id not in off])
    pt = Patcher(src)
    its: list[Iteration] = []
    static_done = False
    llm_records: list[dict] = []
    pending: dict | None = None
    prev_errors: int | None = None
    history: list[str] = []
    blocked_reason: str | None = None
    # Count LLM proposals that were tried and judged non-productive (reverted),
    # NOT consecutive same-signature rebuilds: a failed proposal's judge+revert
    # cycle always rebuilds with identical diagnostics, so a signature counter
    # fired right after the first failure and blocked the history-informed 2nd
    # retry before it could run. An accepted (error-reducing) proposal resets
    # the counter, so only *consecutive* unproductive attempts trip the blocker
    # message below.
    unproductive_llm_attempts = 0
    for n in range(1, max_iter + 1):
        rc, text, secs = run_build(build, src, out / f"build-{n}.log")
        diags = _collect_diagnostics(src, rc, text)
        rep = kb.classify(diags)
        it = Iteration(n, rc, round(secs, 1), len(diags), sorted(set(rep.matched_rule_ids)))
        # judge the previous LLM proposal by the build it produced
        if pending is not None:
            ok = rc == 0 or (prev_errors is not None and len(diags) < prev_errors)
            pending["accepted"] = ok
            if not ok:
                llm.revert(pending)
                unproductive_llm_attempts += 1
                edited_files = ", ".join(e.get("file", "") for e in pending.get("edits", []))
                outcome = f"rc={rc}, errors={len(diags)}"
                if diags:
                    outcome += f", first_error={diags[0].message[:120]}"
                history.append(
                    f"- {pending['model']} [edited: {edited_files or 'none'} -> {outcome}]: "
                    f"{pending.get('diagnosis','')[:160]}"
                )
            else:
                unproductive_llm_attempts = 0
            llm_records.append({k: v for k, v in pending.items() if k != "backups"})
            pending = None
            if not ok:
                its.append(it)
                continue
        prev_errors = len(diags)
        before = len(pt.edits)
        if rc == 0 and static_done:
            its.append(it)
            break
        handled = set()
        for cd in rep.classified:
            for rule in cd.matched_rules:
                fn = RECIPES.get(rule.id)
                key = (rule.id, cd.diagnostic.file if rule.id == "qnx-unexpected-platform" else "")
                if fn and key not in handled:
                    handled.add(key)
                    getattr(pt, fn)(cd.diagnostic)
        if not static_done:
            pt.proc_self_exe()
            pt.proc_self_maps()
            static_done = True
        it.edits = [e.__dict__ for e in pt.edits[before:]]
        if len(pt.edits) == before and rc != 0:
            it.unresolved = sorted({d.message for d in diags})[:20]
            verdict = classify_failure(diags, src)
            if verdict.category == CATEGORY_EXTERNAL and verdict.blocked:
                blocked_reason = (
                    "blocked: external third-party dependency missing from the build environment"
                    + (f" ({', '.join(verdict.missing)})" if verdict.missing else "")
                    + " and not vendored in the source tree; source edits cannot fix it"
                )
                its.append(it)
                break
            if unproductive_llm_attempts >= 2:
                blocked_reason = (
                    f"blocked: {unproductive_llm_attempts} consecutive LLM proposals failed to reduce"
                    " errors and were reverted; stopping before the fixer burns more attempts"
                )
                its.append(it)
                break
            if os.environ.get("PORTWRIGHT_LLM", "") != "off":
                llm_diags = list(dict.fromkeys([*rep.unmatched, *diags]))
                rec = llm.propose_and_apply(src, llm_diags, history)
                if rec and rec.get("edits"):
                    pending = rec
                    it.edits = [{"rule": "llm:" + rec["model"], "file": e["file"], "what": "LLM-proposed edit"} for e in rec["edits"]]
                    its.append(it)
                    continue
                if rec:
                    llm_records.append({k: v for k, v in rec.items() if k != "backups"})
            its.append(it)
            break
        its.append(it)
    learned = [r["rule"] for r in llm_records if r.get("accepted") and r.get("rule")]
    if learned and its and its[-1].rc == 0:
        from portwright.buildsys import repo_root
        lp = repo_root() / "rules" / "learned.yaml"
        import yaml as _y  # noqa
        existing = _y.safe_load(lp.read_text()) if lp.exists() else {"rules": []}
        for r in learned:
            r = dict(r); r["verified"] = False; r["source"] = "llm"; r["learned_from"] = src.name
            r["note"] = "accepted because the next QNX build had fewer errors; confirm with on-target tests before trusting"
            existing.setdefault("rules", []).append(r)
        lp.write_text(_y.safe_dump(existing, sort_keys=False, allow_unicode=True))
    patch = subprocess.run(["git", "diff"], cwd=src, stdout=subprocess.PIPE, text=True).stdout
    (out / "0001-portwright-auto.patch").write_text(patch)
    stat = subprocess.run(["git", "diff", "--shortstat"], cwd=src, stdout=subprocess.PIPE, text=True).stdout.strip()
    result = {"final_rc": its[-1].rc if its else None, "iterations": [i.__dict__ for i in its], "diffstat": stat,
              "edits": [e.__dict__ for e in pt.edits], "llm": llm_records, "blocked_reason": blocked_reason}
    (out / "autoport.json").write_text(json.dumps(result, indent=2))
    lines = ["# portwright autoport report", "", f"- final build rc: {result['final_rc']}", f"- patch: {stat}"]
    if blocked_reason:
        lines += [f"- blocked: {blocked_reason}"]
    lines += ["",
             "| iter | build rc | errors | rules matched | edits |", "|---|---|---|---|---|"]
    for i in its:
        lines.append(f"| {i.n} | {i.rc} | {i.errors} | {', '.join(i.rules) or '-'} | {len(i.edits)} |")
    lines += ["", "## Edits", ""] + [f"- `{e.file}` — {e.what} ({e.rule})" for e in pt.edits]
    if llm_records:
        lines += ["", "## LLM fallback", ""]
        for r in llm_records:
            lines.append(f"- model `{r.get('model')}` accepted={r.get('accepted')} — {str(r.get('diagnosis',''))[:300]}")
            for e in r.get("edits", []):
                lines.append(f"  - `{e['file']}`")
            if r.get("provider_errors"):
                lines.append(f"  - provider errors: {r['provider_errors']}")
    (out / "AUTOPORT_REPORT.md").write_text("\n".join(lines) + "\n")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True)
    ap.add_argument("--build", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-iter", type=int, default=6)
    a = ap.parse_args()
    r = autoport(Path(a.src).resolve(), a.build, Path(a.out).resolve(), a.max_iter)
    print(json.dumps({k: r[k] for k in ("final_rc", "diffstat")}))
    return 0 if r["final_rc"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
