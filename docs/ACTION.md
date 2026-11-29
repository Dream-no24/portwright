# Add a QNX 8.0 build check to any CMake repository

The action needs QNX SDP 8.0 on the runner. Two supported ways:

**A. Self-hosted runner with the SDP already installed (recommended).** Install the SDP once with your
myQNX account (`scripts/setup-sdp.sh`), register the machine as a
[self-hosted runner](https://docs.github.com/actions/hosting-your-own-runners), and point the action at it:

```yaml
# .github/workflows/qnx.yml
name: QNX 8.0
on: [push, pull_request]
jobs:
  qnx:
    runs-on: [self-hosted, linux, x64]
    steps:
      - uses: actions/checkout@v4
      - uses: Dream-no24/portwright@main
        with:
          sdp-path: /opt/qnx800
          cmake-args: -DBUILD_TESTING=ON
```

The SDP and its license stay on your machine; no license is activated per run.

**B. GitHub-hosted runner with a cached SDP.** Pass `qnx-user`, `qnx-password` and `qnx-license-key` as secrets;
the first run installs the SDP and caches it. Each install on a fresh runner activates your license once, so
keep the cache warm. In our own test (2026-11-29) the license step passed and the install started, but the
download from the QNX file server (support7.qnx.com) timed out from the GitHub-hosted runner, so we recommend A.

What happens on each push:
1. The repository is cross-built for QNX 8.0 x86_64.
2. If it fails, portwright applies its documented Linux-to-QNX fixes and rebuilds.
3. The job summary shows each build, the matched rules and the edits. The `portwright-qnx` artifact holds the patch and `report.html`.

The job fails only if the code still does not build after portwright's fixes (set `fail-on-error: false` to keep it informational).

**Try it without GitHub:** `bash scripts/action-local.sh <checkout> "<cmake args>"` runs the same step on your machine.
Example run on Eclipse Paho MQTT C: `logs/action-local-paho/`.

Licensing: the free QNX license is for non-commercial use; check that your project qualifies.
