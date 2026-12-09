"""Tests for separating environment/dependency failures from code-port failures."""

from __future__ import annotations

from pathlib import Path

import pytest

from portwright import envcheck
from portwright.diagnostics import Diagnostic


def test_find_module_fatal_error_is_external_dependency(tmp_path: Path) -> None:
    diags = [
        Diagnostic(
            severity="error",
            message="Failed to locate ASIO dependency.",
            file="cmake/Findasio.cmake",
            line=9,
            tool="cmake",
            raw="CMake Error at cmake/Findasio.cmake:9 (message):\n"
            "  Failed to locate ASIO dependency.\n\n"
            "-- Configuring incomplete, errors occurred!",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert "asio" in v.missing
    assert v.blocked is True


def test_platform_refusal_is_platform_support(tmp_path: Path) -> None:
    diags = [
        Diagnostic(
            severity="error",
            message="zenoh-pico is not yet available on QNX platform",
            file="CMakeLists.txt",
            line=198,
            tool="cmake",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_PLATFORM
    assert v.blocked is False


def test_in_tree_compiler_errors_are_code_port(tmp_path: Path) -> None:
    diags = [
        Diagnostic(
            severity="error",
            message="'MAP_ANONYMOUS' undeclared",
            file="src/proc.c",
            line=42,
            tool="compiler",
        ),
        Diagnostic(
            severity="error",
            message="undefined reference to `socket'",
            tool="linker",
            symbol="socket",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_CODE_PORT
    assert v.blocked is False


def test_notfound_variables_are_external_dependency(tmp_path: Path) -> None:
    diags = [
        Diagnostic(
            severity="error",
            message="The following variables are used in this project, but they are set to NOTFOUND.",
            tool="cmake",
            raw="Please set them or make sure they are set and tested correctly in the CMake files:\n"
            "EXECINFO_LIBRARY (ADVANCED)\n"
            '    linked by target "demo"',
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert "EXECINFO_LIBRARY" in v.missing
    assert v.blocked is False  # NOTFOUND variables come from in-tree CMake logic: fixable


def test_notfound_hint_sends_llm_to_included_cmake_logic(tmp_path: Path) -> None:
    diags = [
        Diagnostic(
            severity="error",
            message="The following variables are used in this project, but they are set to NOTFOUND.",
            tool="cmake",
            raw="EXECINFO_LIBRARY (ADVANCED)\n"
            '    linked by target "demo"',
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert v.blocked is False
    assert "EXECINFO_LIBRARY" in v.notfound_vars
    hint = v.hint()
    assert "cmake" in hint.lower()
    assert "not a hard blocker" in hint
    assert "guarded QNX branch" in hint


_THIRD_PARTY_DIRS = ("third_party", "thirdparty", "vendor", "external", "_deps")


@pytest.mark.parametrize("vendored_dir", _THIRD_PARTY_DIRS)
def test_vendored_header_in_standard_third_party_dirs_is_found(tmp_path: Path, vendored_dir: str) -> None:
    # 디렉토리별 개별 검증: 5개 표준 서드파티 디렉토리를 모두 만들되 헤더는
    # 지정 디렉토리 하나에만 둔다. 탐색기가 그 디렉토리를 건너뛰면 vendored
    # 발견이 0건이 되어 blocked=True로 기울어 이 테스트가 실패한다.
    for d in _THIRD_PARTY_DIRS:
        (tmp_path / d / "asio").mkdir(parents=True, exist_ok=True)
    dep = tmp_path / vendored_dir / "asio" / "include"
    dep.mkdir(parents=True, exist_ok=True)
    (dep / "asio.hpp").write_text("// header-only asio\n", encoding="utf-8")
    diags = [
        Diagnostic(
            severity="error",
            message="Failed to locate ASIO dependency.",
            file="cmake/Findasio.cmake",
            line=9,
            tool="cmake",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert v.blocked is False
    assert "asio" not in v.missing
    vendored_notes = [n for n in v.notes if "vendored" in n and "asio" in n]
    assert len(vendored_notes) == 1  # 지정 디렉토리의 헤더 정확히 1건만 발견
    assert envcheck._find_header_in_tree(tmp_path, "asio") is True


def test_each_third_party_dir_is_searched_for_its_own_dependency(tmp_path: Path) -> None:
    # 5개 디렉토리마다 서로 다른 의존성 헤더를 두고 5개 진단을 한 번에 분류한다:
    # 어느 한 디렉토리라도 탐색에서 빠지면 그 의존성이 missing에 남는다.
    deps = [
        ("asio", "third_party"),
        ("zlib", "thirdparty"),
        ("uv", "vendor"),
        ("curl", "external"),
        ("ssl", "_deps"),
    ]
    for name, d in deps:
        inc = tmp_path / d / name / "include"
        inc.mkdir(parents=True)
        (inc / f"{name}.h").write_text(f"// {name}\n", encoding="utf-8")
    diags = [
        Diagnostic(
            severity="error",
            message=f"Failed to locate {name} dependency.",
            file=f"cmake/Find{name}.cmake",
            line=9,
            tool="cmake",
        )
        for name, _ in deps
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert v.blocked is False
    for name, d in deps:
        assert name not in v.missing, f"header in {d}/ was not found for '{name}'"
    vendored_notes = [n for n in v.notes if "vendored" in n]
    assert len(vendored_notes) == 5


def test_third_party_dirs_without_headers_stay_blocked(tmp_path: Path) -> None:
    # 음성 대조: 같은 5개 디렉토리가 모두 비어 있으면 vendored로 오판하지 않는다.
    for d in _THIRD_PARTY_DIRS:
        (tmp_path / d / "asio").mkdir(parents=True)
    diags = [
        Diagnostic(
            severity="error",
            message="Failed to locate ASIO dependency.",
            file="cmake/Findasio.cmake",
            line=9,
            tool="cmake",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert v.blocked is True
    assert "asio" in v.missing
    assert not [n for n in v.notes if "vendored" in n]


def test_linker_cannot_find_library_is_external_signal(tmp_path: Path) -> None:
    diags = [
        Diagnostic(severity="error", message="cannot find -lfoo", tool="linker", symbol="-lfoo"),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert "foo" in v.missing


def test_vendored_dependency_is_not_blocked(tmp_path: Path) -> None:
    dep = tmp_path / "dependency" / "asio" / "asio" / "include"
    dep.mkdir(parents=True)
    (dep / "asio.hpp").write_text("// header-only asio\n", encoding="utf-8")
    diags = [
        Diagnostic(
            severity="error",
            message="Failed to locate ASIO dependency.",
            file="cmake/Findasio.cmake",
            line=9,
            tool="cmake",
        ),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_EXTERNAL
    assert v.blocked is False
    assert "asio" not in v.missing


def test_qnx_libc_builtins_pthread_dl_are_not_blocked(tmp_path: Path) -> None:
    diags = [
        Diagnostic(severity="error", message="cannot find -lpthread", tool="linker", symbol="-lpthread"),
        Diagnostic(severity="error", message="cannot find -ldl", tool="linker", symbol="-ldl"),
    ]
    v = envcheck.classify_failure(diags, tmp_path)
    assert v.category == envcheck.CATEGORY_CODE_PORT
    assert v.blocked is False
    assert not v.missing
