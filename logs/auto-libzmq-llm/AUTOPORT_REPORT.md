# portwright autoport report

- final build rc: 1
- patch: 3 files changed, 22 insertions(+), 3 deletions(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 134 | - | 4 |
| 2 | 1 | 134 | - | 0 |
| 3 | 1 | 134 | - | 3 |
| 4 | 1 | 136 | - | 0 |
| 5 | 1 | 134 | - | 3 |
| 6 | 1 | 132 | - | 2 |
| 7 | 1 | 132 | - | 0 |
| 8 | 1 | 132 | - | 4 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — QNX Neutrino hides many POSIX symbols unless the appropriate feature macros are defined and some identifiers differ from Linux. The missing `sockaddr_in6` and `PTHREAD_MUTEX_RECURSIVE` are caused by the lack of `_QNX_SOURCE`, while `strcasecmp` and `strtok_r` are not declared because the required he
  - `src/ip_resolver.hpp`
  - `src/mutex.hpp`
  - `src/ws_engine.cpp`
  - `src/ws_engine.cpp`
  - provider errors: ['gemini: The read operation timed out']
- model `gemini:gemini-3.6-flash` accepted=False — On QNX Neutrino 8.0, compiling under strict C++ standard modes hides POSIX and BSD symbols in system headers unless `_QNX_SOURCE` is defined before including headers. This causes `sockaddr_in6` in `<netinet/in.h>`, `PTHREAD_MUTEX_RECURSIVE` and `pthread_mutexattr_settype` in `<pthread.h>`, and `strc
  - `src/ip_resolver.hpp`
  - `src/mutex.hpp`
  - `src/ws_engine.cpp`
- model `gemini:gemini-3.6-flash` accepted=True — On QNX Neutrino, compiling under strict C++ standard modes hides POSIX and BSD symbols (such as IPv6 `sockaddr_in6`, POSIX `pthread_mutexattr_settype`/`PTHREAD_MUTEX_RECURSIVE`, `strtok_r`, and `strcasecmp`) in system headers like `<netinet/in.h>`, `<pthread.h>`, `<string.h>`, and `<strings.h>` unle
  - `src/ip_resolver.hpp`
  - `src/mutex.hpp`
  - `src/ws_engine.cpp`
- model `groq:openai/gpt-oss-120b` accepted=False — QNX Neutrino hides many POSIX/BSD symbols unless the appropriate feature macros are defined and some identifiers differ from Linux. The build fails because `sockaddr_in6` is not declared (missing <netinet/in.h> on non‑Windows files), `PTHREAD_MUTEX_RECURSIVE` is not defined (QNX uses the *_NP varian
  - `src/ws_address.cpp`
  - `src/mutex.hpp`
  - provider errors: ['gemini: The read operation timed out']
