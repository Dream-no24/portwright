# portwright autoport report

- final build rc: 0
- patch: 2 files changed, 6 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 134 | - | 1 |
| 2 | 1 | 1 | - | 2 |
| 3 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `gemini:gemini-3.6-flash` accepted=True — Strict compiler standards hide POSIX and networking symbols (such as 'sockaddr_in6', 'PTHREAD_MUTEX_RECURSIVE', 'pthread_mutexattr_settype', 'strcasecmp', and 'strtok_r') on QNX Neutrino unless '_QNX_SOURCE' is defined. Adding '-D_QNX_SOURCE' globally in CMake fixes the issue across all translation 
  - `CMakeLists.txt`
- model `groq:openai/gpt-oss-120b` accepted=True — On QNX the system headers already provide an extern declaration for `strlcpy`, so the custom static inline definition in compat.hpp conflicts, producing the "declared 'extern' and later 'static'" error.
  - `src/compat.hpp`
  - `src/compat.hpp`
  - provider errors: ['gemini: HTTP Error 503: Service Unavailable']
