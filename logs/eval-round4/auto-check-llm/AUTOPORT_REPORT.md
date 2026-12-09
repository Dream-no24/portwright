# portwright autoport report

- final build rc: 0
- patch: 2 files changed, 4 insertions(+)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 5 | qnx-posix-timer-redef | 3 |
| 2 | 0 | 0 | - | 0 |

## Edits


## LLM fallback

- model `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` accepted=True — QNX Neutrino 8.0 already provides struct itimerspec and timer_settime() in <time.h>/libc (POSIX timers are in libc, no separate librt). Check's libcompat.h unconditionally redefines struct itimerspec and redeclares timer_settime() when HAVE_LIBRT is not defined, causing redefinition and conflicting-
  - `lib/libcompat.h`
  - `lib/timer_settime.c`
  - `lib/timer_settime.c`
  - provider errors: ['nvidia:z-ai/glm-5.3-flash: The read operation timed out', 'nvidia:nvidia/nemotron-3-ultra-550b-a55b: The read operation timed out']
