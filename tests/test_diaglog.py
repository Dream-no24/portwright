"""Tests for the build-*.log.errors preservation section (portwright.diaglog)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from portwright.diaglog import render_errors_section

LOG_WITH_COMPILE_ERROR = (
    "[ 54/96] Building CXX object src/core/CMakeFiles/core.dir/exception.cc.o\n"
    "/src/core/array.cc:41:10: fatal error: sys/epoll.h: No such file or directory\n"
    "compilation terminated.\n"
    "FAILED: [code=1] src/core/libcore.a \n"
    "ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory\n"
    "ninja: build stopped: cannot make progress due to previous errors.\n"
)

LOG_WITHOUT_COMPILE_ERROR = (
    "FAILED: [code=1] src/core/libcore.a \n"
    "ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory\n"
    "ninja: build stopped: cannot make progress due to previous errors.\n"
)

PLAIN_LOG = "/src/net.cpp:14:10: fatal error: sys/epoll.h: No such file or directory\n"


def test_render_preserves_compiler_error_verbatim_with_line_number() -> None:
    section = render_errors_section(LOG_WITH_COMPILE_ERROR)
    assert "archive step failed with missing objects: src/core/libcore.a" in section
    assert "4:FAILED: [code=1] src/core/libcore.a" in section
    assert "5:ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory" in section
    assert "--- earlier compiler errors for these objects (preserved verbatim) ---" in section
    assert "2:/src/core/array.cc:41:10: fatal error: sys/epoll.h: No such file or directory" in section
    assert "never compiled" not in section


def test_render_without_compiler_errors_notes_never_compiled() -> None:
    section = render_errors_section(LOG_WITHOUT_COMPILE_ERROR)
    assert "1:FAILED: [code=1] src/core/libcore.a" in section
    assert "note: no compiler diagnostics for the missing objects found in this log" in section
    assert "earlier compiler errors" not in section


def test_render_negative_control_plain_log_is_empty() -> None:
    assert render_errors_section(PLAIN_LOG) == ""
    assert render_errors_section("") == ""


def test_cli_matches_autoport_sh_invocation(tmp_path: Path) -> None:
    log = tmp_path / "build-1.log"
    log.write_text(LOG_WITH_COMPILE_ERROR, encoding="utf-8")
    errors = tmp_path / "build-1.log.errors"
    errors.write_text("6:FAILED: [code=1] src/core/libcore.a \n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "portwright.diaglog", str(log), "--out", str(errors)],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": "src", "PATH": "/usr/bin:/bin"},
        cwd=Path(__file__).resolve().parents[1],
    )
    assert proc.returncode == 0, proc.stderr
    merged = errors.read_text(encoding="utf-8")
    assert merged.startswith("6:FAILED: [code=1] src/core/libcore.a \n")
    assert "2:/src/core/array.cc:41:10: fatal error: sys/epoll.h" in merged


def test_cli_negative_control_appends_nothing(tmp_path: Path) -> None:
    log = tmp_path / "build-1.log"
    log.write_text(PLAIN_LOG, encoding="utf-8")
    errors = tmp_path / "build-1.log.errors"
    errors.write_text("1:/src/net.cpp:14:10: fatal error\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "portwright.diaglog", str(log), "--out", str(errors)],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": "src", "PATH": "/usr/bin:/bin"},
        cwd=Path(__file__).resolve().parents[1],
    )
    assert proc.returncode == 0
    assert errors.read_text(encoding="utf-8") == "1:/src/net.cpp:14:10: fatal error\n"


def test_fixture_log_in_repo_reproduces_earlier_compiler_error() -> None:
    log = Path(__file__).resolve().parent / "fixtures" / "archive_missing" / "build-1.log"
    section = render_errors_section(log.read_text(encoding="utf-8"))
    assert "archive step failed with missing objects: src/core/libcore.a" in section
    assert "2:/src/core/array.cc:41:10: fatal error: sys/epoll.h: No such file or directory" in section
