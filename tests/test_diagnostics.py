"""Tests for compiler, linker, CMake, Meson, and Make diagnostics parsing."""

from __future__ import annotations

from portwright.diagnostics import (
    archive_missing_context,
    missing_objects_in_text,
    object_source_name,
    parse_diagnostics,
)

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


def test_parse_cmake_notfound_preserves_variable_and_target() -> None:
    log = """
-- Configuring incomplete? No, checking libs:
CMake Error: The following variables are used in this project, but they are set to NOTFOUND.
Please set them or make sure they are set and tested correctly in the CMake files:
EXECINFO_LIBRARY (ADVANCED)
    linked by target "demolog" in directory /home/runner/work/demo-llm-auto

-- Configuring incomplete, errors occurred!
ninja: error: loading 'build.ninja': No such file or directory
"""
    diags = parse_diagnostics(log)
    cmake_diags = [d for d in diags if d.tool == "cmake"]
    assert len(cmake_diags) == 1
    assert "NOTFOUND" in cmake_diags[0].message
    assert "EXECINFO_LIBRARY" in cmake_diags[0].message
    assert "demolog" in cmake_diags[0].message
    assert any(d.tool == "ninja" and "build.ninja" in d.message for d in diags)


def test_parse_ninja_failed_without_gcc_error_is_not_zero() -> None:
    log = """
[82/96] Linking CXX static library src/core/libcore.a
FAILED: [code=1] src/core/libcore.a
: && /opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ar qc src/core/libcore.a foo.o && :
cc: warning: ignoring '-pthread' as it is unnecessary for qnx
[83/96] Building CXX object src/tool/CMakeFiles/tool_gen.dir/tool_gen.cc.o
ninja: build stopped: cannot make progress due to previous errors.
"""
    diags = parse_diagnostics(log)
    errors = [d for d in diags if d.severity in ("error", "fatal")]
    assert len(errors) == 1
    assert errors[0].tool == "ninja"
    assert "src/core/libcore.a" in errors[0].message


def test_parse_ninja_failed_with_gcc_error_does_not_duplicate() -> None:
    log = """
[10/20] Building C object lib/CMakeFiles/compat.dir/timer_settime.c.o
FAILED: [code=1] lib/CMakeFiles/compat.dir/timer_settime.c.o
/opt/qnx800/qcc -c lib/timer_settime.c
/work/lib/libcompat.h:253:8: error: redefinition of 'struct itimerspec'
ninja: build stopped: cannot make progress due to previous errors.
"""
    diags = parse_diagnostics(log)
    errors = [d for d in diags if d.severity in ("error", "fatal")]
    assert len(errors) == 1
    assert errors[0].tool == "compiler"
    assert "struct itimerspec" in errors[0].message


def test_parse_ninja_failed_preserves_unparsed_body_in_raw() -> None:
    log = """
[40/96] Building CXX object src/core/CMakeFiles/core.dir/async-io-unix.c++.o
FAILED: [code=1] src/core/CMakeFiles/core.dir/async-io-unix.c++.o
: && /opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ar qc src/core/libcore.a
cc: warning - lang-c++ is deprecated
custom-frontend: fatal: cannot open source file "sys/eventfd.h"
line A of unparsed output
line B of unparsed output
line C of unparsed output
ninja: build stopped: cannot make progress due to previous errors.
"""
    diags = parse_diagnostics(log)
    errors = [d for d in diags if d.severity in ("error", "fatal")]
    assert len(errors) == 1
    assert errors[0].tool == "ninja"
    assert "custom-frontend: fatal:" in errors[0].raw
    assert "line C of unparsed output" in errors[0].raw


def test_parse_ninja_failed_attaches_block_context_to_compiler_error_raw() -> None:
    log = """
[10/20] Building C object lib/CMakeFiles/compat.dir/timer_settime.c.o
FAILED: [code=1] lib/CMakeFiles/compat.dir/timer_settime.c.o
: && /opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ar qc lib/libcompat.a
/work/lib/libcompat.h:253:8: error: redefinition of 'struct itimerspec'
ninja: build stopped: cannot make progress due to previous errors.
"""
    diags = parse_diagnostics(log)
    errors = [d for d in diags if d.severity in ("error", "fatal")]
    assert len(errors) == 1
    assert errors[0].tool == "compiler"
    assert "FAILED: [code=1] lib/CMakeFiles/compat.dir/timer_settime.c.o" in errors[0].raw
    assert "ntox86_64-ar qc" in errors[0].raw


def test_parse_ninja_failed_raw_capped_at_60_lines() -> None:
    body_lines = [f"unparsed output line {i}" for i in range(1, 71)]
    log = "FAILED: [code=1] target.o\n" + "\n".join(body_lines)
    diags = parse_diagnostics(log)
    errors = [d for d in diags if d.severity in ("error", "fatal")]
    assert len(errors) == 1
    assert errors[0].tool == "ninja"
    assert len(errors[0].raw.splitlines()) == 60
    assert "unparsed output line 70" not in errors[0].raw


