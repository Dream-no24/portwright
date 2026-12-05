# Rule status: what each of the 22 rules rests on

14 of 22 rules were checked against the QNX SDP 8.0 files or on the QNX 8.0 target. 3 more rest on the official QNX 8.0 documentation or on an observed port. The other 5 are documented alternatives or third-party reports and are NOT counted as confirmed.

| Rule | Category | Status | Evidence |
| --- | --- | --- | --- |
| `qnx-missing-lsocket` | linker | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-no-epoll` | headers-io | Documented alternative, absence not checked on the target | C Library Reference ionotify(): "This function corresponds to the Linux epoll() function and BSD's kqueue()"; poll() and select() are built on the same IO_NOTIFY message. https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/i/ionotify.html . Whether <sys/epoll.h> is absent from the SDP headers is still unchecked. |
| `qnx-proc-self-maps` | procfs | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141 on QEMU x86_64, `head /proc/self/pmap` |
| `qnx-libcxx-abi-namespace` | toolchain-cxx | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: q++ errors show std::__2::, <cxxabi.h> is at usr/include/c++/v1 |
| `qnx-no-sys-prctl` | headers-process | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-map-anonymous` | mmap | Documented alternative, header alias not checked | C Library Reference mmap() lists MAP_ANON as the Unix/QNX extension for anonymous memory (filedes must be NOFD) and does not list MAP_ANONYMOUS. https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/mmap.html . Whether <sys/mman.h> also defines MAP_ANONYMOUS is still unchecked. |
| `qnx-no-so-peercred` | sockets | Third-party evidence only | A tokio issue (tokio-rs/tokio#8178) reports no LOCAL_PEEREID or SO_PEERCRED in the QNX SDP 8.0 headers and that getpeereid() (unistd.h, io-sock) exists. Not yet checked by us on the SDP. |
| `qnx-pthread-setname-np` | threads | Confirmed by the official docs | C Library Reference: pthread_setname_np(pthread_t tid, const char *newname) is in libc, declared in <pthread.h>; the name may be at most _NTO_THREAD_NAME_MAX (<sys/neutrino.h>). https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pthread_setname_np.html |
| `qnx-backtrace-libbacktrace` | diagnostics | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: execinfo.h absent in SDP 8.0; libbacktrace bt_* listed as discontinued (replacement: libunwind) |
| `qnx-dl-pthread-in-libc` | linker | Partly documented | pthread functions list "Library: libc ... usually included automatically" (e.g. pthread_setname_np). Linking without -lpthread is expected to work; -ldl is unchecked on the target. |
| `qnx-no-eventfd-timerfd` | headers-io | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-progname-gnu-source` | libc-extensions | Partly documented | C Library Reference: getprogname() is in libc, declared in <sys/process.h>, returns the base name of the executable. The glibc variable __progname is unchecked. https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/g/getprogname.html |
| `qnx-no-sys-syscall` | headers-kernel | Confirmed on the SDP or the QNX 8.0 target | checked against SDP 8.0 files |
| `qnx-unwind-gnu-source` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 usr/include/unwind.h wraps _Unwind_Backtrace in #ifdef _GNU_SOURCE; fixed cpptrace build |
| `qnx-link-h-location` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 has usr/include/sys/link.h (dl_iterate_phdr), no <link.h> |
| `qnx-elf-h-location` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0 has usr/include/sys/elf.h, no top-level <elf.h> |
| `qnx-proc-self-exe` | procfs | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: `cat /proc/self/exefile` on QNX 8.0 QEMU prints the executable path |
| `qnx-unexpected-platform` | preprocessor | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: cpptrace platform.hpp `#error "Unexpected platform"` (37 occurrences) on q++ |
| `qnx-feature-test-macros` | headers | Confirmed by the official docs | Programmer's Guide, "Conforming to standards": -std= omits parts of the headers; define feature-test macros such as _QNX_SOURCE ("Include everything defined in the header files. This is defined by default if you don't specify a language standard"). https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.prog/topic/devel_ConformingToStandards.html |
| `qnx-probe-feature-macros` | build-config | Observed in a real port | libzmq: the CMake configure-time probes ran without _QNX_SOURCE and missed symbols; adding CMAKE_REQUIRED_DEFINITIONS=-D_QNX_SOURCE fixed them (logs/auto-libzmq-llm2/, libzmq PR #4956). |
| `qnx-missing-lregex` | linker | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141 ships target/qnx/x86_64/lib/libregex.a, regcomp is declared in <regex.h> |
| `qnx-endian-netbyte` | headers | Confirmed on the SDP or the QNX 8.0 target | 2026-11-29: SDP 8.0.0 build 141, htobe32/be32toh found only in target/qnx/usr/include/net/netbyte.h |
