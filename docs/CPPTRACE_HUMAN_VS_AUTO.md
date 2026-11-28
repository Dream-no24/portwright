# cpptrace → QNX 8.0: hand-written patch vs. portwright autoport (2026-11-29)

Same upstream commit (91b6b78), same toolchain (SDP 8.0.0 build 141, q++ gcc_ntox86_64), same QEMU x86_64 target.

| | Hand-written (0001-add-qnx-support.patch) | portwright autoport (auto-0001-portwright.patch) |
|---|---|---|
| Input | engineer reading the source | unmodified checkout + its own build logs only |
| Build iterations | 4 manual runs (r1–r4) | 3 automatic iterations, no human edits |
| Files / lines | 14 files, +95 / −22 | 9 files, +104 / −5 |
| Platform strategy | new `IS_QNX` flag, every `IS_LINUX` → `(IS_LINUX \|\| IS_QNX)` | `__QNX__` joins the `__linux` branch (QNX is ELF + POSIX) |
| `/proc/self/exe` | inline `/proc/self/exefile` read | generated helper `portwright_readlink_self_exe()` |
| `/proc/self/maps` | parser for `/proc/self/pmap` CSV | shim that writes a Linux-format maps file from `/proc/self/pmap` |
| `<unwind.h>`, `<link.h>`, `<elf.h>` | manual guards | rules qnx-unwind-gnu-source / qnx-link-h-location / qnx-elf-h-location (also patched the CMake probes `has_unwind.cpp`, `has_dladdr1.cpp`) |
| Unit tests on QEMU | 154 / 155 (Snippets needs sources on target) | **155 / 155** (sources mapped to /tmp/src with `-ffile-prefix-map`) |

Autoport iterations (logs/auto-cpptrace/AUTOPORT_REPORT.md):

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 15 | qnx-unexpected-platform, qnx-unwind-gnu-source (+ qnx-libcxx-abi-namespace, a side effect) | 7 |
| 2 | 1 | 2 | qnx-elf-h-location, qnx-link-h-location | 4 |
| 3 | 0 | 0 | – | 0 |

Takeaway: the hand patch is the better upstream PR (explicit `IS_QNX`, no generated helpers); the autoport patch is the
better proof that the knowledge base generalises: every edit is traceable to a rule with a QNX doc link, and it reached a
green build and a fully passing test suite without a human touching the code. The LLM fallback was not needed for cpptrace.
