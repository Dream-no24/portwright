"""Build-system detection and QNX SDP 8.0 cross-build execution."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml

SUPPORTED_ARCHS: tuple[str, ...] = ("x86_64", "aarch64le")

# TODO-verify: Confirm exact GNU/QNX host triplets accepted by autotools config.sub for QNX 8.0.
AUTOTOOLS_HOSTS: dict[str, str] = {
    "x86_64": "x86_64-pc-nto-qnx8.0.0",
    "aarch64le": "aarch64-unknown-nto-qnx8.0.0",
}

QNX_COMPILER_TARGETS: dict[str, str] = {
    "x86_64": "gcc_ntox86_64",
    "aarch64le": "gcc_ntoaarch64le",
}


class SdpNotFoundError(RuntimeError):
    """Raised when QNX SDP 8.0 tools or environment variables cannot be located."""


class BuildSystemError(RuntimeError):
    """Raised when build system detection or command generation fails."""


@dataclass(frozen=True)
class BuildSystemDetection:
    """Result of inspecting a project directory for build configuration files."""

    system: str
    marker_file: Path
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class SdpEnvironment:
    """Resolved QNX SDP 8.0 host/target environment."""

    sdp_root: Path | None
    qnx_host: Path
    qnx_target: Path
    env_script: Path | None
    qcc_path: Path
    qpp_path: Path


@dataclass(frozen=True)
class BuildResult:
    """Outcome of a cross-compilation attempt."""

    success: bool
    returncode: int
    build_system: str
    arch: str
    build_dir: Path
    log: str
    commands: tuple[tuple[str, ...], ...] = field(default_factory=tuple)


def repo_root() -> Path:
    """Return the repository root directory containing toolchains/ and rules/."""
    root = Path(__file__).resolve().parents[2]
    if (root / "rules" / "qnx80.yaml").exists():
        return root  # source checkout
    return Path(__file__).resolve().parent / "data"  # pip install: bundled copy (scripts/sync-data.sh)


def default_toolchain_dir() -> Path:
    """Return the default directory containing QNX CMake toolchain files."""
    return repo_root() / "toolchains"


def detect_build_system(project_dir: Path) -> BuildSystemDetection:
    """Detect the upstream project's primary build system.

    Detection priority: CMake -> Meson -> autotools -> plain Make.
    """
    project_dir = Path(project_dir)
    if not project_dir.is_dir():
        raise BuildSystemError(f"Project directory does not exist: {project_dir}")

    cmake_file = project_dir / "CMakeLists.txt"
    if cmake_file.is_file():
        return BuildSystemDetection(
            system="cmake",
            marker_file=cmake_file,
            notes=("Detected CMakeLists.txt; will cross-compile with CMAKE_SYSTEM_NAME=QNX.",),
        )

    meson_file = project_dir / "meson.build"
    if meson_file.is_file():
        return BuildSystemDetection(
            system="meson",
            marker_file=meson_file,
            notes=("Detected meson.build; will generate a QNX cross-file.",),
        )

    for candidate in ("configure.ac", "configure.in", "configure"):
        auto_file = project_dir / candidate
        if auto_file.is_file():
            notes = ("Detected autotools project.",)
            if candidate != "configure":
                notes = (
                    f"Detected {candidate}; autoreconf may be required before ./configure.",
                )
            return BuildSystemDetection(
                system="autotools",
                marker_file=auto_file,
                notes=notes,
            )

    for candidate in ("GNUmakefile", "Makefile", "makefile"):
        make_file = project_dir / candidate
        if make_file.is_file():
            return BuildSystemDetection(
                system="make",
                marker_file=make_file,
                notes=("Detected plain Make project; will pass CC=qcc CXX=q++.",),
            )

    raise BuildSystemError(
        f"Could not detect a supported build system (CMake, Meson, autotools, or Make) in {project_dir}"
    )


def discover_sdp(
    sdp_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> SdpEnvironment:
    """Locate a sourced or mountable QNX SDP 8.0 installation.

    Raises SdpNotFoundError with actionable setup instructions if neither
    QNX_HOST/QNX_TARGET nor an accessible qnxsdp-env.sh is available.
    """
    environ = env if env is not None else os.environ
    qnx_host_str = environ.get("QNX_HOST")
    qnx_target_str = environ.get("QNX_TARGET")

    candidate_roots: list[Path] = []
    if sdp_root is not None:
        candidate_roots.append(Path(sdp_root))
    if environ.get("QNX_SDP_ROOT"):
        candidate_roots.append(Path(environ["QNX_SDP_ROOT"]))
    candidate_roots.append(Path("/opt/qnx800"))

    env_script: Path | None = None
    resolved_root: Path | None = None
    for root in candidate_roots:
        script = root / "qnxsdp-env.sh"
        if script.is_file():
            env_script = script
            resolved_root = root
            break

    if qnx_host_str and qnx_target_str:
        qnx_host = Path(qnx_host_str)
        qnx_target = Path(qnx_target_str)
        qcc = qnx_host / "usr" / "bin" / "qcc"
        qpp = qnx_host / "usr" / "bin" / "q++"
        if qcc.exists() and qpp.exists():
            return SdpEnvironment(
                sdp_root=resolved_root,
                qnx_host=qnx_host,
                qnx_target=qnx_target,
                env_script=env_script,
                qcc_path=qcc,
                qpp_path=qpp,
            )

    if env_script is not None and resolved_root is not None:
        host_guess = _find_host_dir(resolved_root)
        target_guess = resolved_root / "target" / "qnx"
        if host_guess is not None and target_guess.is_dir():
            qcc = host_guess / "usr" / "bin" / "qcc"
            qpp = host_guess / "usr" / "bin" / "q++"
            if qcc.exists() and qpp.exists():
                return SdpEnvironment(
                    sdp_root=resolved_root,
                    qnx_host=host_guess,
                    qnx_target=target_guess,
                    env_script=env_script,
                    qcc_path=qcc,
                    qpp_path=qpp,
                )

    raise SdpNotFoundError(
        "QNX SDP 8.0 was not found.\n"
        "To run QNX cross-builds or QEMU target tests:\n"
        "  1. Mount or install QNX SDP 8.0 (e.g. at /opt/qnx800).\n"
        "  2. Source the environment: `source /opt/qnx800/qnxsdp-env.sh`\n"
        "     (or pass `--sdp-root /path/to/qnx800`).\n"
        "Offline commands (`portwright plan`, diagnostics parsing, rule classification,\n"
        "and `pytest`) work without an SDP installation."
    )


def _find_host_dir(sdp_root: Path) -> Path | None:
    for rel in ("host/linux/x86_64", "host/linux/aarch64", "host/darwin/x86_64"):
        candidate = sdp_root / rel
        if candidate.is_dir():
            return candidate
    return None


def validate_arch(arch: str) -> str:
    """Validate that the requested QNX target architecture is supported."""
    if arch not in SUPPORTED_ARCHS:
        raise BuildSystemError(
            f"Unsupported QNX architecture '{arch}'. Expected one of: {', '.join(SUPPORTED_ARCHS)}"
        )
    return arch


def toolchain_file_for_arch(arch: str, toolchain_dir: Path | None = None) -> Path:
    """Return the CMake toolchain path for the given QNX architecture."""
    validate_arch(arch)
    base = Path(toolchain_dir) if toolchain_dir is not None else default_toolchain_dir()
    tc_path = base / f"qnx-{arch}.cmake"
    if not tc_path.is_file():
        raise BuildSystemError(f"CMake toolchain file not found: {tc_path}")
    return tc_path


def write_meson_cross_file(
    output_path: Path,
    arch: str,
    sdp: SdpEnvironment,
) -> Path:
    """Generate a Meson cross-file targeting QNX SDP 8.0."""
    validate_arch(arch)
    target_flag = QNX_COMPILER_TARGETS[arch]
    cpu_family = "x86_64" if arch == "x86_64" else "aarch64"
    cpu = "x86_64" if arch == "x86_64" else "armv8-a"
    ar_bin = "ntox86_64-ar" if arch == "x86_64" else "ntoaarch64-ar"
    strip_bin = "ntox86_64-strip" if arch == "x86_64" else "ntoaarch64-strip"

    content = (
        "[binaries]\n"
        f"c = '{sdp.qcc_path}'\n"
        f"cpp = '{sdp.qpp_path}'\n"
        f"ar = '{sdp.qnx_host / 'usr' / 'bin' / ar_bin}'\n"
        f"strip = '{sdp.qnx_host / 'usr' / 'bin' / strip_bin}'\n"
        "\n"
        "[built-in options]\n"
        f"c_args = ['-V{target_flag}']\n"
        f"cpp_args = ['-V{target_flag}']\n"
        "\n"
        "[host_machine]\n"
        "system = 'qnx'\n"
        f"cpu_family = '{cpu_family}'\n"
        f"cpu = '{cpu}'\n"
        "endian = 'little'\n"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    return output_path


def load_port_manifest(port_yaml: Path) -> dict[str, Any]:
    """Load a port.yaml descriptor (such as targets/ports/cpptrace/port.yaml)."""
    data = yaml.safe_load(Path(port_yaml).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "name" not in data:
        raise BuildSystemError(f"Invalid port manifest: {port_yaml}")
    return data


def build_commands(
    project_dir: Path,
    build_dir: Path,
    build_system: str,
    arch: str,
    toolchain_dir: Path | None = None,
    sdp: SdpEnvironment | None = None,
    extra_args: Sequence[str] | None = None,
) -> list[list[str]]:
    """Construct configure and build commands for the detected build system."""
    validate_arch(arch)
    extra = list(extra_args or ())
    project_dir = Path(project_dir)
    build_dir = Path(build_dir)

    if build_system == "cmake":
        tc_file = toolchain_file_for_arch(arch, toolchain_dir=toolchain_dir)
        configure_cmd = [
            "cmake",
            "-S",
            str(project_dir),
            "-B",
            str(build_dir),
            f"-DCMAKE_TOOLCHAIN_FILE={tc_file}",
            "-DCMAKE_SYSTEM_NAME=QNX",
            *extra,
        ]
        compile_cmd = ["cmake", "--build", str(build_dir), "--parallel"]
        return [configure_cmd, compile_cmd]

    if build_system == "meson":
        if sdp is None:
            raise SdpNotFoundError("Meson cross-file generation requires an SDP environment.")
        cross_file = write_meson_cross_file(
            build_dir / f"qnx-{arch}.meson.ini", arch=arch, sdp=sdp
        )
        setup_cmd = [
            "meson",
            "setup",
            str(build_dir),
            str(project_dir),
            "--cross-file",
            str(cross_file),
            *extra,
        ]
        compile_cmd = ["meson", "compile", "-C", str(build_dir)]
        return [setup_cmd, compile_cmd]

    if build_system == "autotools":
        target_flag = QNX_COMPILER_TARGETS[arch]
        host_triplet = AUTOTOOLS_HOSTS[arch]
        cmds: list[list[str]] = []
        if not (project_dir / "configure").is_file():
            cmds.append(["autoreconf", "-fi", str(project_dir)])
        configure_script = str(project_dir / "configure")
        cmds.append(
            [
                configure_script,
                f"--host={host_triplet}",
                f"CC=qcc -V{target_flag}",
                f"CXX=q++ -V{target_flag}",
                *extra,
            ]
        )
        cmds.append(["make", "-C", str(project_dir), "-j"])
        return cmds

    if build_system == "make":
        target_flag = QNX_COMPILER_TARGETS[arch]
        return [
            [
                "make",
                "-C",
                str(project_dir),
                f"CC=qcc -V{target_flag}",
                f"CXX=q++ -V{target_flag}",
                *extra,
            ]
        ]

    raise BuildSystemError(f"Unsupported build system: {build_system}")


def run_build(
    project_dir: Path,
    build_dir: Path,
    arch: str = "x86_64",
    sdp_root: Path | None = None,
    toolchain_dir: Path | None = None,
    extra_args: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> BuildResult:
    """Execute a QNX SDP 8.0 cross-build and capture full compiler/linker output."""
    project_dir = Path(project_dir).resolve()
    build_dir = Path(build_dir).resolve()
    validate_arch(arch)
    detection = detect_build_system(project_dir)
    sdp = discover_sdp(sdp_root=sdp_root, env=env)
    commands = build_commands(
        project_dir=project_dir,
        build_dir=build_dir,
        build_system=detection.system,
        arch=arch,
        toolchain_dir=toolchain_dir,
        sdp=sdp,
        extra_args=extra_args,
    )

    run_env = dict(os.environ if env is None else env)
    run_env["QNX_HOST"] = str(sdp.qnx_host)
    run_env["QNX_TARGET"] = str(sdp.qnx_target)
    run_env["PATH"] = f"{sdp.qnx_host / 'usr' / 'bin'}:{run_env.get('PATH', '')}"

    build_dir.mkdir(parents=True, exist_ok=True)
    log_chunks: list[str] = []

    for cmd in commands:
        tool_name = cmd[0]
        if not Path(tool_name).is_absolute() and shutil.which(tool_name, path=run_env["PATH"]) is None:
            raise BuildSystemError(
                f"Required build tool '{tool_name}' was not found in PATH."
            )

        quoted = " ".join(shlex.quote(part) for part in cmd)
        log_chunks.append(f"$ {quoted}\n")
        cwd = build_dir if detection.system == "autotools" and "configure" in cmd[0] else project_dir

        if sdp.env_script is not None:
            shell_cmd = f"source {shlex.quote(str(sdp.env_script))} >/dev/null 2>&1 && {quoted}"
            proc = subprocess.run(
                ["/bin/bash", "-c", shell_cmd],
                cwd=cwd,
                env=run_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        else:
            proc = subprocess.run(
                cmd,
                cwd=cwd,
                env=run_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        log_chunks.append(proc.stdout or "")
        if proc.returncode != 0:
            return BuildResult(
                success=False,
                returncode=proc.returncode,
                build_system=detection.system,
                arch=arch,
                build_dir=build_dir,
                log="".join(log_chunks),
                commands=tuple(tuple(c) for c in commands),
            )

    return BuildResult(
        success=True,
        returncode=0,
        build_system=detection.system,
        arch=arch,
        build_dir=build_dir,
        log="".join(log_chunks),
        commands=tuple(tuple(c) for c in commands),
    )
