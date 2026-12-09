# portwright autoport report

- final build rc: 0
- patch: 2 files changed, 7 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 2 | qnx-tcpctl-keepcnt | 2 |
| 2 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `openrouter:nvidia/nemotron-3-ultra-550b-a55b:free` accepted=True — The build fails on QNX 8.0 because the constant ETHER_ADDR_LEN is not defined in the system headers (net/ethernet.h, net/if_ether.h) and the constant TCPCTL_KEEPCNT is not defined in netinet/tcp_var.h (QNX uses TCPCTL_KEEPINIT instead). The code assumes these constants are available on all Unix-like
  - `include/libwebsockets.h`
  - `lib/plat/unix/private-lib-plat-unix.h`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out', 'nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b: no applicable edits']
