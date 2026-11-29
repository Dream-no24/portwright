# spdlog on QNX 8.0 — portwright autoport, zero human edits, no new rules (2026-11-29)

- Upstream: https://github.com/gabime/spdlog @ 71ab85c (v1.x)
- Rules available: the knowledge base as it was after cpptrace + libzmq; nothing was added for spdlog.

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 24 | qnx-feature-test-macros (+ qnx-libcxx-abi-namespace, side effect) | 1 |
| 2 | 1 | 11 | qnx-missing-lsocket | 1 |
| 3 | 0 | 0 | – | 0 |

Patch: 1 file (CMakeLists.txt), +9 lines.

On QEMU (x86_64, TCG):
- `example`: runs to completion (exit 0)
- `spdlog-utests`: **all 216 test cases pass when run one at a time**; running the whole suite in one process ends in a
  memory fault (exit 139). Cause not yet found (order-dependent; to investigate before claiming a full pass).

Investigation (logs/investigate/qemu2.log): `[rotating_logger]` tests alone pass (9 cases); the full run and the run excluding rotating tests both fault, at different tests each time (rotating, stdout_mt, stderr_mt). Not a single failing test → order/accumulation dependent. Time-boxed; left open.

Evidence: logs/auto-spdlog-2026-11-28-original/ (restored from commit aa9959b; the later codelab check re-ran autoport into logs/auto-spdlog/ with the example only, same 3 iterations).

## Upstream status

Not submitted upstream. The spdlog maintainer declined a QNX build fix in
[gabime/spdlog#3568](https://github.com/gabime/spdlog/pull/3568) (March 2026) because QNX is not an
officially supported platform. We respect that decision: the QNX 8.0 patch is kept here as an
externally maintained patch (`patches/`), and portwright re-applies it automatically.
