# Automatic patch vs. the by-hand qnx-ports port (same upstream tag)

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
