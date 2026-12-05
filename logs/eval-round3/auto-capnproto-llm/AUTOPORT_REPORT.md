# portwright autoport report

- final build rc: 1
- patch: 

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 0 | - | 1 |
| 2 | 1 | 0 | - | 0 |
| 3 | 1 | 0 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the BSD socket symbols (e.g. socket, bind, connect) are provided by the separate libsocket library, but the top‑level CMakeLists does not add -lsocket to the link line. This leads to unresolved symbols at link time (no source locations are shown because the errors come from the linker, not th
  - `CMakeLists.txt`
- model `None` accepted=None — 
  - provider errors: ['groq: HTTP Error 429: Too Many Requests']
