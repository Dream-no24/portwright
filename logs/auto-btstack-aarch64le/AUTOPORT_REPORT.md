# portwright autoport report

- final build rc: 0
- patch: 4 files changed, 17 insertions(+), 4 deletions(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 8 | qnx-freebsd-netif-guard, qnx-sys-errno-h, qnx-termios-crtscts | 3 |
| 2 | 1 | 1 | qnx-dl-pthread-in-libc | 1 |
| 3 | 0 | 0 | - | 0 |

## Edits

- `platform/posix/btstack_network_posix.c` — include __QNX__ in FreeBSD io-sock network guards (qnx-freebsd-netif-guard)
- `platform/posix/btstack_run_loop_posix.c` — use <errno.h> on QNX instead of <sys/errno.h> (qnx-sys-errno-h)
- `platform/posix/btstack_uart_posix.c` — map CRTSCTS to QNX IHFLOW|OHFLOW after <termios.h> (qnx-termios-crtscts)
- `port/posix-h4/CMakeLists.txt` — omit -lpthread/-ldl on QNX (port/posix-h4/CMakeLists.txt) (qnx-dl-pthread-in-libc)
