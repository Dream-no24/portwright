"""QNX 8.0 QEMU target runner: image creation, headless boot, SSH/SCP execution, and JUnit XML."""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from portwright.buildsys import discover_sdp


class QemuToolMissingError(RuntimeError):
    """Raised when mkqnximage, qemu-system-x86_64, ssh, or scp is unavailable."""


@dataclass(frozen=True)
class QemuConfig:
    """Configuration for building and booting a QNX 8.0 QEMU x86_64 target."""

    arch: str = "x86_64"
    image_dir: Path = Path(".portwright/qemu-x86_64")
    ssh_port: int = 2222
    ssh_host: str = "127.0.0.1"
    ssh_user: str = "qnxuser"  # TODO-verify: Confirm default SSH user/credentials in mkqnximage for SDP 8.0
    ssh_key: Path | None = None
    memory: str = "1024M"
    boot_timeout_s: int = 60
    remote_dir: str = "/tmp/portwright-tests"


@dataclass(frozen=True)
class TestCaseResult:
    """Single parsed test case result for JUnit XML emission."""

    __test__ = False

    name: str
    classname: str
    passed: bool
    duration_s: float = 0.0
    failure_message: str = ""
    stdout: str = ""


@dataclass(frozen=True)
class QemuTestRun:
    """Aggregate result of running upstream test binaries inside QNX QEMU."""

    success: bool
    cases: tuple[TestCaseResult, ...] = field(default_factory=tuple)
    junit_path: Path | None = None
    raw_logs: dict[str, str] = field(default_factory=dict)


# GoogleTest line patterns:
#   [       OK ] StackTraceTest.Basic
#   [  FAILED  ] StackTraceTest.Basic
_GTEST_LINE_RE = re.compile(
    r"^\[\s*(?P<status>OK|FAILED)\s*\]\s+(?P<full_name>[^\s(]+)(?:\s+\((?P<ms>\d+)\s*ms\))?"
)

# CTest line patterns:
#   1/2 Test #1: unittest .........................   Passed    0.04 sec
#   2/2 Test #2: integration ......................***Failed    0.12 sec
_CTEST_LINE_RE = re.compile(
    r"^\s*\d+/\d+\s+Test\s+#\d+:\s+(?P<name>\S+)\s+\.+[\s*]*(?P<status>Passed|Failed)\s+(?P<sec>[0-9.]+)\s+sec"
)


def parse_test_output(
    binary_name: str,
    output: str,
    returncode: int,
    duration_s: float = 0.0,
) -> list[TestCaseResult]:
    """Parse GoogleTest, CTest, or generic binary test output into TestCaseResult items."""
    cases: list[TestCaseResult] = []

    for line in output.splitlines():
        gtest = _GTEST_LINE_RE.match(line.strip())
        if gtest:
            full_name = gtest.group("full_name")
            if "." in full_name:
                suite, case = full_name.split(".", 1)
            else:
                suite, case = binary_name, full_name
            passed = gtest.group("status") == "OK"
            ms = int(gtest.group("ms")) if gtest.group("ms") else 0
            cases.append(
                TestCaseResult(
                    name=case,
                    classname=suite,
                    passed=passed,
                    duration_s=ms / 1000.0,
                    failure_message="" if passed else f"GoogleTest failure in {full_name}",
                    stdout=output if not passed else "",
                )
            )
            continue

        ctest = _CTEST_LINE_RE.match(line)
        if ctest:
            passed = ctest.group("status") == "Passed"
            cases.append(
                TestCaseResult(
                    name=ctest.group("name"),
                    classname=f"ctest.{binary_name}",
                    passed=passed,
                    duration_s=float(ctest.group("sec")),
                    failure_message="" if passed else f"CTest failure in {ctest.group('name')}",
                    stdout=output if not passed else "",
                )
            )

    if cases:
        return cases

    passed = returncode == 0
    return [
        TestCaseResult(
            name=binary_name,
            classname="qnx.qemu",
            passed=passed,
            duration_s=duration_s,
            failure_message="" if passed else f"Test binary exited with code {returncode}",
            stdout=output,
        )
    ]


def write_junit_xml(
    cases: Sequence[TestCaseResult],
    output_path: Path,
    suite_name: str = "qnx-qemu",
) -> Path:
    """Serialize TestCaseResult records to standard JUnit XML."""
    failures = sum(1 for c in cases if not c.passed)
    total_time = sum(c.duration_s for c in cases)

    testsuites = ET.Element("testsuites")
    testsuite = ET.SubElement(
        testsuites,
        "testsuite",
        attrib={
            "name": suite_name,
            "tests": str(len(cases)),
            "failures": str(failures),
            "errors": "0",
            "time": f"{total_time:.4f}",
        },
    )

    for case in cases:
        tc_el = ET.SubElement(
            testsuite,
            "testcase",
            attrib={
                "name": case.name,
                "classname": case.classname,
                "time": f"{case.duration_s:.4f}",
            },
        )
        if not case.passed:
            fail_el = ET.SubElement(
                tc_el,
                "failure",
                attrib={"message": case.failure_message or "Test failed"},
            )
            fail_el.text = case.stdout

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(testsuites)
    ET.indent(tree, space="  ")
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return output_path


