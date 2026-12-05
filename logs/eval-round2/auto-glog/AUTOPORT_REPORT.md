# portwright autoport report

- final build rc: 1
- patch: 3 files changed, 48 insertions(+), 1 deletion(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 3 | qnx-elf-h-location, qnx-feature-test-macros, qnx-unexpected-platform | 4 |
| 2 | 1 | 3 | qnx-feature-test-macros, qnx-link-h-location, qnx-unexpected-platform | 1 |
| 3 | 1 | 2 | qnx-feature-test-macros, qnx-unexpected-platform | 0 |

## Edits

- `CMakeLists.txt` — define _QNX_SOURCE on QNX (top-level CMakeLists) (qnx-feature-test-macros)
- `src/symbolize.h` — use <sys/elf.h> on QNX instead of <elf.h> (qnx-elf-h-location)
- `src/symbolize.cc` — use <sys/elf.h> on QNX instead of <elf.h> (qnx-elf-h-location)
- `src/symbolize.cc` — generate Linux-format maps from /proc/self/pmap on QNX (qnx-proc-self-maps)
- `src/symbolize.h` — use <sys/link.h> on QNX instead of <link.h> (qnx-link-h-location)

## LLM fallback

- model `None` accepted=None — 
  - provider errors: ['gemini: GEMINI_API_KEY not set', 'groq: GROQ_API_KEY not set', 'gemini-lite: GEMINI_API_KEY not set']
