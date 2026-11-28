# portwright

An AI porting agent that takes a Linux/POSIX C/C++ open-source project and ports it to **QNX SDP 8.0**.

## What & Why

Porting C/C++ libraries and tools from Linux to QNX Neutrino RTOS (SDP 8.0) repeatedly hits the same POSIX/Linux-ism friction points: missing `-lsocket`, absent Linux-only headers (`<sys/epoll.h>`, `<sys/prctl.h>`, `<execinfo.h>`), `/proc/self/maps` vs `/proc/self/as`, C++ standard library namespace mismatches, and cross-compilation toolchain plumbing.

`portwright` automates this workflow end-to-end while keeping humans in control:

1. **Detect build system** (`CMake`, `Meson`, `autotools`, or plain `Make`).
2. **Cross-build for QNX SDP 8.0** in a Linux `x86_64` host environment with `qnxsdp-env.sh` sourced, `qcc`/`q++` compilers, `x86_64` and `aarch64le` CMake toolchains (`CMAKE_SYSTEM_NAME=QNX`).
3. **Parse compiler and linker logs** into structured diagnostics (`gcc`/`qcc`/`q++`, `ld`, `CMake`, `Meson`, `Make`).
4. **Classify diagnostics** against a curated YAML knowledge base ([`rules/qnx80.yaml`](rules/qnx80.yaml)) linking each issue to an explanation, fix recipe, and official QNX 8.0 documentation URL.
5. **Propose & apply minimal patches** guarded by `#ifdef __QNX__` / `if(QNX)` via a pluggable LLM interface (`gemini` via `GEMINI_API_KEY`, or `none` mode applying deterministic rule recipes) inside an isolated **git worktree**, then rebuild in a bounded loop.
6. **Verify on QNX 8.0 QEMU (`x86_64`)** via `mkqnximage --type=qemu --arch=x86_64`, headless `qemu-system-x86_64`, `scp`/`ssh` test execution, and **JUnit XML** output.
7. **Emit port artifacts**: a [`qnx-ports/build-files`](https://github.com/qnx-ports/build-files)-style port directory (`ports/<name>/Makefile`, `common.mk`), a numbered patch series, an evidence-backed `PORT_REPORT.md`, and an `UPSTREAM_PR.md` draft. `portwright` **never** pushes upstream automatically.

## Environment & Verification Claims

- **Target OS**: QNX Neutrino RTOS / QNX SDP **8.0**
- **Target QEMU Architecture**: `x86_64` (cross-build also supports `aarch64le`)
- **Toolchain**: `qcc` / `q++` (TODO-verify: confirm exact GCC major version — e.g. GCC 12 — in your installed QNX SDP 8.0 `qcc -V` output)
- **Unverified QNX Claims**: Because QNX SDP 8.0 is proprietary and not redistributed in this repository, any SDP-specific flags, headers, or `qnx-ports/build-files` conventions not yet verified against a live SDP 8.0 host are explicitly marked `TODO-verify` in source comments, toolchains, and [`rules/qnx80.yaml`](rules/qnx80.yaml).

## Quickstart

### 1. Local Python setup (runs tests and offline planning without QNX SDP)

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

### 2. Inspect a target project (no SDP required)

```bash
.venv/bin/portwright plan \
  --project /path/to/cpptrace \
  --port-yaml targets/ports/cpptrace/port.yaml \
  --arch x86_64
```

### 3. Cross-build & iterate in Docker with QNX SDP 8.0 mounted

QNX SDP 8.0 is **never baked into the Docker image**; mount your licensed host directory at `/opt/qnx800`:

```bash
docker build -f docker/Dockerfile -t portwright:latest .
docker run --rm -it \
  -v "$HOME/qnx800:/opt/qnx800:ro" \
  -v "$PWD:/workspace" \
  -e GEMINI_API_KEY \
  portwright:latest \
  bash -c "source /opt/qnx800/qnxsdp-env.sh && portwright run-all --project /path/to/cpptrace --port-yaml targets/ports/cpptrace/port.yaml --provider gemini"
```

To run without an LLM API key (deterministic rule recipes only):

```bash
portwright fix --project /path/to/project --provider none --max-iterations 3
```

## Example Target: `cpptrace`

[`targets/ports/cpptrace/port.yaml`](targets/ports/cpptrace/port.yaml) tracks porting [`jeremy-rifkin/cpptrace`](https://github.com/jeremy-rifkin/cpptrace) (see [issue #235](https://github.com/jeremy-rifkin/cpptrace/issues/235)).

## License

Licensed under the [Apache License 2.0](LICENSE).
