# portwright autoport report

- final build rc: 0
- patch: 1 file changed, 2 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 1 | qnx-sys-syslog-h | 1 |
| 2 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `groq:openai/gpt-oss-120b` accepted=True — The source includes <sys/syslog.h>, which exists on Linux but not on QNX Neutrino. QNX provides the syslog API via <syslog.h> only, so the compiler cannot find the header and aborts the build.
  - `src/offlinelogstorage/dlt_offline_logstorage.c`
