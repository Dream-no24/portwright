# portwright autoport report

- final build rc: 1
- patch: 2 files changed, 21 insertions(+), 1 deletion(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 37 | qnx-backtrace-libbacktrace, qnx-feature-test-macros, qnx-libcxx-abi-namespace, qnx-no-eventfd-timerfd | 2 |
| 2 | 1 | 4 | qnx-backtrace-libbacktrace, qnx-no-eventfd-timerfd | 0 |

## Edits

- `CMakeLists.txt` — define _QNX_SOURCE on QNX (top-level CMakeLists) (qnx-feature-test-macros)
- `src/common/pist_syslog.cc` — read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX (qnx-proc-self-exe)
