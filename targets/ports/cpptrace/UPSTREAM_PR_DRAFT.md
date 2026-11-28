<!-- DRAFT ONLY - not submitted. Needs owner approval before opening a PR at https://github.com/jeremy-rifkin/cpptrace -->
# Add QNX (QNX OS 8.0) support

Closes #235 ("Are we gonna support qnx?").

## Summary
QNX is an ELF + POSIX system, so cpptrace's Linux code paths work once a few QNX differences are handled.
This PR adds an `IS_QNX` platform flag and enables the ELF / libdwarf / `_Unwind_Backtrace` paths on QNX.

| Area | Linux | QNX 8.0 | Change |
|---|---|---|---|
| Platform switch | `__linux` | `__QNX__` | new `IS_QNX`; ELF/dl code uses `IS_LINUX \|\| IS_QNX` |
| `_Unwind_Backtrace` | `<unwind.h>` | declared only under `_GNU_SOURCE` | define `_GNU_SOURCE` before `<unwind.h>` on QNX (also in `cmake/has_unwind.cpp`) |
| ELF / link headers | `<elf.h>`, `<link.h>` | `<sys/elf.h>`, `<sys/link.h>` | conditional includes |
| Executable path | `readlink("/proc/self/exe")` | `/proc/self/exefile` is a text file | read the file on QNX |
| Memory map | `/proc/self/maps` | `/proc/self/pmap` (CSV, header line) | small CSV parser on QNX |

No behaviour change on other platforms (all edits are behind `IS_QNX`).

## Testing
- Toolchain: QNX SDP 8.0.0 (build 141), `q++ -Vgcc_ntox86_64` (GCC front end, LLVM libc++)
- Target: QNX OS 8.0 x86_64 under QEMU; also cross-built for aarch64le
- Config: `CPPTRACE_UNWIND_WITH_UNWIND`, `CPPTRACE_GET_SYMBOLS_WITH_LIBDWARF`, `CPPTRACE_DEMANGLE_WITH_CXXABI`
- `unittest`: 154/155 pass on target with this patch; the one failure, FormatterTest.Snippets, only happens because the test reads its own source file at the `__FILE__` path, which does not exist on the target. A build using `-ffile-prefix-map` with the sources copied to the target passes 155/155 (verified with an equivalent patch; to be re-verified with this exact patch before opening the PR).
- `demo`: full symbolized trace with function, file and line

Happy to add a CI job if you'd like one; QNX SDP is free for non-commercial use but needs a license login,
so it may be easier as a documented manual target.
