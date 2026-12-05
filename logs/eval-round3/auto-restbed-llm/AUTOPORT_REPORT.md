# portwright autoport report

- final build rc: 1
- patch: 

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 1 | - | 1 |
| 2 | 1 | 1 | - | 0 |
| 3 | 1 | 1 | - | 1 |
| 4 | 1 | 1 | - | 0 |
| 5 | 1 | 1 | - | 1 |
| 6 | 1 | 1 | - | 0 |
| 7 | 1 | 1 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=False — CMake cannot find the ASIO header on QNX because the default hint directories do not include the location where QNX installs third‑party headers (e.g. /usr/include/asio). The find_path call therefore fails and triggers the fatal error, aborting configuration.
  - `cmake/Findasio.cmake`
- model `groq:openai/gpt-oss-120b` accepted=False — CMake cannot locate the ASIO header on QNX because the Findasio.cmake script only searches a fixed set of directories that do not include the QNX‑specific installation path (e.g. /usr/include/asio). As a result `find_path` fails and triggers a fatal error, stopping the configuration.
  - `cmake/Findasio.cmake`
- model `groq:openai/gpt-oss-120b` accepted=False — The CMake Findasio.cmake script only searches a hard‑coded list of include directories that does not contain the location where QNX Neutrino 8.0 installs the ASIO headers (e.g. /usr/include/asio). Consequently find_path fails, triggering the fatal error and aborting configuration.
  - `cmake/Findasio.cmake`
- model `None` accepted=None — 
  - provider errors: ['groq: HTTP Error 429: Too Many Requests']