def test_parse_cmake_call_stack_and_libwebsockets_errors() -> None:
    log = """
CMake Error at cmake/Findasio.cmake:9 (message):
  Could not find asio headers

Call Stack (most recent call first):
  CMakeLists.txt:45 (find_package)

/work/lib/plat/unix/./private-lib-plat-unix.h:149:24: error: 'TCPCTL_KEEPCNT' undeclared (first use in this function)
/work/include/libwebsockets.h:60:28: error: 'ETHER_ADDR_LEN' undeclared (first use in this function)
"""
    diags = parse_diagnostics(log)
    assert len(diags) == 3
    assert diags[0].tool == "cmake"
    assert diags[0].file == "cmake/Findasio.cmake"
    assert diags[0].line == 9
    assert "CMakeLists.txt:45" in diags[0].message
    assert "TCPCTL_KEEPCNT" in diags[1].message
    assert "ETHER_ADDR_LEN" in diags[2].message


ARCHIVE_MISSING_LOG = """
[ 54/96] Building CXX object src/core/CMakeFiles/core.dir/exception.cc.o
/src/core/array.cc:41:10: fatal error: sys/epoll.h: No such file or directory
   41 | #include <sys/epoll.h>
compilation terminated.
FAILED: [code=1] src/core/libcore.a 
cc: warning: ignoring '-pthread' as it is unnecessary for qnx
ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory
ninja: build stopped: cannot make progress due to previous errors.
"""


def test_archive_missing_context_preserves_earlier_compiler_errors() -> None:
    ctx = archive_missing_context(ARCHIVE_MISSING_LOG)
    assert ctx is not None
    assert ctx.target == "src/core/libcore.a"
    assert ctx.missing_objects == ("src/core/CMakeFiles/core.dir/array.cc.o",)
    assert ctx.object_sources == ("array.cc",)
    assert ctx.failed_block_line == 6
    assert ctx.compiler_errors == (
        (3, "/src/core/array.cc:41:10: fatal error: sys/epoll.h: No such file or directory"),
    )
    assert ctx.has_compiler_error


def test_archive_missing_context_without_compiler_errors_reports_missing_objects() -> None:
    # Ninja archived before the object existed and the log holds no compiler
    # diagnostics at all: the context must still name the missing objects.
    log = (
        "[ 55/96] Building CXX object src/tool/CMakeFiles/tool_bin.dir/main.cc.o\n"
        "FAILED: [code=1] src/core/libcore.a \n"
        "ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory\n"
        "ninja: build stopped: cannot make progress due to previous errors.\n"
    )
    ctx = archive_missing_context(log)
    assert ctx is not None
    assert ctx.missing_objects == ("src/core/CMakeFiles/core.dir/array.cc.o",)
    assert ctx.compiler_errors == ()
    assert not ctx.has_compiler_error


def test_archive_missing_context_negative_controls() -> None:
    # Plain compiler failure: no archive step, nothing to preserve.
    compile_only = "/src/net.cpp:14:10: fatal error: sys/epoll.h: No such file or directory\n"
    assert archive_missing_context(compile_only) is None
    # Failed link step without missing objects: not an archive-missing case.
    link_fail = (
        "FAILED: [code=1] app\n"
        "/opt/qnx800/host/linux/x86_64/usr/bin/ntox86_64-ld: cannot find -lnotalib\n"
        "ninja: build stopped: subcommand failed.\n"
    )
    assert archive_missing_context(link_fail) is None
    # Archive failure after the compiler error line is not attributed backwards.
    log_after = (
        "FAILED: [code=1] libdemo.a \n"
        "ar: CMakeFiles/demo.dir/late.c.o: No such file or directory\n"
        "/src/late.c:3:1: error: expected ';' before '}' token\n"
    )
    ctx = archive_missing_context(log_after)
    assert ctx is not None
    assert ctx.compiler_errors == ()


def test_object_source_name_cmake_variants() -> None:
    assert object_source_name("src/core/CMakeFiles/core.dir/array.cc.o") == "array.cc"
    assert object_source_name("CMakeFiles/demo.dir/src/net.cpp.o") == "src/net.cpp"
    assert object_source_name("build/foo.o") == "foo"
    assert object_source_name("notanobject.txt") is None


def test_missing_objects_in_text_deduplicates() -> None:
    text = (
        "ar: a.o: No such file or directory\n"
        "ar: a.o: No such file or directory\n"
        "ar: b.o: No such file or directory\n"
    )
    assert missing_objects_in_text(text) == ("a.o", "b.o")
