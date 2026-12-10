"""Tests for the generic QNX libc-builtin linker-flag conditioning (qnx-dl-pthread-in-libc)."""

from __future__ import annotations

from pathlib import Path

from portwright.autoport import Patcher
from portwright.diagnostics import Diagnostic, parse_diagnostics
from portwright.rules import RuleKnowledgeBase


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_dl_pthread_conditions_whole_tree_including_test_dirs(tmp_path: Path) -> None:
    _write(
        tmp_path / "CMakeLists.txt",
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n"
        "link_libraries(dl)\n"
        "add_subdirectory(tests)\n",
    )
    _write(
        tmp_path / "tests" / "CMakeLists.txt",
        "target_link_libraries(run_tests PRIVATE -lpthread)\n"
        "target_link_libraries(run_tests PUBLIC -ldl -lrt m)\n"
        "target_compile_options(run_tests PRIVATE -Wall -lpthread)\n"
        "set(CMAKE_EXE_LINKER_FLAGS \"-lpthread -Wl,--as-needed\")\n",
    )
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is True

    top = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    tests = (tmp_path / "tests" / "CMakeLists.txt").read_text(encoding="utf-8")
    # Top level: the only item is built into libc, so the call is skipped on QNX
    # entirely instead of emitting an empty link_libraries().
    assert 'if(NOT CMAKE_SYSTEM_NAME STREQUAL "QNX")' in top
    assert "link_libraries()" not in top
    assert "portwright: qnx-dl-pthread-in-libc" in top
    assert 'if(CMAKE_SYSTEM_NAME STREQUAL "QNX")' in tests
    assert "portwright: qnx-dl-pthread-in-libc" in tests
    assert "else()" in tests and "endif()" in tests
    # Linux behaviour is preserved in the else() branch.
    assert "link_libraries(dl)" in top
    assert "target_link_libraries(run_tests PRIVATE -lpthread)" in tests
    assert "target_link_libraries(run_tests PUBLIC -ldl -lrt m)" in tests
    # The QNX branch drops the built-in flags but keeps the rest (m, -Wall, -Wl,--as-needed).
    assert "target_compile_options(run_tests PRIVATE -Wall)" in tests
    assert 'set(CMAKE_EXE_LINKER_FLAGS "-Wl,--as-needed")' in tests
    assert "-lpthread" in tests  # only inside the Linux else() branch


