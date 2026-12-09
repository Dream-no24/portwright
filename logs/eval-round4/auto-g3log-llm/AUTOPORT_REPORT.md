# portwright autoport report

- final build rc: 1
- patch: 
- blocked: blocked: 2 consecutive LLM proposals failed to reduce errors and were reverted; stopping before the fixer burns more attempts

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 2 | - | 1 |
| 2 | 1 | 2 | - | 0 |
| 3 | 1 | 2 | - | 1 |
| 4 | 1 | 2 | - | 0 |
| 5 | 1 | 2 | - | 0 |

## Edits


## LLM fallback

- model `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` accepted=False — CMake configure aborts because Backtrace_INCLUDE_DIR is left NOTFOUND by an external backtrace/libbacktrace find step that is neither vendored in the tree nor installed on QNX Neutrino 8.0, and the project then uses that NOTFOUND variable as an include directory; this is an external-dependency/envir
  - `CMakeLists.txt`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out']
- model `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` accepted=False — The CMake configure step fails because an external Backtrace/libbacktrace find step leaves Backtrace_INCLUDE_DIR set to NOTFOUND; the dependency is neither vendored in the g3log tree nor part of QNX Neutrino 8.0 base, so this is an external-dependency/environment failure, not a source porting bug. T
  - `CMakeLists.txt`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out']
