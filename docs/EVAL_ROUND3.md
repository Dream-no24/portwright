# Evaluation round 3: why the other projects fail, what a free model adds, and a fresh held-out set

Build only, QNX SDP 8.0 cross build, unmodified upstream tags (same method as `docs/EVAL_QNX_PORTS.md`). Raw logs: `logs/eval-round3/`.
Rules were frozen after round 2 (no rule file change in this round).

## 1. Why the 8 round-2 failures fail
| Project | What stops the build | Class |
| --- | --- | --- |
| glog | platform whitelist (`#error Platform not supported`), `fdopen` namespace, missing `sys/exec_elf.h` | rules can fix (rule exists, its recipe did not match glog's file); model fixed it in round 3 |
| dlt-daemon | `sys/syslog.h` does not exist on QNX (`syslog.h` does) | rules can fix (the new rule's recipe did not rewrite this C file); model fixed it in round 3 |
| aws-c-common | `_POSIX_C_SOURCE` conflicts with `_XOPEN_SOURCE` in the SDP headers | rules can fix (our 5-line patch was incomplete); not fixed yet |
| check | the project's own `libcompat.h` redefines `itimerspec`/`timer_settime`, which QNX already has (configure-time detection missing) | rules can fix (set the detection result); model proposal rejected by the build check |
| zenoh-pico | CMake: "not yet available on QNX platform" (no QNX platform layer in the code) | needs human design, outside automation |
| restbed | CMake cannot find the `asio` dependency on the build machine | build environment problem, outside automation |
| g3log | CMake variable set to NOTFOUND (variable name not preserved in our log) | cause not confirmed |
| capnproto | `ninja` stops; error lines were not kept in the saved log | cause not confirmed |

In-scope denominator used below: 15 projects minus the two outside automation (zenoh-pico, restbed) = 13. The two "not confirmed" stay inside the denominator.

## 2. Rules only vs rules + free model (same 15 projects)
| Setting | Builds with no human edit |
| --- | --- |
| Rules only (round 2) | 7 of 15 (7 of 13 in scope) |
| Rules + free model (Groq `openai/gpt-oss-120b`, edits kept only if the next build has fewer errors) | **9 of 15** (9 of 13 in scope) in this round (2026-12-05): glog and dlt-daemon now build. Superseded by Round 4 (2026-12-10): **11 of 15**, see [EVAL_ROUND4.md](EVAL_ROUND4.md) |
The model step was throttled by the free tier (HTTP 429 on several projects), so this is a lower bound for the model step. No paid model was used.

## 3. New held-out set (5 projects not run before, rules frozen)
| Project | Rules only | + free model | Why not |
| --- | --- | --- | --- |
| nghttp2 v1.64.0 | builds | | |
| brotli v1.1.0 | builds | | |
| libwebsockets v4.5.8 | fails | not tried (429) | `TCPCTL_KEEPCNT`, `ETHER_ADDR_LEN` missing on QNX: rule-fixable in principle |
| libmetal v2024.10.0 | fails | fails | no QNX system layer (`PROJECT_SYSTEM` empty): human design |
| pistache v0.4.26 | fails | fails | needs `sys/eventfd.h`, `execinfo.h` (epoll-style event loop): human design |
Result on the fresh set: **2 of 5** with rules only (2 of 3 if the two that need human design are set aside). Together with the 4 held-out projects of round 2 (libxml2 builds): **3 of 9** never-seen projects build with rules only.

## 4. Effort baseline
qnx-ports engineers' own ports of the 15 evaluated projects (same upstream tag, `docs/qnx_ports_ground_truth.json`): median **2 commits, 39 changed lines, 2 non-test files** per project (all 56 recorded projects: 2 commits, 57 lines). portwright's automatic run in this round: median **12 seconds** per project (maximum 75 s, 27 rule-path runs in round 3, build iterations included; `logs/eval-round3/`). Model-assisted runs take longer: in Round 4 the 11 model-assisted runs took a median of 522 s (167 to 1200 s, `logs/eval-round4/results.tsv`). Build-only; a human port also includes testing, which we did not measure here.

## Honest limits
Build success is not port success: tests were not run in this evaluation. The 13-project denominator is our own classification, shown in section 1 so that it can be challenged. Round-2 11 projects were used to write rules, so only sections 3 and the round-2 held-out four are unseen data.


## 5. Engine updates after this round (2026-12-09)

The failure classes in section 1 drove five engine changes, all visible in `src/portwright/` and `scripts/autoport.sh`:

- build logs are preserved in full: no `grep -iE 'error'` truncation during configure, no `sort | uniq -c` aggregation or `rm -f` of raw logs afterwards (`scripts/autoport.sh`)
- Ninja FAILED blocks keep up to 60 raw lines and attach the block context to parsed errors inside them (`src/portwright/diagnostics.py`)
- CMake sub-files reached through `include()`/`find_package()` join the LLM context, ordered by diagnostics-keyword hits with a cap of 8 files (`src/portwright/llmfix.py`)
- failures are classified external-dependency / platform-support / code-port; NOTFOUND variables stay fixable in-tree, absent external dependencies stop the loop early, vendored headers in `third_party`-style directories are detected (`src/portwright/envcheck.py`)
- LLM proposals that do not reduce errors are reverted and recorded; the next attempt receives that history and the loop stops after two consecutive unproductive proposals (`src/portwright/autoport.py`)
