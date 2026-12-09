# portwright autoport report

- final build rc: 0
- patch: 1 file changed, 2 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 1 | qnx-sys-syslog-h | 1 |
| 2 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `nvidia:nvidia/nemotron-3-ultra-550b-a55b` accepted=True — The file includes <sys/syslog.h> which does not exist on QNX Neutrino 8.0; the syslog API is provided by <syslog.h> alone. The code already includes <syslog.h> on the next line, so we can guard the <sys/syslog.h> include for non-QNX platforms.
  - `src/offlinelogstorage/dlt_offline_logstorage.c`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out']
