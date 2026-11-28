# portwright autoport report

- final build rc: 0
- patch: 1 file changed, 9 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 24 | qnx-feature-test-macros, qnx-libcxx-abi-namespace | 1 |
| 2 | 1 | 11 | qnx-missing-lsocket | 1 |
| 3 | 0 | 0 | - | 0 |

## Edits

- `CMakeLists.txt` — define _QNX_SOURCE on QNX (top-level CMakeLists) (qnx-feature-test-macros)
- `CMakeLists.txt` — link libsocket on QNX (top-level CMakeLists) (qnx-missing-lsocket)