def _require_tool(name: str, hint: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise QemuToolMissingError(f"Required tool '{name}' not found in PATH. {hint}")
    return path


def build_qnx_image(config: QemuConfig, sdp_root: Path | None = None) -> Path:
    """Create a headless QNX 8.0 QEMU disk/boot image using mkqnximage."""
    discover_sdp(sdp_root=sdp_root)
    mkqnximage = _require_tool(
        "mkqnximage",
        "Ensure QNX SDP 8.0 is sourced (`source /opt/qnx800/qnxsdp-env.sh`).",
    )
    if config.arch != "x86_64":
        raise QemuToolMissingError(
            f"QEMU target runner currently targets x86_64 (requested '{config.arch}')."
        )

    image_dir = Path(config.image_dir).resolve()
    image_dir.mkdir(parents=True, exist_ok=True)

    # TODO-verify: Confirm exact non-interactive mkqnximage flags and output disk filename in QNX SDP 8.0.
    cmd = [
        mkqnximage,
        "--type=qemu",
        f"--arch={config.arch}",
        "--noprompt",
    ]
    proc = subprocess.run(
        cmd,
        cwd=image_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"mkqnximage failed:\n{proc.stdout}")
    return image_dir


def _find_qemu_disk_image(image_dir: Path) -> Path:
    # TODO-verify: Verify exact image filename generated by mkqnximage in SDP 8.0.
    for pattern in ("*.qcow2", "*.img", "*.vmdk", "output/*.img", "output/*.qcow2"):
        matches = sorted(image_dir.glob(pattern))
        if matches:
            return matches[0]
    raise QemuToolMissingError(
        f"No QEMU disk image found in {image_dir}. Run mkqnximage first."
    )


def wait_for_ssh(host: str, port: int, timeout_s: int = 60) -> None:
    """Poll a TCP port until the QNX QEMU guest SSH daemon accepts connections."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1.0)
            if sock.connect_ex((host, port)) == 0:
                return
        time.sleep(1.0)
    raise TimeoutError(
        f"Timed out after {timeout_s}s waiting for QNX QEMU SSH on {host}:{port}"
    )


def _ssh_base_args(config: QemuConfig) -> list[str]:
    args = [
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        "-o",
        "ConnectTimeout=10",
    ]
    if config.ssh_key is not None:
        args.extend(["-i", str(config.ssh_key)])
    return args


def run_qemu_tests(
    binaries: Sequence[Path],
    config: QemuConfig,
    junit_path: Path,
    sdp_root: Path | None = None,
    build_image: bool = True,
) -> QemuTestRun:
    """Boot a QNX 8.0 x86_64 QEMU target headless, copy test binaries via scp, run via ssh, and emit JUnit XML."""
    qemu_bin = _require_tool(
        "qemu-system-x86_64",
        "Install qemu-system-x86 (e.g. `apt-get install qemu-system-x86`).",
    )
    ssh_bin = _require_tool("ssh", "Install openssh-client.")
    scp_bin = _require_tool("scp", "Install openssh-client.")

    for binary in binaries:
        if not Path(binary).is_file():
            raise FileNotFoundError(f"Test binary does not exist: {binary}")

    image_dir = (
        build_qnx_image(config, sdp_root=sdp_root)
        if build_image
        else Path(config.image_dir).resolve()
    )
    disk_image = _find_qemu_disk_image(image_dir)

    # TODO-verify: Confirm exact QEMU machine/NIC/serial flags expected by QNX 8.0 mkqnximage output.
    qemu_cmd = [
        qemu_bin,
        "-m",
        config.memory,
        "-nographic",
        "-drive",
        f"file={disk_image},if=virtio",
        "-netdev",
        f"user,id=net0,hostfwd=tcp::{config.ssh_port}-:22",
        "-device",
        "virtio-net-pci,netdev=net0",
    ]
    qemu_proc = subprocess.Popen(
        qemu_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    all_cases: list[TestCaseResult] = []
    raw_logs: dict[str, str] = {}

    try:
        wait_for_ssh(config.ssh_host, config.ssh_port, timeout_s=config.boot_timeout_s)
        ssh_opts = _ssh_base_args(config)
        target = f"{config.ssh_user}@{config.ssh_host}"

        subprocess.run(
            [ssh_bin, "-p", str(config.ssh_port), *ssh_opts, target, f"mkdir -p {config.remote_dir}"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        for binary in binaries:
            bin_path = Path(binary)
            remote_bin = f"{config.remote_dir}/{bin_path.name}"
            subprocess.run(
                [scp_bin, "-P", str(config.ssh_port), *ssh_opts, str(bin_path), f"{target}:{remote_bin}"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            t0 = time.monotonic()
            run_proc = subprocess.run(
                [
                    ssh_bin,
                    "-p",
                    str(config.ssh_port),
                    *ssh_opts,
                    target,
                    f"chmod +x {remote_bin} && {remote_bin}",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            elapsed = time.monotonic() - t0
            output = run_proc.stdout or ""
            raw_logs[bin_path.name] = output
            all_cases.extend(
                parse_test_output(
                    binary_name=bin_path.name,
                    output=output,
                    returncode=run_proc.returncode,
                    duration_s=elapsed,
                )
            )
    finally:
        qemu_proc.terminate()
        try:
            qemu_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            qemu_proc.kill()

    written_junit = write_junit_xml(all_cases, junit_path)
    success = bool(all_cases) and all(c.passed for c in all_cases)
    return QemuTestRun(
        success=success,
        cases=tuple(all_cases),
        junit_path=written_junit,
        raw_logs=raw_logs,
    )
