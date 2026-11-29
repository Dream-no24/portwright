# portwright autoport report

- final build rc: 1
- patch: 

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 2 | - | 1 |
| 2 | 1 | 2 | - | 0 |
| 3 | 1 | 2 | - | 1 |
| 4 | 1 | 2 | - | 0 |
| 5 | 1 | 2 | - | 1 |
| 6 | 1 | 2 | - | 0 |
| 7 | 1 | 2 | - | 1 |
| 8 | 1 | 2 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the byte‑order conversion functions `be32toh` and `htobe32` are provided by the BSD socket library (`libsocket`). The build does not link against this library, so the linker cannot resolve the symbols, resulting in undefined‑reference errors.
  - `CMakeLists.txt`
  - provider errors: ['gemini: HTTP Error 429: Too Many Requests']
- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the byte‑order conversion functions `be32toh` and `htobe32` are provided by the BSD socket library (`libsocket`). The project does not link against this library, so the linker cannot resolve those symbols, resulting in undefined‑reference errors.
  - `CMakeLists.txt`
  - provider errors: ['gemini: HTTP Error 429: Too Many Requests']
- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the byte‑order conversion functions `be32toh` and `htobe32` are provided by the BSD socket library (`libsocket`). The project does not link against this library, so the linker cannot resolve those symbols, resulting in undefined‑reference errors.
  - `CMakeLists.txt`
  - provider errors: ['gemini: HTTP Error 429: Too Many Requests']
- model `gemini:gemini-3.6-flash` accepted=False — On QNX Neutrino, byte-order conversion macros such as `htobe32` and `be32toh` in system headers require `_QNX_SOURCE` to be defined in strict C compilation modes, and their fallback symbols reside in `libsocket`. Without `_QNX_SOURCE` and linking against `libsocket`, compiler headers hide the macro 
  - `CMakeLists.txt`
