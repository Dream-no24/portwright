# portwright

**One command: an unmodified Linux C/C++ library in, a QNX 8.0 port tested with the library's own tests out.**

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Dream-no24/portwright?quickstart=1)

**Reproduce in one command** (needs your own free QNX license, see [docs/CODELAB.md](docs/CODELAB.md) step 1): open the Codespace, then run
`QNX_USER=<your myQNX email> bash scripts/quickstart.sh`. It installs QNX SDP 8.0, boots QNX 8.0 in QEMU, ports cpptrace with no human edits and runs its own tests on QNX
(about 5 minutes on a 4-core machine, about 20 on a 2-core Codespace). Verified on a fresh Ubuntu 24.04 machine on 2026-12-03: `quickstart.sh` ran end to end in **265 s (about 4.4 minutes)** and cpptrace passed 155 / 155 of its own tests on QNX 8.0 ([logs/quickstart-check/RESULT.md](logs/quickstart-check/RESULT.md)); in a small 2-core Codespace expect closer to 20 minutes (the 2026-11-29 codelab run took about 18, see [logs/codelab-check/](logs/codelab-check/)). Pre-recorded results of the same steps: [logs/auto-cpptrace/](logs/auto-cpptrace/) and the [port records](docs/reports/).

You point portwright at a repository and run one command (or add the GitHub Action). Nobody touches the code
until a reviewable patch comes out; the human's job is the final review.

```bash
bash scripts/autoport.sh spdlog https://github.com/gabime/spdlog.git v1.x \
     "-DSPDLOG_BUILD_TESTS=ON -DSPDLOG_BUILD_EXAMPLE=ON" "tests/spdlog-utests example/example"
```

How it works:

portwright cross-builds an unmodified upstream checkout with QNX SDP 8.0, reads the compiler output, maps every
error to a documented Linux→QNX difference, patches, rebuilds, and finally boots QNX 8.0 in QEMU to run the
project's test suite. Failures are classified first (external dependency / platform refusal / in-tree code), and
CMake logic reached through include() sub-files joins the LLM context. When no rule fits, a large language model
(any OpenAI-compatible endpoint) proposes a fix; the fix is kept only if the next QNX build gets better, rejected
proposals are reverted and recorded so the next attempt sees that history, and the loop stops after two
consecutive unproductive proposals. Accepted fixes become new rules.

Demo video (about 3 minutes): https://youtu.be/xZn2WSgm6Ic

