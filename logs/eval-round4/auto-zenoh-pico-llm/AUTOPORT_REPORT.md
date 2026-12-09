# portwright autoport report

- final build rc: 1
- patch: 4 files changed, 9 insertions(+), 12 deletions(-)
- blocked: blocked: 2 consecutive LLM proposals failed to reduce errors and were reverted; stopping before the fixer burns more attempts

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 2 | - | 1 |
| 2 | 1 | 107 | - | 0 |
| 3 | 1 | 2 | - | 1 |
| 4 | 1 | 107 | - | 0 |
| 5 | 1 | 2 | - | 0 |

## Edits


## LLM fallback

- model `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` accepted=False — The zenoh-pico top-level CMakeLists.txt platform dispatch ends with an else() that calls message(FATAL_ERROR ...) for any unrecognized CMAKE_SYSTEM_NAME. On QNX Neutrino 8.0 CMAKE_SYSTEM_NAME is "QNX", which matches none of the earlier Linux/BSD/Darwin/Windows/Emscripten/Generic/PICO branches, so co
  - `CMakeLists.txt`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out']
- model `nvidia:nvidia/nemotron-3-ultra-550b-a55b` accepted=False — The CMake platform dispatch in CMakeLists.txt does not recognize QNX as a supported system. The chain of if/elseif conditions ends with an else() that emits a FATAL_ERROR for any unrecognized CMAKE_SYSTEM_NAME. On QNX, CMAKE_SYSTEM_NAME is "QNX", which matches none of the existing branches (Linux, P
  - `CMakeLists.txt`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out']