def test_dl_pthread_negative_control_untouched_files(tmp_path: Path) -> None:
    _write(
        tmp_path / "CMakeLists.txt",
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n"
        "target_link_libraries(app PRIVATE m socket)\n",
    )
    _write(
        tmp_path / "cmake" / "Helpers.cmake",
        "function(helper)\n  target_link_libraries(${ARGV0} PRIVATE m)\nendfunction()\n",
    )
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is False
    assert "portwright: qnx-dl-pthread-in-libc" not in (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert 'if(CMAKE_SYSTEM_NAME STREQUAL "QNX")' not in (tmp_path / "cmake" / "Helpers.cmake").read_text(encoding="utf-8")


def test_dl_pthread_idempotent_second_run(tmp_path: Path) -> None:
    _write(tmp_path / "CMakeLists.txt", "target_link_libraries(app pthread)\n")
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is True
    once = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert pt.dl_pthread_in_libc() is False
    assert (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8") == once


def test_rule_matches_lrt_and_test_build_linker_failures() -> None:
    kb = RuleKnowledgeBase.from_yaml()
    rule = kb.get("qnx-dl-pthread-in-libc")
    assert rule is not None
    for sample in ("ld: cannot find -ldl", "cannot find -lpthread", "cannot find -lrt"):
        diags = parse_diagnostics(sample)
        assert any(rule.matches(d) for d in diags), sample


def test_libc_builtin_linker_failure_is_code_port_not_blocked(tmp_path: Path) -> None:
    from portwright.envcheck import CATEGORY_CODE_PORT, classify_failure

    diags = [
        Diagnostic(
            severity="error",
            message="cannot find -lpthread",
            tool="linker",
            symbol="-lpthread",
            raw="/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: cannot find -lpthread",
        ),
    ]
    v = classify_failure(diags, tmp_path)
    assert v.category == CATEGORY_CODE_PORT
    assert v.blocked is False
    assert any("lpthread" in n for n in v.notes)


def test_dl_pthread_hyphenated_flags_not_corrupted(tmp_path: Path) -> None:
    """Negative control: -pthread / -dl style flags must not be mangled by the bare-name strip."""
    original = (
        "cmake_minimum_required(VERSION 3.16)\nproject(demo CXX)\n"
        "add_compile_options(-pthread -Wall)\n"
        'set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -pthread")\n'
        "target_link_libraries(app PRIVATE -pthread)\n"
    )
    _write(tmp_path / "CMakeLists.txt", original)
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is False
    assert (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8") == original


def test_dl_pthread_bare_name_next_to_hyphen_flag(tmp_path: Path) -> None:
    _write(tmp_path / "CMakeLists.txt", "target_link_libraries(app PRIVATE -pthread pthread dl m)\n")
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "  target_link_libraries(app PRIVATE -pthread m)\n" in text
    assert "--" not in text.replace("-->", "")


def test_dl_pthread_path_components_not_stripped(tmp_path: Path) -> None:
    """Negative control: pthread/dl as a path component must never be removed."""
    _write(
        tmp_path / "CMakeLists.txt",
        'set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -I/opt/pthread/include -lpthread")\n'
        "target_link_libraries(x /opt/dl pthread)\n",
    )
    pt = Patcher(tmp_path)
    assert pt.dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert '  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -I/opt/pthread/include")\n' in text
    assert "  target_link_libraries(x /opt/dl)\n" in text
    assert "/opt//" not in text and "/opt/)" not in text


def test_dl_pthread_bare_names_only_stripped_in_link_calls(tmp_path: Path) -> None:
    """Negative control: a bare word in a flags string is not a library item."""
    original = 'set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -DUSE pthread")\n'
    _write(tmp_path / "CMakeLists.txt", original)
    assert Patcher(tmp_path).dl_pthread_in_libc() is False
    assert (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8") == original


def test_dl_pthread_emptied_link_call_skipped_on_qnx(tmp_path: Path) -> None:
    _write(
        tmp_path / "CMakeLists.txt",
        "link_libraries(-lrt)\ntarget_link_libraries(t PRIVATE pthread dl)\n",
    )
    assert Patcher(tmp_path).dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "link_libraries()" not in text
    assert "target_link_libraries(t PRIVATE)" not in text
    assert text.count('if(NOT CMAKE_SYSTEM_NAME STREQUAL "QNX")') == 2
    assert "  link_libraries(-lrt)\n" in text
    assert "  target_link_libraries(t PRIVATE pthread dl)\n" in text


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _copy_fixture(name: str, dest: Path) -> Path:
    import shutil

    shutil.copytree(FIXTURES / name, dest)
    return dest


def test_dl_pthread_empty_option_calls_skipped_on_qnx(tmp_path: Path) -> None:
    _write(
        tmp_path / "CMakeLists.txt",
        "add_link_options(-lpthread)\n"
        "target_link_options(t PRIVATE -ldl)\n"
        'add_compile_options("-lrt")\n',
    )
    assert Patcher(tmp_path).dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert text.count('if(NOT CMAKE_SYSTEM_NAME STREQUAL "QNX")') == 3
    assert 'else()' not in text
    assert "  add_link_options(-lpthread)\n" in text
    assert "  target_link_options(t PRIVATE -ldl)\n" in text
    for empty in ("add_link_options()", "target_link_options(t PRIVATE)", "add_compile_options()", 'add_compile_options("")'):
        assert empty not in text


def test_dl_pthread_dangling_scope_keyword_removed(tmp_path: Path) -> None:
    _write(
        tmp_path / "CMakeLists.txt",
        "target_link_libraries(app PUBLIC m PRIVATE pthread)\n"
        "target_link_options(app PUBLIC -lpthread PRIVATE -ldl)\n"
        "target_link_options(app PUBLIC -Wl,-z,now PRIVATE -ldl)\n",
    )
    assert Patcher(tmp_path).dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "  target_link_libraries(app PUBLIC m)\n" in text
    assert '  target_link_options(app PUBLIC -Wl,-z,now)\n' in text
    # both-emptied call: skipped on QNX, original kept in the NOT QNX branch
    assert text.count('if(NOT CMAKE_SYSTEM_NAME STREQUAL "QNX")') == 1
    assert "target_link_options(app PUBLIC PRIVATE)" not in text
    assert "PRIVATE)\n" not in text.replace("PRIVATE -ldl)", "").replace("PRIVATE pthread)", "")


def test_dl_pthread_empty_flags_variable_skipped_on_qnx(tmp_path: Path) -> None:
    _write(tmp_path / "CMakeLists.txt", 'set(CMAKE_EXE_LINKER_FLAGS "-lpthread")\n')
    assert Patcher(tmp_path).dl_pthread_in_libc() is True
    text = (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8")
    assert 'if(NOT CMAKE_SYSTEM_NAME STREQUAL "QNX")' in text
    assert 'set(CMAKE_EXE_LINKER_FLAGS "")' not in text


def test_dl_pthread_nonempty_option_calls_negative_control(tmp_path: Path) -> None:
    original = "add_compile_options(-Wall)\ntarget_link_options(app PRIVATE -Wl,--as-needed)\n"
    _write(tmp_path / "CMakeLists.txt", original)
    assert Patcher(tmp_path).dl_pthread_in_libc() is False
    assert (tmp_path / "CMakeLists.txt").read_text(encoding="utf-8") == original


def test_dl_pthread_fixture_in_repo_patched(tmp_path: Path) -> None:
    root = _copy_fixture("empty_link_calls", tmp_path / "proj")
    assert Patcher(root).dl_pthread_in_libc() is True
    text = (root / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "target_link_libraries(app PUBLIC m)\n" in text
    assert "target_link_libraries(core PUBLIC m)\n" in text
    for bad in ("add_link_options()", "target_link_options(app PRIVATE)", "PRIVATE)\n", "INTERFACE)\n"):
        assert bad not in text.replace("PRIVATE -ldl)", "").replace("PRIVATE pthread)", ""), bad
    assert "add_compile_options(-Wall)\ntarget_link_libraries(app PRIVATE m)\n" in text
