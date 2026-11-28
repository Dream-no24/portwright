"""Tests for build system detection, toolchain lookup, and missing-SDP friendliness."""

from __future__ import annotations

from pathlib import Path

import pytest

from portwright.buildsys import (
    BuildSystemError,
    SdpNotFoundError,
    build_commands,
    detect_build_system,
    discover_sdp,
    load_port_manifest,
    repo_root,
    run_build,
    toolchain_file_for_arch,
)


def test_detect_all_four_build_systems(tmp_path: Path) -> None:
    cmake_dir = tmp_path / "cmake_proj"
    cmake_dir.mkdir()
    (cmake_dir / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.16)\n")
    assert detect_build_system(cmake_dir).system == "cmake"

    meson_dir = tmp_path / "meson_proj"
    meson_dir.mkdir()
    (meson_dir / "meson.build").write_text("project('demo', 'c')\n")
    assert detect_build_system(meson_dir).system == "meson"

    auto_dir = tmp_path / "auto_proj"
    auto_dir.mkdir()
    (auto_dir / "configure.ac").write_text("AC_INIT([demo],[1.0])\n")
    assert detect_build_system(auto_dir).system == "autotools"

    make_dir = tmp_path / "make_proj"
    make_dir.mkdir()
    (make_dir / "Makefile").write_text("all:\n\techo ok\n")
    assert detect_build_system(make_dir).system == "make"


def test_detect_missing_build_system_raises(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(BuildSystemError):
        detect_build_system(empty)


def test_missing_sdp_raises_friendly_error(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "CMakeLists.txt").write_text("project(demo C)\n")

    with pytest.raises(SdpNotFoundError) as exc_info:
        discover_sdp(sdp_root=tmp_path / "nonexistent", env={})
    assert "qnxsdp-env.sh" in str(exc_info.value)

    with pytest.raises(SdpNotFoundError):
        run_build(proj, tmp_path / "build", arch="x86_64", sdp_root=tmp_path / "nonexistent", env={})


def test_cmake_commands_use_qnx_toolchain_files(tmp_path: Path) -> None:
    for arch in ("x86_64", "aarch64le"):
        tc = toolchain_file_for_arch(arch)
        assert tc.is_file()
        text = tc.read_text(encoding="utf-8")
        assert "CMAKE_SYSTEM_NAME QNX" in text
        cmds = build_commands(tmp_path, tmp_path / "bld", "cmake", arch)
        assert any("-DCMAKE_SYSTEM_NAME=QNX" in arg for arg in cmds[0])
        assert any(f"qnx-{arch}.cmake" in arg for arg in cmds[0])


def test_cpptrace_port_yaml_loads() -> None:
    manifest = load_port_manifest(repo_root() / "targets" / "ports" / "cpptrace" / "port.yaml")
    assert manifest["name"] == "cpptrace"
    assert manifest["upstream"]["repo"] == "https://github.com/jeremy-rifkin/cpptrace"
    assert manifest["upstream"]["issue"] == "https://github.com/jeremy-rifkin/cpptrace/issues/235"
