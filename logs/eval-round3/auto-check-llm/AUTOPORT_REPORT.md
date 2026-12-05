# portwright autoport report

- final build rc: 1
- patch: 1 file changed, 5 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 5 | qnx-feature-test-macros | 1 |
| 2 | 1 | 5 | qnx-feature-test-macros | 1 |
| 3 | 1 | 11 | - | 0 |
| 4 | 1 | 5 | qnx-feature-test-macros | 0 |

## Edits

- `CMakeLists.txt` — define _QNX_SOURCE on QNX (top-level CMakeLists) (qnx-feature-test-macros)

## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — On QNX the system headers already provide `struct itimerspec`, `struct timespec` and the POSIX timer functions. The libcompat layer unconditionally defines these types and prototypes because the configure step incorrectly leaves the macros `STRUCT_ITIMERSPEC_DEFINITION_MISSING` (and `STRUCT_TIMESPEC
  - `CMakeLists.txt`
- model `None` accepted=None — 
  - provider errors: ['groq: HTTP Error 429: Too Many Requests']
