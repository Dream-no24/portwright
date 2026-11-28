# Results at a glance (2026-11-29, QNX SDP 8.0.0 build 141, QNX 8.0 x86_64 on QEMU/TCG)

| Library (stars) | Human edits to reach a QNX build | Iterations | How | Tests on QNX 8.0 | Evidence |
|---|---|---|---|---|---|
| cpptrace (1.5k) — upstream asks for QNX (#235) | **0** | 3 | 6 rules + 2 static hazard fixes | **155 / 155 pass** | logs/auto-cpptrace/AUTOPORT_REPORT.md, qemu-tests3.log |
| libzmq (11k) — open QNX build issue (#4150) | **0** (LLM path, learned rules disabled) | 3 | Gemini 3.6 Flash + gpt-oss-120b (free tiers), each fix build-gated | 106 pass · 9 skipped (exit 77) · 3 fail | logs/auto-libzmq-llm2/ |
| libzmq, rule path | 0 in the final run (2 rules were added after reading its first failure) | 2 | rules | **109 pass** · 9 skipped · 2 fail | logs/auto-libzmq/ |
| spdlog (26k) | **0**, no new rules | 3 | 2 rules learned earlier on libzmq + 1 seed rule | example OK; **216 / 216 test cases pass when run individually**; whole-suite run crashes (open) | logs/auto-spdlog/, logs/debug/spdlog-crash.log, logs/investigate/ |

Headline: **3 of 3 libraries reached a QNX 8.0 build with zero human code edits**; on target, cpptrace passes 155/155,
libzmq passes 109 of 111 non-skipped test programs (rule path), spdlog passes all 216 cases individually.

Open items, stated as found:
| Item | What we know | Verdict |
|---|---|---|
| libzmq test_system | fails only because the QEMU image allows 1000 file descriptors; passes with `ulimit -n 1200` | environment |
| libzmq test_hwm_pubsub (LLM build only) | passed 3/3 reruns in both builds | flaky under emulation timing |
| libzmq test_reconnect_ivl (IPC case) | `zmq_unbind` on a *connected* ipc endpoint returns ENOENT; bind/unbind without a peer works; not caused by the `/tmp` symlink (fails in a real directory too) | open QNX difference |
| spdlog whole-suite crash | every rotating-file test passes alone (9/9); full run faults at varying tests (rotating, stdout_mt, stderr_mt) | open; order/accumulation dependent, cause unknown |

Also: cpptrace hand-written patch (14 files) vs autoport patch (9 files) in docs/CPPTRACE_HUMAN_VS_AUTO.md; aarch64le cross-build of cpptrace OK (not run on target).
