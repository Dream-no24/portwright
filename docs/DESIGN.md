# portwright Architecture & Safety Design

## System Architecture

```mermaid
flowchart LR
    Repo["Upstream Linux/POSIX Repo"] --> Detect["buildsys.py: Detect CMake/Meson/Autotools/Make"]
    PortYaml["targets/ports/<name>/port.yaml"] --> CLI["cli.py"]
    Detect --> Build["buildsys.py: QNX SDP 8.0 Cross-Build (qcc/q++)"]
    Build -->|stdout/stderr| Diag["diagnostics.py: Structured Diagnostic Parser"]
    Diag --> Rules["rules.py + rules/qnx80.yaml: Classify QNX 8.0 Differences"]
    Rules --> Provider{"llm.py: Provider"}
    Provider -->|"none (deterministic)"| Recipes["Rule Auto-Patch Recipes"]
    Provider -->|"gemini (GEMINI_API_KEY)"| Gemini["Gemini API (#ifdef __QNX__ prompt)"]
    Recipes --> Patcher["patcher.py: Git Worktree + Guard Check"]
    Gemini --> Patcher
    Patcher -->|rebuild| Build
    Build -->|success| QEMU["qemu.py: mkqnximage + qemu-system-x86_64 + scp/ssh"]
    QEMU --> JUnit["JUnit XML"]
    Patcher --> Report["report.py: qnx-ports/build-files + PORT_REPORT.md + UPSTREAM_PR.md"]
    JUnit --> Report
```

## Iterative Fix Loop

```mermaid
flowchart TD
    Start["Create isolated git worktree branch"] --> Iter{"iteration <= max_iterations"}
    Iter -->|No| StopMax["Stop & emit partial report"]
    Iter -->|Yes| CrossBuild["Cross-build with QNX SDP 8.0 toolchain"]
    CrossBuild -->|Exit 0| Pass["Proceed to QEMU test & packaging"]
    CrossBuild -->|Errors| Parse["Parse compiler/linker diagnostics"]
    Parse --> Classify["Match rules/qnx80.yaml"]
    Classify --> Propose["Propose minimal #ifdef __QNX__ / if(QNX) patch"]
    Propose -->|manual_required| StopManual["Stop with actionable rule guidance"]
    Propose -->|unified diff| GuardCheck["Check #ifdef __QNX__ guard on C/C++ hunks"]
    GuardCheck --> Apply["git apply --check && git apply && commit in worktree"]
    Apply --> Iter
```

## Safety Guarantees

1. **Agent Never Pushes Upstream Automatically**:
   - `portwright` has no `git push`, `gh pr create`, or remote-mutation command.
   - `WorktreeManager.assert_never_push` explicitly blocks `push` arguments, and upstream contributions are emitted strictly as a local review artifact (`UPSTREAM_PR.md`) plus a patch series (`patches/*.patch`).
2. **Isolated Git Worktrees**:
   - All patch attempts happen inside a dedicated `git worktree` branch (`portwright/qnx-<arch>-<timestamp>`), leaving the user's primary working tree untouched.
3. **Minimal `#ifdef __QNX__` Guards**:
   - C/C++ source patches are instructed and checked (`validate_qnx_guards`) to wrap QNX-specific behavior in `#ifdef __QNX__` / `#ifndef __QNX__`, and CMake changes in `if(QNX)`, preventing regressions on Linux, macOS, and Windows.
4. **No Proprietary SDP Redistribution**:
   - `docker/Dockerfile` expects QNX SDP 8.0 to be mounted read-only at `/opt/qnx800` at runtime. No QNX binaries or headers are stored in this repository.
5. **Explicit Uncertainty Marking (`TODO-verify`)**:
   - Any QNX SDP 8.0 detail that has not been verified against a live SDP 8.0 environment (such as exact `mkqnximage` flags, `libepoll` shim availability, or `qcc` GCC major version) is marked `TODO-verify` in code, YAML rules, and documentation.
