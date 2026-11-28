# libzmq on QNX 8.0 — portwright autoport (2026-11-29)

- Upstream: https://github.com/zeromq/libzmq @ 4649337 (open QNX build issue: https://github.com/zeromq/libzmq/issues/4150)
- Toolchain: QNX SDP 8.0.0 build 141, qcc/q++ gcc_ntox86_64; static libzmq, BUILD_TESTS=ON, no libsodium/CURVE
- Target: QNX 8.0 x86_64 on QEMU (TCG), each test binary run with a 120 s host-side timeout

| Step | Result |
|---|---|
| Unmodified checkout | 134 compile errors (close/unlink/mkstemp, PTHREAD_MUTEX_RECURSIVE, sockaddr_in6, IPV6_* hidden) |
| Run 1 of autoport (rules as of cpptrace) | no matching rule → stopped, reported as unresolved |
| New rule learned from that failure | qnx-feature-test-macros (_QNX_SOURCE) → 134 errors → 1 |
| Second new rule | qnx-probe-feature-macros (configure probes must also see _QNX_SOURCE; strlcpy clash) |
| Final autoport run (from scratch) | **build OK in 2 iterations, 1 file, +5 lines** |
| Tests on QEMU | 120 test binaries: **109 pass**, 9 exit 77 (= skipped: fuzzers without corpus), 2 fail |
| test_system | environment, not a port bug: QEMU image allows 1000 file descriptors; passes with `ulimit -n 1200` |
| test_reconnect_ivl | open: IPC case — `zmq_unbind` on a connected ipc endpoint returns ENOENT (TCP v4/v6 pass). A probe shows bind/unbind without a peer works for wildcard, explicit and abstract ipc endpoints; running from a non-symlinked directory does not help |
| test_hwm_pubsub (LLM build only) | passed 3/3 reruns in both builds → flaky under emulation |

Honest note: libzmq was not ported with zero human input. Two rules were added to the knowledge base after reading
libzmq's first failure log; the final run then started again from an unmodified checkout and needed no manual edits.

(The earlier count of 119 was a harness bug: the last command's result marker was matched by the console echo. Fixed in qemu-run.py.)
