# portwright autoport report

- final build rc: 1
- patch: 

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 1 | - | 1 |
| 2 | 1 | 3 | - | 0 |
| 3 | 1 | 1 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — CMake fails because the variable PROJECT_SYSTEM is not defined on QNX, so the line `add_subdirectory (${PROJECT_SYSTEM})` expands to an empty argument and CMake aborts with a configuration error.
  - `lib/system/CMakeLists.txt`
- model `None` accepted=None — 
  - provider errors: ['groq: HTTP Error 429: Too Many Requests']
