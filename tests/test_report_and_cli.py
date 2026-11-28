"""Tests for qnx-ports packaging, PORT_REPORT.md, UPSTREAM_PR.md, and CLI commands."""

from __future__ import annotations

from pathlib import Path

from portwright.cli import main
from portwright.patcher import PatchRecord
from portwright.qemu import TestCaseResult, write_junit_xml
from portwright.report import emit_port_package
from portwright.rules import RuleKnowledgeBase


def test_emit_port_package_generates_expected_layout(tmp_path: Path) -> None:
    kb = RuleKnowledgeBase.from_yaml()
    junit_path = write_junit_xml(
        [TestCaseResult(name="basic", classname="TraceTest", passed=True, duration_s=0.02)],
        tmp_path / "junit.xml",
    )
    patch_file = tmp_path / "0001.patch"
    patch_file.write_text("--- a/CMakeLists.txt\n+++ b/CMakeLists.txt\n", encoding="utf-8")

    artifacts = emit_port_package(
        output_dir=tmp_path / "out",
        port_name="cpptrace",
        version="0.7.3",
        upstream_repo="https://github.com/jeremy-rifkin/cpptrace",
        arch="x86_64",
        build_system="cmake",
        build_success=True,
        patches=[
            PatchRecord(
                iteration=1,
                patch_path=patch_file,
                rule_ids=("qnx-backtrace-libbacktrace",),
                doc_urls=("https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/b/bt_get_backtrace.html",),
                rationale="Use QNX libbacktrace under __QNX__.",
                unified_diff="--- a/CMakeLists.txt\n+++ b/CMakeLists.txt\n",
                provider="none",
            )
        ],
        kb=kb,
        junit_path=junit_path,
        upstream_issue="https://github.com/jeremy-rifkin/cpptrace/issues/235",
    )

    assert artifacts.makefile.is_file()
    assert "recurse.mk" in artifacts.makefile.read_text(encoding="utf-8")
    assert artifacts.common_mk.is_file()
    assert "CMAKE_SYSTEM_NAME=QNX" in artifacts.common_mk.read_text(encoding="utf-8")
    assert len(artifacts.patch_files) == 1
    report_text = artifacts.report_md.read_text(encoding="utf-8")
    assert "qnx-backtrace-libbacktrace" in report_text
    assert "1/1 passed" in report_text
    pr_text = artifacts.upstream_pr_md.read_text(encoding="utf-8")
    assert "https://github.com/jeremy-rifkin/cpptrace/issues/235" in pr_text


def test_cli_plan_and_package_and_missing_sdp_exit_code(
    tmp_path: Path, capsys: object
) -> None:
    proj = tmp_path / "demo"
    proj.mkdir()
    (proj / "CMakeLists.txt").write_text("project(demo CXX)\n")

    rc_plan = main(["plan", "--project", str(proj), "--arch", "x86_64", "--json"])
    assert rc_plan == 0

    rc_pkg = main(
        [
            "package",
            "--project",
            str(proj),
            "--port-yaml",
            "targets/ports/cpptrace/port.yaml",
            "--output-dir",
            str(tmp_path / "pkg-out"),
        ]
    )
    assert rc_pkg == 0
    assert (tmp_path / "pkg-out" / "ports" / "cpptrace" / "PORT_REPORT.md").is_file()

    rc_build = main(
        [
            "build",
            "--project",
            str(proj),
            "--sdp-root",
            str(tmp_path / "no-sdp"),
        ]
    )
    assert rc_build == 2
