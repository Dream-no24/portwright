"""Tests for compiler, linker, CMake, Meson, and Make diagnostics parsing."""

from __future__ import annotations

from portwright.diagnostics import parse_diagnostics

SAMPLE_QCC_LOG = """
[ 12%] Building CXX object CMakeFiles/demo.dir/src/net.cpp.o
/workspace/src/net.cpp:14:10: fatal error: sys/epoll.h: No such file or directory
   14 | #include <sys/epoll.h>
      |          ^~~~~~~~~~~~~
compilation terminated.
/workspace/src/proc.c:42:18: error: 'MAP_ANONYMOUS' undeclared (first use in this function) [-Werror=undeclared-identifier]
   42 |     void *p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
      |                                                                      ^~~~~~~~~~~~~
/workspace/src/proc.c:42:18: note: each undeclared identifier is reported only once for each function it appears in
/workspace/src/thread.cpp:88:5: warning: unused variable 'rc' [-Wunused-variable]
"""

SAMPLE_LINKER_LOG = """
/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: CMakeFiles/app.dir/main.cpp.o: in function `connect_peer':
main.cpp:(.text+0x4a): undefined reference to `socket'
/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: main.cpp:(.text+0x5c): undefined reference to `getaddrinfo'
/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: /workspace/libfoo.a(foo.cpp.o): undefined reference to `std::__2::basic_string<char, std::__2::char_traits<char>, std::__2::allocator<char> >::~basic_string()'
/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: cannot find -ldl
qcc: error: 12
"""

SAMPLE_CMAKE_MESON_LOG = """
CMake Error at CMakeLists.txt:27 (find_package):
  Could not find a package configuration file provided by "libunwind"
  with any of the following names:
    libunwindConfig.cmake

meson.build:19:4: ERROR: C shared or static library 'dl' not found
make[2]: *** [CMakeFiles/cpptrace.dir/build.make:76: src/stacktrace.cpp.o] Error 1
"""


def test_parse_qcc_compiler_errors_and_warnings() -> None:
    diags = parse_diagnostics(SAMPLE_QCC_LOG)
    assert len(diags) == 3

    epoll = diags[0]
    assert epoll.severity == "error"
    assert epoll.file == "/workspace/src/net.cpp"
    assert epoll.line == 14
    assert epoll.column == 10
    assert epoll.tool == "compiler"
    assert "sys/epoll.h: No such file or directory" in epoll.message

    mmap_err = diags[1]
    assert mmap_err.severity == "error"
    assert mmap_err.file == "/workspace/src/proc.c"
    assert mmap_err.line == 42
    assert mmap_err.code == "-Werror=undeclared-identifier"

    warn = diags[2]
    assert warn.severity == "warning"
    assert warn.code == "-Wunused-variable"


def test_parse_includes_notes_only_when_requested() -> None:
    diags_with_notes = parse_diagnostics(SAMPLE_QCC_LOG, include_notes=True)
    assert any(d.severity == "note" for d in diags_with_notes)
    assert len(diags_with_notes) == 4


def test_parse_linker_undefined_references_and_missing_libs() -> None:
    diags = parse_diagnostics(SAMPLE_LINKER_LOG)
    symbols = [d.symbol for d in diags]
    assert "socket" in symbols
    assert "getaddrinfo" in symbols
    assert any(s and "std::__2::basic_string" in s for s in symbols)
    assert "-ldl" in symbols
    assert all(d.tool == "linker" for d in diags)


def test_parse_cmake_meson_and_make_errors() -> None:
    diags = parse_diagnostics(SAMPLE_CMAKE_MESON_LOG)
    tools = {d.tool for d in diags}
    assert tools == {"cmake", "meson", "make"}

    cmake_diag = next(d for d in diags if d.tool == "cmake")
    assert cmake_diag.file == "CMakeLists.txt"
    assert cmake_diag.line == 27
    assert "libunwind" in cmake_diag.message

    meson_diag = next(d for d in diags if d.tool == "meson")
    assert meson_diag.file == "meson.build"
    assert meson_diag.line == 19
    assert meson_diag.column == 4


def test_parse_diagnostics_deduplicates_repeated_lines() -> None:
    repeated = (
        "src/a.c:10:2: error: 'SO_PEERCRED' undeclared\n"
        "src/a.c:10:2: error: 'SO_PEERCRED' undeclared\n"
    )
    diags = parse_diagnostics(repeated)
    assert len(diags) == 1
