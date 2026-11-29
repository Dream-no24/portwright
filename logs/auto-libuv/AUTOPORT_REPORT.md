# portwright autoport report

- final build rc: 0
- patch: 2 files changed, 20 insertions(+), 1 deletion(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 3 | - | 1 |
| 2 | 1 | 3 | - | 1 |
| 3 | 0 | 0 | - | 0 |

## Edits

- `src/unix/procfs-exepath.c` — read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX (qnx-proc-self-exe)

## LLM fallback

- model `gemini:gemini-3.6-flash` accepted=True — On QNX Neutrino, floating-point classification functions/macros such as `isfinite` and `isinf` expand to calls to `__isfinite` and `__isinf`, which reside in the math library (`libm`). When building with CMake on QNX, `-lm` (and `-lsocket` for BSD socket functions) must be explicitly linked via `uv_
  - `CMakeLists.txt`
