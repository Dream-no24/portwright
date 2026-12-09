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

- model `nvidia:nvidia/nemotron-3-ultra-550b-a55b` accepted=False — The Findasio.cmake module fails to locate asio.hpp because the vendored ASIO dependency is not present in the source tree and the default system include paths on QNX do not contain ASIO. The module's hint paths lack QNX SDK include directories, causing the find_path to fail and trigger a fatal error
  - `cmake/Findasio.cmake`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out']
- model `openrouter:nvidia/nemotron-3-ultra-550b-a55b:free` accepted=False — The Findasio.cmake module fails to locate asio.hpp because the vendored ASIO dependency is not present in the source tree and the default system include paths (/usr/include, /usr/local/include, /opt/local/include) do not contain ASIO on QNX. The QNX SDK provides a target root via the QNX_TARGET envi
  - `cmake/Findasio.cmake`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out', 'nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b: The read operation timed out']
