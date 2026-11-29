# Add a QNX 8.0 build check to any CMake repository

```yaml
# .github/workflows/qnx.yml
name: QNX 8.0
on: [push, pull_request]
jobs:
  qnx:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: Dream-no24/portwright@main
        with:
          qnx-user: ${{ secrets.QNX_USER }}
          qnx-password: ${{ secrets.QNX_PASSWORD }}
          cmake-args: -DBUILD_TESTING=ON
```

What happens on each push:
1. QNX SDP 8.0 is installed with your myQNX account (cached after the first run).
2. The repository is cross-built for QNX 8.0 x86_64.
3. If it fails, portwright applies its documented Linux-to-QNX fixes and rebuilds.
4. The job summary shows each build, the matched rules and the edits. The `portwright-qnx` artifact holds the patch and `report.html`.

The job fails only if the code still does not build after portwright's fixes (set `fail-on-error: false` to keep it informational).

Licensing: the SDP is downloaded with your own account and stays in your own Actions cache. The free QNX license is for non-commercial use; check that your project qualifies.
