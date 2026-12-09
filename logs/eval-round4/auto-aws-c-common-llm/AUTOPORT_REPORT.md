# portwright autoport report

- final build rc: 0
- patch: 1 file changed, 1 insertion(+), 1 deletion(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 2 | qnx-posix-xopen-conflict | 1 |
| 2 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` accepted=True — The CMakeLists.txt unconditionally defines -D_POSIX_C_SOURCE=200809L -D_XOPEN_SOURCE=500 for all UNIX platforms except Apple and BSDs, which includes QNX. QNX Neutrino's <sys/platform.h> rejects this combination with #error, and the strict feature-test macros also hide POSIX symbols such as _SC_NPRO
  - `CMakeLists.txt`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out']
