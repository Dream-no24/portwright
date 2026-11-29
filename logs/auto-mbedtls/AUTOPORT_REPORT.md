# portwright autoport report

- final build rc: 0
- patch: 1 file changed, 4 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 15 | qnx-missing-lsocket | 1 |
| 2 | 1 | 15 | qnx-missing-lsocket | 1 |
| 3 | 0 | 0 | - | 0 |

## Edits

- `CMakeLists.txt` — link libsocket on QNX (top-level CMakeLists) (qnx-missing-lsocket)

## LLM fallback

- model `gemini:gemini-3.6-flash` accepted=True — BSD network socket functions such as `getsockname` and `inet_pton` (aliased to `__inet_pton` in QNX header files) reside in `libsocket` on QNX Neutrino. In `CMakeLists.txt`, `link_libraries(socket)` was erroneously placed inside the `if(TEST_CPP)` conditional branch. When `TEST_CPP` is not set or fa
  - `CMakeLists.txt`
