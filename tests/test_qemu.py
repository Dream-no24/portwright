"""Tests for QNX QEMU test output parsing, JUnit XML emission, and missing-tool handling."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from portwright.qemu import (
    QemuConfig,
    QemuToolMissingError,
    parse_test_output,
    run_qemu_tests,
    write_junit_xml,
)


def test_parse_gtest_and_emit_junit_xml(tmp_path: Path) -> None:
    gtest_output = """
[==========] Running 2 tests from 1 test suite.
[  RUN      ] TraceTest.ResolvesFrames
[       OK ] TraceTest.ResolvesFrames
[  RUN      ] TraceTest.HandlesEmpty
[  FAILED  ] TraceTest.HandlesEmpty
"""
    cases = parse_test_output("unittest", gtest_output, returncode=1)
    assert len(cases) == 2
    assert cases[0].classname == "TraceTest"
    assert cases[0].name == "ResolvesFrames"
    assert cases[0].passed is True
    assert cases[1].passed is False

    junit_file = write_junit_xml(cases, tmp_path / "junit.xml")
    tree = ET.parse(junit_file)
    suite = tree.getroot().find("testsuite")
    assert suite is not None
    assert suite.attrib["tests"] == "2"
    assert suite.attrib["failures"] == "1"


def test_parse_ctest_output() -> None:
    ctest_output = """
    Start 1: unit
1/2 Test #1: unit .............................   Passed    0.05 sec
    Start 2: smoke
2/2 Test #2: smoke ............................***Failed    0.11 sec
"""
    cases = parse_test_output("ctest", ctest_output, returncode=8)
    assert len(cases) == 2
    assert cases[0].passed is True
    assert cases[1].passed is False
    assert cases[1].duration_s == pytest.approx(0.11)


def test_run_qemu_tests_raises_friendly_error_when_qemu_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    fake_bin = tmp_path / "unittest"
    fake_bin.write_text("#!/bin/sh\nexit 0\n")

    with pytest.raises(QemuToolMissingError):
        run_qemu_tests([fake_bin], QemuConfig(), tmp_path / "junit.xml")
