"""Tests for LLM providers (none & mocked gemini), QNX guard checks, and worktree fix loop."""

from __future__ import annotations

import json
import subprocess
from io import BytesIO
from pathlib import Path

import pytest

from portwright.buildsys import BuildResult
from portwright.diagnostics import parse_diagnostics
from portwright.llm import (
    GeminiProvider,
    NoneProvider,
    PatchContext,
    ProviderConfigError,
    create_provider,
)
from portwright.patcher import WorktreeManager, run_fix_loop, validate_qnx_guards
from portwright.rules import RuleKnowledgeBase


def _init_git_repo(repo_dir: Path, files: dict[str, str]) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        target = repo_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo_dir), "init"], check=True, stdout=subprocess.PIPE)
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.email", "test@example.com"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.name", "Test"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo_dir), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(repo_dir), "commit", "-m", "initial"],
        check=True,
        stdout=subprocess.PIPE,
    )


def test_validate_qnx_guards_warns_on_unguarded_cpp_change() -> None:
    unguarded = (
        "--- a/src/foo.cpp\n"
        "+++ b/src/foo.cpp\n"
        "@@ -1,2 +1,2 @@\n"
        "-#include <sys/prctl.h>\n"
        "+#include <pthread.h>\n"
    )
    warnings = validate_qnx_guards(unguarded)
    assert len(warnings) == 1

    guarded = (
        "--- a/src/foo.cpp\n"
        "+++ b/src/foo.cpp\n"
        "@@ -1 +1,3 @@\n"
        "+#ifndef __QNX__\n"
        " #include <sys/prctl.h>\n"
        "+#endif\n"
    )
    assert validate_qnx_guards(guarded) == []


def test_none_provider_and_worktree_fix_loop_without_sdp(tmp_path: Path) -> None:
    repo_dir = tmp_path / "sample-net"
    _init_git_repo(
        repo_dir,
        {
            "CMakeLists.txt": (
                "cmake_minimum_required(VERSION 3.16)\n"
                "project(sample_net CXX)\n"
                "add_executable(sample_net src/main.cpp)\n"
            ),
            "src/main.cpp": (
                "#include <sys/prctl.h>\n"
                "#include <sys/socket.h>\n"
                "int main() { return 0; }\n"
            ),
        },
    )

    kb = RuleKnowledgeBase.from_yaml()
    provider = create_provider("none")
    assert isinstance(provider, NoneProvider)

    def fake_build(src_dir: Path, bld_dir: Path, arch: str) -> BuildResult:
        src_text = (src_dir / "src" / "main.cpp").read_text(encoding="utf-8")
        cmake_text = (src_dir / "CMakeLists.txt").read_text(encoding="utf-8")
        if "#ifndef __QNX__" not in src_text:
            return BuildResult(
                success=False,
                returncode=1,
                build_system="cmake",
                arch=arch,
                build_dir=bld_dir,
                log="src/main.cpp:1:10: fatal error: sys/prctl.h: No such file or directory\n",
            )
        if "socket" not in cmake_text:
            return BuildResult(
                success=False,
                returncode=1,
                build_system="cmake",
                arch=arch,
                build_dir=bld_dir,
                log="main.cpp:(.text+0x10): undefined reference to `socket'\n",
            )
        return BuildResult(
            success=True,
            returncode=0,
            build_system="cmake",
            arch=arch,
            build_dir=bld_dir,
            log="[100%] Built target sample_net\n",
        )

    result = run_fix_loop(
        project_dir=repo_dir,
        arch="x86_64",
        provider=provider,
        kb=kb,
        max_iterations=4,
        strict_qnx_guard=True,
        build_fn=fake_build,
    )

    assert result.success is True
    assert len(result.patches) == 2
    assert result.patches[0].rule_ids == ("qnx-no-sys-prctl",)
    assert result.patches[1].rule_ids == ("qnx-missing-lsocket",)
    assert "if(QNX)" in (result.worktree_dir / "CMakeLists.txt").read_text(encoding="utf-8")
    # Original repo working tree remains clean and untouched
    assert "#ifndef __QNX__" not in (repo_dir / "src" / "main.cpp").read_text(encoding="utf-8")


def test_gemini_provider_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ProviderConfigError):
        create_provider("gemini")


def test_gemini_provider_mocked_response(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    "rationale": "Guard sys/epoll.h under __QNX__.",
                                    "unified_diff": "--- a/a.c\n+++ b/a.c\n@@ -1 +1,3 @@\n+#ifndef __QNX__\n #include <sys/epoll.h>\n+#endif\n",
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    class _FakeResp(BytesIO):
        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def _fake_urlopen(req: object, timeout: int = 60) -> _FakeResp:
        return _FakeResp(json.dumps(fake_payload).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen)

    kb = RuleKnowledgeBase.from_yaml()
    report = kb.classify(parse_diagnostics("a.c:1:10: fatal error: sys/epoll.h: No such file or directory\n"))
    provider = GeminiProvider(api_key="test-key")
    proposal = provider.propose_patch(
        PatchContext(
            project_dir=tmp_path,
            build_system="cmake",
            arch="x86_64",
            report=report,
            file_snippets={"a.c": "1: #include <sys/epoll.h>"},
        )
    )
    assert proposal.provider == "gemini"
    assert "#ifndef __QNX__" in proposal.unified_diff
    assert "qnx-no-epoll" in proposal.rule_ids


def test_worktree_safety_never_push() -> None:
    with pytest.raises(Exception, match="forbids automatic `git push`"):
        WorktreeManager.assert_never_push(["git", "push", "origin", "main"])
