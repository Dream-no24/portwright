# Evaluation Round 4: Multi-Provider Free LLM Re-Run & QEMU / `qnx-ports` Follow-Up (2026-12-10)

Build logs, patches, and `AUTOPORT_REPORT.md` files from GitHub Actions Run #7 (`48347644377`, commit `95f7cd0`, matching the 2026-12-09 multi-LLM evaluation configuration) are archived in `logs/eval-round4/`.

This round is **not** a frozen-rules run (compare `docs/EVAL_ROUND3.md` for the 2026-12-05 frozen-rules baseline of `9 / 20` and `11 / 20`). Before this re-run, commit `e089927` updated `rules/qnx80.yaml` with three `verified: false` diagnostic hints (no `auto_patch`: splitting `qnx-posix-xopen-conflict` and `qnx-posix-timer-redef` out of `qnx-feature-test-macros`, and adding `qnx-tcpctl-keepcnt`), improved CMake/Ninja diagnostics, and added multi-provider free LLM rotation (`nvidia, openrouter, gemini, groq, kilo, gemini-lite` + conditional `cloudflare`).

## 1. Archived 11 Failing-Set Re-Run Results (`logs/eval-round4/results.tsv`)

Using `SKIP_PHASE_A=1` on the 11 targets that failed under frozen rules (`12/05`), **5 reached a clean QNX 8.0 build (`final_build_rc=0`)**:

| Target (tag) | Set | Build rc | Patch | Evidence |
|---|---|---:|---|---|
| `glog` (`v0.6.0`) | Existing 15 | **0** | 5 files, +50/-4 | `logs/eval-round4/auto-glog-llm/` |
| `dlt-daemon` (`v2.18.10`) | Existing 15 | **0** | 1 file, +2 | `logs/eval-round4/auto-dlt-daemon-llm/` |
| `check` (`0.15.2`) | Existing 15 (**new pass**) | **0** | 2 files, +4 | `logs/eval-round4/auto-check-llm/` |
| `aws-c-common` (`v0.12.4`) | Existing 15 (**new pass**) | **0** | 1 file, +1/-1 | `logs/eval-round4/auto-aws-c-common-llm/` |
| `libwebsockets` (`v4.5.8`) | Round 3 set (**new pass**) | **0** | 2 files, +7 | `logs/eval-round4/auto-libwebsockets-llm/` |
| `g3log` (`2.6`) | Existing 15 (in-scope gap) | 1 | none (`Backtrace_INCLUDE_DIR` in `Build.cmake`) | `logs/eval-round4/auto-g3log-llm/` |
| `capnproto` (`v1.0.2`) | Existing 15 (in-scope gap) | 1 | none (`libkj.a` missing `array.c++.o`) | `logs/eval-round4/auto-capnproto-llm/` |
| `zenoh-pico` (`1.5.0`) | Existing 15 (borderline) | 1 | reverted (`CMakeLists.txt:198` QNX `FATAL_ERROR`) | `logs/eval-round4/auto-zenoh-pico-llm/` |
| `restbed` (`4.8`) | Existing 15 (env dep) | 1 | none (`asio` headers absent on host) | `logs/eval-round4/auto-restbed-llm/` |
| `libmetal` (`v2024.10.0`) | Round 3 (OS driver) | rc=124 | none (`PROJECT_SYSTEM` empty) | `logs/eval-round4/auto-libmetal-llm/` |
| `pistache` (`v0.4.26`) | Round 3 (`epoll`/`eventfd`) | 1 | reverted (kernel event loop redesign) | `logs/eval-round4/auto-pistache-llm/` |

Combined with the 9 frozen-rule passes (`Catch2`, `libyaml`, `cJSON`, `AMQP-CPP`, `jansson`, `flatbuffers`, `libxml2`, `nghttp2`, `brotli`):
- **Overall:** **14 / 20 (70.0%)** build cleanly with zero human edits (`11 / 15` existing, `3 / 5` Round 3, `4 / 9` R2+R3).
- **In-scope (`EVAL_ROUND3.md` denominator):** **14 / 16 (87.5%)** (`14 / 17 = 82.4%` conservatively including `zenoh-pico`).

## 2. QNX 8.0 QEMU Unit-Test Follow-Up (`logs/eval-round4-qemu/`)

To check runtime behavior beyond build-only verification, upstream test suites were built with the Run #7 patches and executed on QNX 8.0 `x86_64` in QEMU:

- **`glog` (`v0.6.0`, `logs/eval-round4-qemu/glog/qemu-tests.log`):** **5 / 9 test binaries passed** (`cleanup_immediately_unittest`, `cleanup_with_absolute_prefix_unittest`, `cleanup_with_relative_prefix_unittest`, `stl_logging_unittest`, `utilities_unittest`); `demangle_unittest` failed opening its test data file, and `logging_unittest`, `logging_custom_prefix_unittest`, `symbolize_unittest` aborted (`rc=134`).
- **`check` (`0.15.2`, `logs/eval-round4-qemu/check/qemu-tests.log`):** `check_nofork` exited `0`, and `check_check_fork` passed `test_inc`, `test_nofork_sideeffects`, and `test_nofork_pid`, while `check_check` / `check_check_export` hit `check_run.c:528: Error in call to timer_settime: Invalid argument` — an honest runtime difference surfaced by testing on QNX 8.0.
- **`aws-c-common` (`v0.12.4`, test-enabled check):** Enabling `-DBUILD_TESTING=ON -DALLOW_CROSS_COMPILED_TESTS=ON` revealed that `src/portwright/envcheck.py` previously treated `cannot find -lpthread` on test executables as a blocked external dependency; fixed in commit `c1c1135` (`_QNX_LIBC_BUILTINS`, now 59/59 unit tests passing).

## 3. `qnx-ports/build-files#366` Linux SDP 8.0 `make install` Verification (`logs/pr366-verify/`)

Verified `Dream-no24/build-files` branch `ports/cpptrace` (commit `d86b1ad2645e72d389c394ac186a75d2cc7f0a06`) on Ubuntu 24.04 with QNX SDP 8.0.0:

```bash
QNX_PROJECT_ROOT="$(pwd)/cpptrace" make -C build-files/ports/cpptrace install \
  INSTALL_ROOT_nto=/tmp/staging USE_INSTALL_ROOT=true JLEVEL=2
```

Both `aarch64le` and `x86_64` built and staged `libcpptrace.a`, `libdwarf.a`, `libzstd.a`, `cpptrace-config.cmake`, and headers cleanly (`logs/pr366-verify/make-install.log`, `staged-files.txt`).
