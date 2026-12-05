# Evaluation against by-hand ports (qnx-ports), build only

**Question.** How often does portwright's rule engine alone (no model: the runner had no API keys) get a library that engineers at qnx-ports ported by hand to build for QNX 8.0 from the unmodified upstream tag, and how do its edits compare with theirs?

**Method.** For each project, qnx-ports keeps a fork with a QNX branch on top of an upstream tag. We ran `scripts/autoport.sh` on the upstream tag (QNX SDP 8.0.0 build 141, cross build with the repository toolchain file, ninja, at most 8 build iterations, tests switched off) and compared the files portwright changed with the files the qnx-ports branch changed (`scripts/eval/compare.mjs`, raw logs in `logs/eval-round1/` and `logs/eval-round2/`). The comparison is **build only**: no test was run in this evaluation, and a clean build is not a clean port.

**Round 1** (11 projects, rules as they were before this evaluation): **4 of 11** build with no human edit (catch2, libyaml, cJSON unmodified; AMQP-CPP after a 16-line automatic patch). The 7 failures showed several kinds of missing knowledge (libm, sys/syslog.h, strict-mode declarations, platform whitelists, a POSIX/XOPEN conflict, a CMake configure error).
| Project (tag) | portwright final build | build iterations | our patch | files qnx-ports changed (non-test) | our files also changed by qnx-ports |
| --- | --- | --- | --- | --- | --- |
| glog (v0.6.0) | rc 1 | 3 | 3 files changed, 48 insertions(+), 1 deletion(-) | 11 (11 incl. tests/docs) | 3 of 3 |
| catch2 (v3.6.0) | builds | 2 |  | 4 (6 incl. tests/docs) | 0 of 0 |
| jansson (v2.14) | rc 1 | 1 |  | 1 (1 incl. tests/docs) | 0 of 0 |
| libyaml (0.2.5) | builds | 2 |  | 1 (2 incl. tests/docs) | 0 of 0 |
| check (0.15.2) | rc 1 | 1 |  | 2 (2 incl. tests/docs) | 0 of 0 |
| g3log (2.6) | rc 1 | 1 |  | 6 (6 incl. tests/docs) | 0 of 0 |
| flatbuffers (v25.9.23) | rc 1 | 1 |  | 1 (1 incl. tests/docs) | 0 of 0 |
| amqp-cpp (v4.3.27) | builds | 2 | 1 file changed, 16 insertions(+), 1 deletion(-) | 1 (2 incl. tests/docs) | 0 of 1 |
| aws-c-common (v0.12.4) | rc 1 | 1 |  | 1 (1 incl. tests/docs) | 0 of 0 |
| dlt-daemon (v2.18.10) | rc 1 | 1 |  | 5 (7 incl. tests/docs) | 0 of 0 |
| cjson (v1.7.18) | builds | 2 |  | 4 (8 incl. tests/docs) | 0 of 0 |

**Learning step.** From those failures we added two rules (`qnx-link-libm`, `qnx-sys-syslog-h`) and widened two (`qnx-feature-test-macros`: realpath, stat, timer_settime/itimerspec, POSIX/XOPEN conflict; `qnx-unexpected-platform`: "Platform not supported"). These 11 projects were used to write the rules, so round 2 on them is **not** held out.

**Round 2** (the same 11, plus 4 projects not looked at before: libxml2, zenoh-pico, restbed, capnproto): the 11 now give **6 of 11** (jansson and flatbuffers are fixed by the new rules). The 4 held-out projects give **1 of 4** (libxml2 builds unmodified; zenoh-pico, restbed and capnproto do not build). Together **7 of 15** build with no human edit.
| Project (tag) | portwright final build | build iterations | our patch | files qnx-ports changed (non-test) | our files also changed by qnx-ports |
| --- | --- | --- | --- | --- | --- |
| glog (v0.6.0) | rc 1 | 3 | 3 files changed, 48 insertions(+), 1 deletion(-) | 11 (11 incl. tests/docs) | 3 of 3 |
| catch2 (v3.6.0) | builds | 2 |  | 4 (6 incl. tests/docs) | 0 of 0 |
| jansson (v2.14) | builds | 2 | 1 file changed, 4 insertions(+) | 1 (1 incl. tests/docs) | 1 of 1 |
| libyaml (0.2.5) | builds | 2 |  | 1 (2 incl. tests/docs) | 0 of 0 |
| check (0.15.2) | rc 1 | 2 | 1 file changed, 5 insertions(+) | 2 (2 incl. tests/docs) | 1 of 1 |
| g3log (2.6) | rc 1 | 1 |  | 6 (6 incl. tests/docs) | 0 of 0 |
| flatbuffers (v25.9.23) | builds | 2 | 1 file changed, 5 insertions(+) | 1 (1 incl. tests/docs) | 1 of 1 |
| amqp-cpp (v4.3.27) | builds | 2 | 1 file changed, 16 insertions(+), 1 deletion(-) | 1 (2 incl. tests/docs) | 0 of 1 |
| aws-c-common (v0.12.4) | rc 1 | 2 | 1 file changed, 5 insertions(+) | 1 (1 incl. tests/docs) | 1 of 1 |
| dlt-daemon (v2.18.10) | rc 1 | 1 |  | 5 (7 incl. tests/docs) | 0 of 0 |
| cjson (v1.7.18) | builds | 2 |  | 4 (8 incl. tests/docs) | 0 of 0 |
| libxml2 (v2.13.5) | builds | 2 |  | 1 (1 incl. tests/docs) | 0 of 0 |
| zenoh-pico (1.5.0) | rc 1 | 1 | 2 files changed, 7 insertions(+), 10 deletions(-) | 4 (4 incl. tests/docs) | 0 of 2 |
| restbed (4.8) | rc 1 | 1 |  | 2 (2 incl. tests/docs) | 0 of 0 |
| capnproto (v1.0.2) | rc 1 | 1 |  | 12 (12 incl. tests/docs) | 0 of 0 |

**Honest reading.**
- Where a build needed no source change (catch2, libyaml, cJSON, libxml2), qnx-ports still changed files (4, 1, 4 and 1 non-test files); we did not examine why, so this table does not show that those edits were needed to compile.
- Where portwright did patch (jansson, flatbuffers, check, aws-c-common, glog), its edits touched files the by-hand port also touched (mostly CMakeLists.txt; glog: 3 of 3), but it often stopped short: glog, check and aws-c-common still fail after one to three iterations, dlt-daemon, g3log, restbed and capnproto produce no patch at all.
- Rule-only coverage is therefore partial. The model fallback (used on libzmq and libuv) was not available in this batch, so it is not part of these numbers.
- Not measured: tests, run time, and whether the produced patches are what a maintainer would accept.
