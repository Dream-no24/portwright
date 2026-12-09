"""Tests for QNX 8.0 YAML rule knowledge base and diagnostic classification."""

from __future__ import annotations

from pathlib import Path

from portwright.diagnostics import Diagnostic, parse_diagnostics
from portwright.rules import RuleKnowledgeBase, default_rules_path


def test_default_rules_file_has_at_least_12_valid_rules() -> None:
    kb = RuleKnowledgeBase.from_yaml(default_rules_path())
    assert kb.version == "8.0"
    assert len(kb.rules) >= 12
    for rule in kb.rules:
        assert rule.id
        assert rule.regex
        assert rule.explanation
        assert rule.fix_recipe
        assert rule.doc_url.startswith("https://")


def test_rules_classify_known_qnx_errors() -> None:
    log = "\n".join(
        [
            "net.cpp:(.text+0x10): undefined reference to `socket'",
            "io.c:5:10: fatal error: sys/epoll.h: No such file or directory",
            "maps.cpp:12:1: error: cannot open \"/proc/self/maps\"",
            "abi.o: undefined reference to `std::__2::cout'",
            "proc.c:3:10: fatal error: sys/prctl.h: No such file or directory",
            "mem.c:9:20: error: 'MAP_ANONYMOUS' undeclared",
            "ipc.c:18:22: error: 'SO_PEERCRED' undeclared",
            "thr.cpp:25:5: error: too few arguments to function 'pthread_setname_np'",
            "bt.cpp:1:10: fatal error: execinfo.h: No such file or directory",
            "ld: cannot find -ldl",
            "ev.c:2:10: fatal error: sys/eventfd.h: No such file or directory",
            "arg.c:11:10: error: 'program_invocation_short_name' undeclared",
            "tid.c:4:10: fatal error: sys/syscall.h: No such file or directory",
        ]
    )
    diags = parse_diagnostics(log)
    # Include synthetic /proc/self/maps diagnostic to verify rule regex directly
    diags.append(
        Diagnostic(
            severity="error",
            file="maps.cpp",
            line=12,
            message='open("/proc/self/maps") failed on target',
            raw='open("/proc/self/maps") failed on target',
        )
    )
    kb = RuleKnowledgeBase.from_yaml()
    report = kb.classify(diags)

    expected_ids = {
        "qnx-missing-lsocket",
        "qnx-no-epoll",
        "qnx-proc-self-maps",
        "qnx-libcxx-abi-namespace",
        "qnx-no-sys-prctl",
        "qnx-map-anonymous",
        "qnx-no-so-peercred",
        "qnx-pthread-setname-np",
        "qnx-backtrace-libbacktrace",
        "qnx-dl-pthread-in-libc",
        "qnx-no-eventfd-timerfd",
        "qnx-progname-gnu-source",
        "qnx-no-sys-syscall",
    }
    assert expected_ids.issubset(set(report.matched_rule_ids))


def test_rules_preserve_unmatched_diagnostics() -> None:
    kb = RuleKnowledgeBase.from_yaml()
    diags = parse_diagnostics("src/app.cpp:7:3: error: expected ';' before '}' token\n")
    report = kb.classify(diags)
    assert len(report.classified) == 0
    assert len(report.unmatched) == 1


def test_eval_round3_unverified_rules_separated_from_qnx_source() -> None:
    kb = RuleKnowledgeBase.from_yaml()
    log = "\n".join(
        [
            "/qnx/sys/platform.h:161:26: error: #error This POSIX_C_SOURCE is unsuported with XOPEN_SOURCE",
            "lib/libcompat.h:253:8: error: redefinition of 'struct itimerspec'",
            "lib/plat/unix/private-lib-plat-unix.h:149:24: error: 'TCPCTL_KEEPCNT' undeclared",
        ]
    )
    report = kb.classify(parse_diagnostics(log))
    matched = set(report.matched_rule_ids)
    assert "qnx-feature-test-macros" not in matched
    assert {"qnx-posix-xopen-conflict", "qnx-posix-timer-redef", "qnx-tcpctl-keepcnt"}.issubset(matched)
    for rid in ("qnx-posix-xopen-conflict", "qnx-posix-timer-redef", "qnx-tcpctl-keepcnt"):
        rule = kb.get(rid)
        assert rule is not None
        assert rule.verified is False
        assert rule.auto_patch is None
