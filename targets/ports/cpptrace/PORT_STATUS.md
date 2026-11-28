# cpptrace on QNX 8.0 — status (2026-11-29)

- Upstream: https://github.com/jeremy-rifkin/cpptrace @ 91b6b78 (request: issue #235 "Are we gonna support qnx?")
- Toolchain: QNX SDP 8.0.0 (build 141), qcc/q++ -V gcc_ntox86_64, LLVM libc++ (std::__2)
- Target: QNX 8.0 x86_64 on QEMU 8.2 (TCG, `-cpu max`, no KVM), image from `mkqnximage --type=qemu --arch=x86_64`
- Backends: CPPTRACE_UNWIND_WITH_UNWIND + CPPTRACE_GET_SYMBOLS_WITH_LIBDWARF + CPPTRACE_DEMANGLE_WITH_CXXABI
- Patch: patches/0001-add-qnx-support.patch (14 files, +95/-22)

| Run | Result |
|---|---|
| r3 (no patch) | build fails: 37x `#error "Unexpected platform"`, `_Unwind_Backtrace` undeclared |
| r4 (patch 0001) | full build OK (177/177 steps) |
| unittest on QEMU | **154 / 155 passed**; FormatterTest.Snippets fails (cause not yet confirmed; likely the source files used for snippets are not present on the target) |
| demo on QEMU | full symbolized stack trace with function, file and line (see logs/cpptrace-qemu-r4b.log) |

Root causes found (all now rules in rules/qnx80.yaml, verified: true):
qnx-unexpected-platform, qnx-unwind-gnu-source, qnx-link-h-location, qnx-elf-h-location, qnx-proc-self-exe, qnx-proc-self-maps.
