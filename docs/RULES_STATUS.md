# Rule status: what each of the 22 rules rests on

Of the 22 rules in the original rule file, 19 are now confirmed on the QNX SDP 8.0 itself (14 earlier, 5 more by the probe of 2026-12-05: epoll, SO_PEERCRED, libdl/libpthread, pthread_setname_np, feature-test macros), 1 more (MAP_ANON) is confirmed on the SDP header as well, 2 are partly confirmed (`__progname`, probe macros observed only in a real port). Two further rules were added on 2026-12-05 after the first evaluation round (`qnx-link-libm`, `qnx-sys-syslog-h`; the second one is confirmed on the SDP: `sys/syslog.h` is absent, `syslog.h` exists; the first rests on the libuv and jansson builds). The status text in each row is what the evidence shows; nothing is counted as confirmed without a file, a header line or a build.

Six further rules sit in `rules/qnx80.yaml` and are documented below as well: `qnx-sys-errno-h` and `qnx-termios-crtscts` (both with on-SDP/build evidence, marked `verified: true` in the YAML) plus the four unverified entries (`qnx-freebsd-netif-guard`, `qnx-posix-xopen-conflict`, `qnx-posix-timer-redef`, `qnx-tcpctl-keepcnt`, marked `verified: false`, no `auto_patch`). In total `rules/qnx80.yaml` holds 30 rules: 16 with `verified: true` and 14 with `verified: false` in YAML.

