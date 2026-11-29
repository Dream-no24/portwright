# Ten libraries, ported to QNX 8.0 with zero human edits

QNX SDP 8.0.0 (build 141), x86_64, tests run in QEMU. Every patch below was written by portwright
(documented rules first, model fallback second); no person edited any library source.
Pass/fail counts are each library's own tests running on QNX 8.0. They describe the ported
libraries, not QNX itself; no timing values are reported.

| # | Library (version) | Builds on QNX 8.0 | How | Patch | Library's own tests on QNX 8.0 | Verdict |
|---|---|---|---|---|---|---|
| 1 | cpptrace (91b6b78) | yes, 3 builds | 5 documented rules + /proc run-time scans | 9 files, +104/-5 | 155 / 155 pass | success |
| 2 | libzmq (4649337) | yes, 3 builds | model fallback (rules switched off): Gemini 3.6 Flash + gpt-oss-120b | 2 files, +6 | 106 pass, 9 skip (exit 77), 3 fail | partial |
| 3 | spdlog (71ab85c) | yes, 3 builds | 3 existing rules, none new | 1 file, +9 | 216 / 216 unit tests pass when run one by one; one combined run crashes | partial |
| 4 | cJSON (v1.7.19) | yes, unmodified | nothing to fix | none | 18 / 20 test programs pass; json_patch_tests cannot find its data files in the guest, misc_tests crashes | partial |
| 5 | fmt (12.2.1) | yes, 2 builds | rule `qnx-missing-lregex` | 1 file, +4 | 567 / 569 tests pass; 2 printf float-formatting tests fail | partial |
| 6 | zlib-ng (2.3.3) | yes, unmodified | nothing to fix | none | example, infcover: 2 / 2 pass | success |
| 7 | yaml-cpp (0.9.0) | yes, unmodified | nothing to fix | none | 1007 / 1008 pass (NodeTest.FloatingPrecisionDouble fails) | partial |
| 8 | Mbed TLS (v3.6.8) | yes, 3 builds | rule `qnx-missing-lsocket` | 1 file, +4 | `selftest`: all tests pass | success |
| 9 | libuv (v1.53.0) | yes, 3 builds | model fallback: Gemini 3.6 Flash added `-lm` (+ `/proc/self/exefile` rule) | 2 files, +20/-1 | 434 / 472 pass; 38 fail, mostly Unix-domain pipe and some fs tests | partial |
| 10 | Eclipse Paho MQTT C (v1.3.16) | yes, 2 builds | rule `qnx-endian-netbyte` | 1 file, +4 | not run: the tests need an MQTT broker | build only |

**Summary: 10 / 10 build for QNX 8.0 with no human edits. 3 pass all of their own tests, 6 pass most, 1 was not tested.**

## Honest notes
- Rules added during this run: `qnx-missing-lregex` (fmt) and `qnx-endian-netbyte` (paho.mqtt.c) were written after the
  first attempt failed, checked against the SDP files (`libregex.a`; `htobe32` only in `<net/netbyte.h>`), and then
  the library was re-run from an unmodified checkout. The same happened for libzmq earlier.
- The first scale-out run also exposed a portwright bug: linker-only errors (no source line) never reached the model
  fallback. Fixed in `llmfix.py`; libuv's `-lm` fix came through that path.
- Test-harness fixes (not library fixes): shared libraries are now copied into the guest, tests run as the non-root
  `qnxuser` (libuv refuses to run as root), and test data files are not yet copied (cJSON json_patch_tests).
- Not yet investigated: cJSON misc_tests crash, the fmt/yaml-cpp floating-point formatting differences, libuv pipe
  tests, spdlog combined-run crash, libzmq test_reconnect_ivl.

Logs for each row: `logs/auto-<name>/` (AUTOPORT_REPORT.md, autoport.json, patch, qemu-tests.log).
