# portwright autoport report

- final build rc: 1
- patch: 

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 1 | - | 1 |
| 2 | 1 | 1 | - | 0 |
| 3 | 1 | 1 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the BSD socket library is not part of the default C runtime and CMake fails to locate it, leaving variables such as SOCKET_LIBRARY (or similar) set to NOTFOUND, which later cause undefined reference linker errors with no source location.
  - `CMakeLists.txt`
- model `None` accepted=None — 
  - provider errors: ['groq: no applicable edits']