Why: developers keep opening "does it build on QNX?" issues (e.g. cpptrace #235, spdlog #2162, paho.mqtt.c #1558),
and the QNX open-source ecosystem grows one hand-made port at a time.

- Evaluation against 15 by-hand ports: [docs/EVAL_QNX_PORTS.md](docs/EVAL_QNX_PORTS.md) (7 of 15 build with rules only, build-only measurement).
- Round 3 (frozen-rule evaluation, failure classes, free-model assist, held-out set, effort baseline): [docs/EVAL_ROUND3.md](docs/EVAL_ROUND3.md) (**9 / 20** frozen rules only; **11 / 20** with single-model Groq).
- Round 4 (multi-provider free LLM re-run, archived patches, QEMU follow-up): [docs/EVAL_ROUND4.md](docs/EVAL_ROUND4.md) and [logs/eval-round4/](logs/eval-round4/) (**14 / 20 = 70.0%** build cleanly; **14 / 16 = 87.5%** in-scope, **14 / 17 = 82.4%** conservative incl. `zenoh-pico`; `glog` 5/9 test binaries pass in QEMU in [logs/eval-round4-qemu/](logs/eval-round4-qemu/)).
- Native IPC demo: [examples/ipc-cjson](examples/ipc-cjson) (cJSON ported by portwright + QNX MsgSend/MsgReceive, run on QNX 8.0 in QEMU, log in logs/ipc-demo).
- Rule evidence: [docs/RULES_STATUS.md](docs/RULES_STATUS.md) (all **30 rules** in `rules/qnx80.yaml` documented: 16 `verified: true` and 14 `verified: false`; 19 of the original 22 confirmed by the 2026-12-05 SDP probe plus `MAP_ANON` and `qnx-sys-errno-h` / `qnx-termios-crtscts` verified on SDP 8.0.0).

## Results (QNX SDP 8.0.0 build 141, x86_64, QEMU)

> Pass/fail counts below come from each ported library's own test suite (our software running on QNX 8.0).
> They are not performance or functional evaluations of QNX software; no timing values or OS comparisons are published.

| Library (stars) | Human edits to reach a QNX build | Iterations | How | Tests on QNX 8.0 | Evidence |
|---|---|---|---|---|---|
| cpptrace (1.5k) — upstream asks for QNX (#235) | **0** | 3 | 5 matched build rules + 2 `/proc` static hazard rules | **155 / 155 pass** | logs/auto-cpptrace/AUTOPORT_REPORT.md, qemu-tests3.log |
| libzmq (11k) — CMake build fails on QNX 8.0 as shipped | **0** (LLM path, learned rules disabled) | 3 | Gemini 3.6 Flash + gpt-oss-120b (free tiers), each fix build-gated | 106 pass · 9 skipped (exit 77) · 3 fail | logs/auto-libzmq-llm2/ |
| libzmq, rule path | 0 in the final run (2 rules were added after reading its first failure) | 2 | rules | **109 pass** · 9 skipped · 2 fail | logs/auto-libzmq/ |
| spdlog (26k) | **0**, no new rules | 3 | 2 rules learned earlier on libzmq + 1 seed rule | example OK; **216 / 216 test cases pass when run individually**; whole-suite run crashes (open) | logs/auto-spdlog-2026-11-28-original/ (autoport + tests), logs/debug/spdlog-crash.log, logs/investigate/ |

Headline: **3 of 3 libraries reached a QNX 8.0 build with zero human code edits**; on target, cpptrace passes 155/155,
libzmq passes 109 of 111 non-skipped test programs (rule path), spdlog passes all 216 cases individually.

Open issues and environment-only failures are listed in `docs/RESULTS.md`.

Every number links to a log in `logs/`. Details: `targets/ports/*/PORT_STATUS.md`, `docs/CPPTRACE_HUMAN_VS_AUTO.md`,
`docs/LLM_FALLBACK_RESULT.md`.

**Scale-out:** 10 popular C/C++ libraries, 10 / 10 build for QNX 8.0 with no human edits, 3 pass all of their own tests on QNX, 6 pass most, 1 untested. Full table with every failure listed: [docs/RESULTS10.md](docs/RESULTS10.md).

**Community follow-up (2026-12-08):** After a `r/QNX` suggestion (`u/JohnAtQNX`) asking about Bluetooth on Raspberry Pi 4/5, `portwright` cross-built `bluekitchen/btstack` (`port/posix-h4`) for QNX 8.0 `aarch64le` in 3 iterations with zero hand edits (`libbtstack.a`, `gatt_counter`, `spp_counter` — [logs/auto-btstack-aarch64le](logs/auto-btstack-aarch64le/AUTOPORT_REPORT.md)), and verified 242 targets plus BTstack crypto tests in QNX 8.0 `x86_64` QEMU (build log: [logs/auto-btstack-x86_64/x86-build.log](logs/auto-btstack-x86_64/x86-build.log); QEMU run: [logs/auto-btstack-x86_64/qemu-btstack.log](logs/auto-btstack-x86_64/qemu-btstack.log)).

## Upstream status

- cpptrace: [jeremy-rifkin/cpptrace#340](https://github.com/jeremy-rifkin/cpptrace/pull/340), a hand-minimized version of the port (7 files, +71/-2), closes the "Are we gonna support qnx?" issue #235.
- qnx-ports/build-files: [qnx-ports/build-files#366](https://github.com/qnx-ports/build-files/pull/366), `ports/cpptrace/` QNX SDP 8.0 contribution (`x86_64` QEMU 155/155 + `aarch64le` 177/177 targets; Linux SDP 8.0 `make install` for both architectures verified in [logs/pr366-verify/](logs/pr366-verify/)).
- libzmq: [zeromq/libzmq#4956](https://github.com/zeromq/libzmq/pull/4956), a 7-line CMake fix for QNX 8.0.
- spdlog: not sent upstream. Its maintainer declined QNX support in [gabime/spdlog#3568](https://github.com/gabime/spdlog/pull/3568); we respect that, and keep the spdlog patch here as an externally maintained patch.

## How it works

```
unmodified checkout ──► qcc/q++ build ──► parse diagnostics ──► match rules (rules/qnx80.yaml, each with a QNX doc link)
        ▲                                                          │ no rule? ──► LLM proposes edits (gemini / groq / ... )
        │                                                          ▼
        └──────────── rebuild; keep edit only if errors drop ◄── apply recipe
                                   │ build OK
                                   ▼
               static scan for runtime hazards (/proc/self/exe, /proc/self/maps)
                                   ▼
          boot QNX 8.0 in QEMU (mkqnximage) ──► run the project's tests ──► patch + report + upstream PR draft
```

QNX-specific knowledge lives in `rules/qnx80.yaml`; rules marked `verified: true` were checked against a real
SDP 8.0 install or on target. LLM-learned rules go to `rules/learned.yaml` as `verified: false` until reviewed.

## Quick start (no QNX hardware, no Linux PC needed)

1. Get the free QNX Everywhere license (non-commercial) and deploy it to yourself in the myQNX License Manager.
2. Open this repository in GitHub Codespaces (Ubuntu 24.04 x86_64, 2 cores is enough). The dev container installs QEMU.
3. Install the SDP headlessly (≈3.6 GB, ≈7 min):
   `QNX_USER=<myQNX email> bash scripts/setup-sdp.sh` (prompts for the password; activate the key it prints if asked:
   `~/qnx/qnxsoftwarecenter/qnxsoftwarecenter_clt -myqnx.user=... -myqnx.password=... -activateLicenseKey <key>`).
4. Build the QEMU test image: `bash scripts/make-vm.sh`
5. Port something: `bash scripts/autoport.sh spdlog https://github.com/gabime/spdlog.git v1.x "-DSPDLOG_BUILD_TESTS=ON" "tests/spdlog-utests"`
6. Optional LLM fallback: set `GEMINI_API_KEY` and/or `GROQ_API_KEY` (free tiers) as Codespaces secrets;
   choose models with `PORTWRIGHT_LLM=gemini,groq`, point `PORTWRIGHT_LLM=custom` at any OpenAI-compatible URL,
   or unset `PORTWRIGHT_LLM` to use the default free chain (nvidia, openrouter, gemini, groq, kilo, gemini-lite).

Build/run facts: QNX 8.0.0 (SDP 8.0 build 141), target x86_64 under QEMU 8.2 (`-cpu max`, TCG, no KVM),
toolchain qcc/q++ `-Vgcc_ntox86_64` (GCC front end, LLVM libc++). aarch64le cross-build also verified for cpptrace.

## Repository map

| Path | What |
|---|---|
| `src/portwright/autoport.py` | build → classify → patch loop, static hazard scan, reports |
| `src/portwright/envcheck.py` | separates environment/dependency failures from code-port failures |
| `src/portwright/llmfix.py` | model-agnostic LLM fallback with build-gated acceptance and CMake include() context collection |
| `rules/qnx80.yaml` | Linux→QNX 8.0 differences with regexes, fix recipes and QNX doc links |
| `scripts/qemu-run.py` | boots QNX 8.0 headless, runs commands on the serial console, per-command timeouts |
| `targets/ports/*` | patches, status and upstream PR drafts per library |
| `logs/` | raw evidence for every claim above |
| `docs/CODELAB.md` | step-by-step tutorial |

## License

Apache-2.0. Upstream projects keep their own licenses; this repo stores only patches.
