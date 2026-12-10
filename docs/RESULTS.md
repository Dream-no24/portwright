> Scope: these figures are pass/fail results of the *ported open-source libraries' own test suites* (our software), run on QNX 8.0.
> They are not performance or functional evaluations of QNX software, and no timing values or OS comparisons are reported
> (QNX Everywhere non-commercial license §4.6(i); organiser guidance in Devpost discussion 45882).

# Results at a glance (2026-11-29, QNX SDP 8.0.0 build 141, QNX 8.0 x86_64 on QEMU/TCG)

| Library (stars) | Human edits to reach a QNX build | Iterations | How | Tests on QNX 8.0 | Evidence |
|---|---|---|---|---|---|
| cpptrace (1.5k) — upstream asks for QNX (#235) | **0** | 3 | 5 matched build rules + 2 `/proc` static hazard rules | **155 / 155 pass** | logs/auto-cpptrace/AUTOPORT_REPORT.md, qemu-tests3.log |
| libzmq (11k) — CMake build fails on QNX 8.0 as shipped | **0** (LLM path, learned rules disabled) | 3 | Gemini 3.6 Flash + gpt-oss-120b (free tiers), each fix build-gated | 106 pass · 9 skipped (exit 77) · 3 fail | logs/auto-libzmq-llm2/ |
| libzmq, rule path | 0 in the final run (2 rules were added after reading its first failure) | 2 | rules | **109 pass** · 9 skipped · 2 fail | logs/auto-libzmq/ |
| spdlog (26k) | **0**, no new rules | 3 | 2 rules learned earlier on libzmq + 1 seed rule | example OK; **216 / 216 test cases pass when run individually**; whole-suite run crashes (open) | logs/auto-spdlog-2026-11-28-original/ (autoport + tests), logs/debug/spdlog-crash.log, logs/investigate/ |

Headline: **3 of 3 libraries reached a QNX 8.0 build with zero human code edits**; on target, cpptrace passes 155/155,
libzmq passes 109 of 111 non-skipped test programs (rule path), spdlog passes all 216 cases individually.

Open items, stated as found:
| Item | What we know | Verdict |
|---|---|---|
| libzmq test_system | the test wants more than 1000 open files; passes after `ulimit -n 1200` in our test image | test setup |
| libzmq test_hwm_pubsub (LLM build only) | passed 3/3 reruns in both builds | intermittent in our emulated test setup |
| libzmq test_reconnect_ivl (IPC case) | the ipc sub-test of libzmq's own test fails in our port; a smaller probe of the same calls passes; root cause in the port or test setup not yet found | open (our port) |
| spdlog whole-suite crash | every rotating-file test passes alone (9/9); full run faults at varying tests (rotating, stdout_mt, stderr_mt) | open; order/accumulation dependent, cause unknown |

Also: cpptrace hand-written patch (14 files) vs autoport patch (9 files) in docs/CPPTRACE_HUMAN_VS_AUTO.md; aarch64le cross-build of cpptrace OK (not run on target).