| Rule | Category | Status | Evidence |
| --- | --- | --- | --- |
| `qnx-missing-lsocket` | linker | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-no-epoll` | headers-io | Confirmed on the SDP (probe 2026-12-05) | `sys/epoll.h` does not exist in the SDP 8.0 include tree (no epoll declaration anywhere except unrelated valgrind headers). Documented alternative: ionotify() "corresponds to the Linux epoll()". logs/rule-probe/sdp-8.0-probe-2026-12-05.txt |
| `qnx-proc-self-maps` | procfs | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141 on QEMU x86_64, `head /proc/self/pmap` |
| `qnx-libcxx-abi-namespace` | toolchain-cxx | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: q++ errors show std::__2::, <cxxabi.h> is at usr/include/c++/v1 |
| `qnx-no-sys-prctl` | headers-process | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-map-anonymous` | mmap | Confirmed on the SDP (probe 2026-12-05) | `<sys/mman.h>` defines MAP_ANON and MAP_ANONYMOUS only under `#if defined(__EXT_UNIX_MISC) || defined(__EXT_QNX)` (lines 88-91), so strict -std modes hide it. |
| `qnx-no-so-peercred` | sockets | Confirmed on the SDP (probe 2026-12-05) | No SO_PEERCRED or LOCAL_PEEREID anywhere in the include tree; `getpeereid(int, uid_t*, gid_t*)` is declared in `<unistd.h>` (line 543). |
| `qnx-pthread-setname-np` | threads | Confirmed on the SDP (probe 2026-12-05) | Declared in `<pthread.h>` (line 251) as `pthread_setname_np(pthread_t, const char*)`; also in the C Library Reference. |
| `qnx-backtrace-libbacktrace` | diagnostics | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: execinfo.h absent in SDP 8.0; libbacktrace bt_* listed as discontinued (replacement: libunwind) |
| `qnx-dl-pthread-in-libc` | linker | Confirmed on the SDP (probe 2026-12-05) | target/qnx/x86_64/lib has libc, libm, libsocket, libregex but no libdl and no libpthread; `dlopen` is declared in `<dlfcn.h>` and pthread functions are in libc. Regex/recipe extended (2026-12-10) to `-lrt` and to generic tree-wide conditioning (`link_libraries`/`target_link_libraries` entries and bare `-lpthread/-ldl/-lrt` flags in option commands, test subdirectories included). |
| `qnx-no-eventfd-timerfd` | headers-io | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-progname-gnu-source` | libc-extensions | Partly confirmed on the SDP | `getprogname()` is declared in `<sys/process.h>` (line 84); the glibc variable `__progname` is not declared in the standard headers (only mentioned in QNX library docs). |
| `qnx-no-sys-syscall` | headers-kernel | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-unwind-gnu-source` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 usr/include/unwind.h wraps _Unwind_Backtrace in #ifdef _GNU_SOURCE; fixed cpptrace build |
| `qnx-link-h-location` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 has usr/include/sys/link.h (dl_iterate_phdr), no <link.h> |
| `qnx-elf-h-location` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 has usr/include/sys/elf.h, no top-level <elf.h> |
| `qnx-proc-self-exe` | procfs | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: `cat /proc/self/exefile` on QNX 8.0 QEMU prints the executable path |
| `qnx-unexpected-platform` | preprocessor | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: cpptrace platform.hpp `#error "Unexpected platform"` (37 occurrences) on q++ |
| `qnx-feature-test-macros` | headers | Confirmed on the SDP (probe 2026-12-05) | `<sys/platform.h>` gates declarations on `_QNX_SOURCE`, `_POSIX_SOURCE`, `_XOPEN_SOURCE` and `_POSIX_C_SOURCE` (lines 176-218); Programmer's Guide: "_QNX_SOURCE ... is defined by default if you don't specify a language standard". |
| `qnx-probe-feature-macros` | build-config | Observed in a real port | libzmq: the CMake configure-time probes ran without _QNX_SOURCE and missed symbols; adding CMAKE_REQUIRED_DEFINITIONS=-D_QNX_SOURCE fixed them (logs/auto-libzmq-llm2/, libzmq PR #4956). |
| `qnx-missing-lregex` | linker | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141 ships target/qnx/x86_64/lib/libregex.a, regcomp is declared in <regex.h> |
| `qnx-endian-netbyte` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141, htobe32/be32toh found only in target/qnx/usr/include/net/netbyte.h |
| `qnx-link-libm` | linker | Observed in builds + SDP library list | 2026-12-05: SDP 8.0 target lib tree has separate `libm`; fixed `libuv` and `jansson` builds (`verified: false` in YAML). |
| `qnx-sys-syslog-h` | headers | Confirmed on the SDP | 2026-12-05: `<syslog.h>` exists in SDP 8.0, `<sys/syslog.h>` is absent (observed in `dlt-daemon`; `verified: false` in YAML). |
| `qnx-sys-errno-h` | headers | Confirmed on the SDP (2026-12-08) | 2026-12-08: `<errno.h>` exists in SDP 8.0 build 141, `<sys/errno.h>` is absent (verified on `bluekitchen/btstack` `aarch64le`; `verified: true`). |
| `qnx-termios-crtscts` | headers-io | Confirmed on the SDP (2026-12-08) | 2026-12-08: SDP 8.0 `<termios.h>` defines `IHFLOW | OHFLOW` rather than `CRTSCTS` (verified on `bluekitchen/btstack` `aarch64le`; `verified: true`). |
| `qnx-freebsd-netif-guard` | headers-io | Observed in real port (`verified: false`) | 2026-12-08: QNX 8.0 `io-sock` uses FreeBSD-derived `<net/if.h>` / `<net/if_types.h>` (observed on `btstack_network_posix.c`; `verified: false`). |
| `qnx-posix-xopen-conflict` | headers | Diagnostic hint (`verified: false`, no `auto_patch`) | 2026-12-09: `<sys/platform.h>` rejects conflicting `_POSIX_C_SOURCE` and `_XOPEN_SOURCE` (observed in an eval-round3 C library port; separated from `qnx-feature-test-macros`). |
| `qnx-posix-timer-redef` | headers | Diagnostic hint (`verified: false`, no `auto_patch`) | 2026-12-09: QNX `<time.h>` declares `struct itimerspec` and `timer_settime` directly (observed in `check`; separated from `qnx-feature-test-macros`). |
| `qnx-tcpctl-keepcnt` | headers-io | Diagnostic hint (`verified: false`, no `auto_patch`) | 2026-12-09: QNX `<netinet/tcp.h>` defines `TCP_KEEPCNT` rather than `TCPCTL_KEEPCNT` (observed in `libwebsockets`). |
