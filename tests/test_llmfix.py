"""Tests for multi-provider free LLM fallback chain, context enrichment, and autoport diagnostics."""

from __future__ import annotations

import json
import urllib.error
from io import BytesIO
from pathlib import Path

import pytest

from portwright import autoport, llmfix
from portwright.diagnostics import Diagnostic


class _FakeResponse(BytesIO):
    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _chat_response(payload_obj: dict) -> _FakeResponse:
    body = {"choices": [{"message": {"content": json.dumps(payload_obj)}}]}
    return _FakeResponse(json.dumps(body).encode("utf-8"))


def test_presets_and_default_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "openrouter" in llmfix.PRESETS
    assert llmfix.PRESETS["openrouter"] == (
        "https://openrouter.ai/api/v1",
        "OPENROUTER_API_KEY",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
    )
    assert "cloudflare" in llmfix.PRESETS
    assert llmfix.PRESETS["cloudflare"][1] == "CLOUDFLARE_API_TOKEN"

    monkeypatch.delenv("PORTWRIGHT_LLM", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    assert llmfix._build_chain() == [
        "nvidia",
        "openrouter",
        "gemini",
        "groq",
        "kilo",
        "gemini-lite",
    ]


def test_fallback_chain_429_402_5xx_timeout_and_model_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    src_file = tmp_path / "src" / "main.c"
    src_file.parent.mkdir(parents=True)
    src_file.write_text("#include <foo.h>\nint main(void) { return 0; }\n", encoding="utf-8")

    monkeypatch.delenv("PORTWRIGHT_LLM", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)  # missing key -> skip immediately
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-dummy")
    monkeypatch.setenv("GROQ_API_KEY", "groq-dummy")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    calls: list[tuple[str, str]] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        url = req.full_url
        req_body = json.loads(req.data.decode("utf-8"))
        model = req_body["model"]
        calls.append((url, model))

        if "openrouter.ai" in url:
            if model == "nvidia/nemotron-3-ultra-550b-a55b:free":
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
            if model == "nvidia/nemotron-3.5-super-vl:free":
                raise urllib.error.HTTPError(url, 402, "Payment Required", {}, None)
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)

        if "generativelanguage.googleapis.com" in url:
            raise TimeoutError("timed out")

        if "api.groq.com" in url:
            if model == "openai/gpt-oss-120b":
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
            if model == "llama-3.3-70b-versatile":
                return _chat_response(
                    {
                        "diagnosis": "Guard Linux-only <foo.h> under QNX.",
                        "edits": [
                            {
                                "file": "src/main.c",
                                "find": "#include <foo.h>",
                                "replace": "#ifndef __QNX__\n#include <foo.h>\n#endif",
                            }
                        ],
                    }
                )
        raise AssertionError(f"Unexpected call: {url} {model}")

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            file="src/main.c",
            line=1,
            message="foo.h: No such file or directory",
            tool="compiler",
        )
    ]
    rec = llmfix.propose_and_apply(tmp_path, diags)
    assert rec is not None
    assert rec["model"] == "groq:llama-3.3-70b-versatile"
    assert len(rec["edits"]) == 1
    assert "#ifndef __QNX__" in src_file.read_text(encoding="utf-8")
    # NVIDIA skipped without HTTP call; OpenRouter/Gemini/Groq errors recorded
    assert not any("integrate.api.nvidia.com" in u for u, _ in calls)
    assert any("NVIDIA_API_KEY not set" in e for e in rec["provider_errors"])
    assert any("openrouter:" in e and "429" in e for e in rec["provider_errors"])
    assert any("gemini:" in e and "timed out" in e for e in rec["provider_errors"])
    assert any("groq:openai/gpt-oss-120b" in e and "429" in e for e in rec["provider_errors"])


def test_cloudflare_preset_formats_account_id_and_parses_think_block(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cmake = tmp_path / "CMakeLists.txt"
    cmake.write_text("cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n", encoding="utf-8")

    monkeypatch.setenv("PORTWRIGHT_LLM", "cloudflare")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct-123")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-dummy")

    seen_urls: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        seen_urls.append(req.full_url)
        content = (
            "<think>checking {braces} inside reasoning</think>\n"
            "```json\n"
            + json.dumps(
                {
                    "diagnosis": "Link libsocket on QNX.",
                    "edits": [
                        {
                            "file": "CMakeLists.txt",
                            "find": "project(demo C)",
                            "replace": "project(demo C)\nif(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n  link_libraries(socket)\nendif()",
                        }
                    ],
                }
            )
            + "\n```"
        )
        return _FakeResponse(json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [Diagnostic(severity="error", message="undefined reference to `socket'", tool="linker", symbol="socket")]
    rec = llmfix.propose_and_apply(tmp_path, diags)
    assert rec is not None
    assert rec["model"] == "cloudflare:@cf/zai-org/glm-5.3"
    assert seen_urls == ["https://api.cloudflare.com/client/v4/accounts/acct-123/ai/v1/chat/completions"]
    assert "link_libraries(socket)" in cmake.read_text(encoding="utf-8")


def test_context_includes_cmake_beyond_80_lines_mentioned_files_and_configure_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Build CMakeLists.txt with >120 lines where the real issue sits at line 125
    cmake_lines = [f"# padding {i}" for i in range(1, 121)]
    cmake_lines += [
        "project(demo C)",
        "add_compile_definitions(_POSIX_C_SOURCE=200809L _XOPEN_SOURCE=500)",
        "find_package(asio REQUIRED)",
    ]
    (tmp_path / "CMakeLists.txt").write_text("\n".join(cmake_lines) + "\n", encoding="utf-8")

    (tmp_path / "cmake").mkdir()
    (tmp_path / "cmake" / "Findasio.cmake").write_text(
        "find_path(ASIO_INCLUDE_DIR asio.hpp)\nif(NOT ASIO_INCLUDE_DIR)\n  message(FATAL_ERROR \"missing asio\")\nendif()\n",
        encoding="utf-8",
    )
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "libcompat.h").write_text(
        "#ifndef STRUCT_ITIMERSPEC_DEFINITION_MISSING\n#define KEEP_ME 1\n#endif\n",
        encoding="utf-8",
    )
    (tmp_path / "build-configure.log").write_text(
        "CMake Error: The following variables are used in this project, but they are set to NOTFOUND.\n"
        "Please set them:\n"
        "EXECINFO_LIBRARY (ADVANCED)\n"
        "    linked by target \"demolog\"\n",
        encoding="utf-8",
    )

    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "none", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            file="/opt/qnx800/target/qnx/usr/include/sys/platform.h",
            line=161,
            message="#error This POSIX_C_SOURCE is unsuported with XOPEN_SOURCE (see libcompat.h)",
            tool="compiler",
            raw="from source/foo.c:1:\nCMake Error at cmake/Findasio.cmake:3 (message): missing",
        ),
        Diagnostic(
            severity="error",
            message="The following variables are used in this project, but they are set to NOTFOUND.",
            tool="cmake",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    prompt = captured_prompts[0]
    assert "_POSIX_C_SOURCE=200809L" in prompt
    assert "libcompat.h" in prompt
    assert "Findasio.cmake" in prompt
    assert "EXECINFO_LIBRARY" in prompt


def test_context_includes_cmake_included_subfiles_without_keyword_match(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.5)\nproject(demo CXX)\n"
        "include(${demo_SOURCE_DIR}/Options.cmake)\n"
        "include(${demo_SOURCE_DIR}/Build.cmake)\n",
        encoding="utf-8",
    )
    (tmp_path / "Options.cmake").write_text(
        "option(USE_DYNAMIC_LOGGING_LEVELS \"dynamic levels\" OFF)\n",
        encoding="utf-8",
    )
    (tmp_path / "Build.cmake").write_text(
        "find_library(EXECINFO_LIBRARY execinfo)\n"
        "if(NOT EXECINFO_LIBRARY)\n  message(FATAL_ERROR \"execinfo missing\")\nendif()\n",
        encoding="utf-8",
    )

    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "none", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            message="The following variables are used in this project, but they are set to NOTFOUND.",
            tool="cmake",
            raw="EXECINFO_LIBRARY (ADVANCED)\n    linked by target \"demo\"",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    prompt = captured_prompts[0]
    assert "Options.cmake" in prompt
    assert "Build.cmake" in prompt
    assert "find_library(EXECINFO_LIBRARY execinfo)" in prompt


def test_cmake_referenced_files_keeps_fourth_include_and_sorts_by_keywords(tmp_path: Path) -> None:
    # 프로젝트 CMakeLists.txt의 include 순서(4개) 재현:
    # 4번째 include(Build.cmake)가 상한 컷으로 누락됐던 회귀를 잡는다.
    (tmp_path / "CMakeLists.txt").write_text(
        "include(${demolog_SOURCE_DIR}/Options.cmake)\n"
        "include(${demolog_SOURCE_DIR}/iOSBuild.cmake)\n"
        "include(${demolog_SOURCE_DIR}/GenerateMacroDefinitionsFile.cmake)\n"
        "include(${demolog_SOURCE_DIR}/Build.cmake)\n",
        encoding="utf-8",
    )
    (tmp_path / "Options.cmake").write_text(
        "option(WITH_TESTS \"unit tests\" ON)\noption(USE_DYNAMIC_LOGGING_LEVELS \"dynamic\" OFF)\n",
        encoding="utf-8",
    )
    (tmp_path / "iOSBuild.cmake").write_text(
        "if(APPLE)\n  set(CMAKE_OSX_ARCHITECTURES arm64)\nendif()\n",
        encoding="utf-8",
    )
    (tmp_path / "GenerateMacroDefinitionsFile.cmake").write_text(
        "set(DEMOLOG_MACROS_FILE macros.h)\n",
        encoding="utf-8",
    )
    (tmp_path / "Build.cmake").write_text(
        "find_library(EXECINFO_LIBRARY execinfo)\n"
        "if(NOT EXECINFO_LIBRARY)\n  message(FATAL_ERROR \"execinfo missing\")\nendif()\n",
        encoding="utf-8",
    )

    start = {tmp_path / "CMakeLists.txt"}
    collected = llmfix._cmake_referenced_files(tmp_path, start)
    names = [p.name for p in collected]
    assert len(collected) >= 4
    assert names == ["Options.cmake", "iOSBuild.cmake", "GenerateMacroDefinitionsFile.cmake", "Build.cmake"]
    assert "Options.cmake" in names
    assert "iOSBuild.cmake" in names
    assert "GenerateMacroDefinitionsFile.cmake" in names
    assert "Build.cmake" in names

    ordered = llmfix._cmake_referenced_files(tmp_path, start, keywords=["EXECINFO_LIBRARY"])
    assert ordered[0].name == "Build.cmake"


def test_prompt_includes_dependency_classification_hint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo CXX)\n", encoding="utf-8"
    )
    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "none", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            message="Failed to locate ASIO dependency.",
            file="cmake/Findasio.cmake",
            line=9,
            tool="cmake",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    prompt = captured_prompts[0]
    assert "Failure classification: external-dependency" in prompt
    assert "suspected missing: asio" in prompt
    assert "blocked" in prompt


def test_autoport_blocks_on_missing_external_dependency_without_llm(tmp_path: Path) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n", encoding="utf-8"
    )
    fail_cmd = (
        "printf 'CMake Error at cmake/Findasio.cmake:9 (message):\\n"
        "  Failed to locate ASIO dependency.\\n"
        "-- Configuring incomplete, errors occurred!\\n'; exit 1"
    )
    result = autoport.autoport(tmp_path, fail_cmd, tmp_path / "out", max_iter=6)
    assert result["final_rc"] != 0
    assert result["blocked_reason"] is not None
    assert "external" in result["blocked_reason"]
    assert len(result["iterations"]) < 6


def test_autoport_lets_llm_edit_included_cmake_on_notfound_variables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.5)\nproject(demo CXX)\n"
        "include(${demo_SOURCE_DIR}/Build.cmake)\n",
        encoding="utf-8",
    )
    (tmp_path / "Build.cmake").write_text(
        "find_library(EXECINFO_LIBRARY execinfo)\n",
        encoding="utf-8",
    )
    fail_cmd = (
        "printf 'CMake Error: The following variables are used in this project, but they are set to NOTFOUND.\\n"
        "Please set them or make sure they are set and tested correctly in the CMake files:\\n"
        "EXECINFO_LIBRARY (ADVANCED)\\n"
        "    linked by target \"demo\"\\n"
        "-- Configuring incomplete, errors occurred!\\n'; exit 1"
    )
    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response(
            {
                "diagnosis": "NOTFOUND variable comes from the in-tree detection logic",
                "edits": [
                    {
                        "file": "Build.cmake",
                        "find": "find_library(EXECINFO_LIBRARY execinfo)",
                        "replace": "if(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")\n  set(EXECINFO_LIBRARY \"\")\nelse()\n  find_library(EXECINFO_LIBRARY execinfo)\nendif()",
                    }
                ],
            }
        )

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    result = autoport.autoport(tmp_path, fail_cmd, tmp_path / "out", max_iter=4)
    assert result["final_rc"] != 0
    assert not (result["blocked_reason"] or "").startswith("blocked: external third-party dependency")
    assert len(result["llm"]) >= 1
    assert any(r.get("edits") for r in result["llm"])
    assert any("Build.cmake" in p and "find_library(EXECINFO_LIBRARY execinfo)" in p for p in captured_prompts)


def test_autoport_stops_after_two_unproductive_llm_attempts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n", encoding="utf-8"
    )
    fail_cmd = (
        "printf '/work/src/net.c:31:5: error: FOO_UNSEEN_CONSTANT undeclared here\\n"
        "ninja: build stopped: cannot make progress due to previous errors.\\n'; exit 1"
    )
    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")

    llm_calls: list[int] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        llm_calls.append(1)
        return _chat_response(
            {
                "diagnosis": "retry the same no-op edit",
                "edits": [
                    {
                        "file": "CMakeLists.txt",
                        "find": "project(demo C)",
                        "replace": "project(demo C)\n# noop",
                    }
                ],
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    result = autoport.autoport(tmp_path, fail_cmd, tmp_path / "out", max_iter=6)
    assert result["final_rc"] != 0
    assert len(result["iterations"]) == 5
    assert len(llm_calls) == 2
    assert len(result["llm"]) == 2
    assert all(r.get("accepted") is False for r in result["llm"])
    assert result["blocked_reason"] is not None
    assert "reverted" in result["blocked_reason"]


def test_autoport_second_llm_retry_receives_history_after_failed_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n", encoding="utf-8"
    )
    fail_cmd = (
        "printf '/work/src/net.c:31:5: error: FOO_UNSEEN_CONSTANT undeclared here\\n"
        "ninja: build stopped: cannot make progress due to previous errors.\\n'; exit 1"
    )
    calls: list[int] = []
    histories: list[list[str]] = []
    original_cmake = "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n"

    def fake_propose(root: Path, diags, history=None):  # noqa: ANN001
        calls.append(1)
        histories.append(list(history or []))
        return {
            "model": "fake:noop",
            "diagnosis": "no-op proposal that never helps",
            "edits": [
                {"file": "CMakeLists.txt", "find": "project(demo C)", "replace": "project(demo C)\n# noop"}
            ],
            "backups": {str(root / "CMakeLists.txt"): original_cmake},
            "provider_errors": [],
        }

    monkeypatch.setattr("portwright.autoport.llm.propose_and_apply", fake_propose)

    result = autoport.autoport(tmp_path, fail_cmd, tmp_path / "out", max_iter=6)
    llm_call_count = len(calls)
    saw_history = any(len(h) >= 1 for h in histories)
    assert llm_call_count >= 2
    assert saw_history is True
    assert not histories[0]
    assert len(histories[1]) >= 1
    assert "fake:noop" in histories[1][0]
    assert result["blocked_reason"] is not None
    assert len(result["llm"]) == 2
    assert all(r.get("accepted") is False for r in result["llm"])


def test_autoport_resets_unproductive_counter_on_accepted_proposal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 실패(1) -> 성공(2, 오류 감소로 수락) -> 실패(3) -> 실패(4) 시나리오:
    # 수락 직후 카운터가 0으로 리셋되지 않으면 3번째 호출 뒤(비연속 실패 2건)에 즉시 중단한다.
    # 리셋이 있으면 4번째 시도까지 진행한 뒤 연속 2회 실패로 중단한다.
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo C)\n", encoding="utf-8"
    )
    fail_cmd = (
        "if grep -q 'PW_ACCEPTED_MARKER' CMakeLists.txt; then "
        "printf '/work/src/net.c:31:5: error: FOO_UNSEEN_CONSTANT undeclared here\\n"
        "ninja: build stopped: cannot make progress due to previous errors.\\n'; "
        "else "
        "printf '/work/src/net.c:31:5: error: FOO_UNSEEN_CONSTANT undeclared here\\n"
        "/work/src/net.c:32:5: error: SECOND_UNSEEN_CONSTANT undeclared here\\n"
        "ninja: build stopped: cannot make progress due to previous errors.\\n'; "
        "fi; exit 1"
    )
    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")

    calls: list[dict] = []

    def fake_propose(root: Path, diags, history=None):  # noqa: ANN001
        call_n = len(calls) + 1
        calls.append({"n": call_n, "history": list(history or [])})
        current = (root / "CMakeLists.txt").read_text(encoding="utf-8")
        if call_n == 2:
            marker = "project(demo C)\n# PW_ACCEPTED_MARKER"
            edits = [{"file": "CMakeLists.txt", "find": "project(demo C)", "replace": marker}]
            model = "fake:accepted"
        else:
            tag = f"noop{call_n}"
            edits = [
                {"file": "CMakeLists.txt", "find": "project(demo C)", "replace": f"project(demo C)\n# {tag}"}
            ]
            model = f"fake:{tag}"
        # 실제 propose_and_apply와 동일하게 편집을 파일에 적용하고 되돌릴 원문을 백업한다
        (root / "CMakeLists.txt").write_text(current.replace(edits[0]["find"], edits[0]["replace"], 1), encoding="utf-8")
        return {
            "model": model,
            "diagnosis": "no-op proposal that never helps" if call_n != 2 else "marker edit that reduces the error count",
            "edits": edits,
            "backups": {str(root / "CMakeLists.txt"): current},
            "provider_errors": [],
        }

    monkeypatch.setattr("portwright.autoport.llm.propose_and_apply", fake_propose)

    result = autoport.autoport(tmp_path, fail_cmd, tmp_path / "out", max_iter=8)
    assert len(calls) == 4  # 리셋이 없으면 3회에서 중단한다
    assert len(result["llm"]) == 4
    assert len(result["iterations"]) == 8
    accepted = [r for r in result["llm"] if r.get("accepted")]
    assert len(accepted) == 1
    assert accepted[0]["model"] == "fake:accepted"
    assert result["blocked_reason"] is not None
    assert "2 consecutive LLM proposals" in result["blocked_reason"]


def test_autoport_collect_diagnostics_merges_configure_log_and_never_zero_on_fail(tmp_path: Path) -> None:
    (tmp_path / "build-configure.log").write_text(
        "CMake Error: The following variables are used in this project, but they are set to NOTFOUND.\n"
        "Please set them:\n"
        "EXECINFO_LIBRARY (ADVANCED)\n"
        "    linked by target \"demolog\"\n",
        encoding="utf-8",
    )
    truncated_stdout = (
        "CMake Error: The following variables are used in this project, but they are set to NOTFOUND.\n"
        "ninja: error: loading 'build.ninja': No such file or directory\n"
    )
    diags = autoport._collect_diagnostics(tmp_path, 1, truncated_stdout)
    assert any("EXECINFO_LIBRARY" in d.message for d in diags)

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    fallback_diags = autoport._collect_diagnostics(empty_dir, 1, "weird custom tool failed silently\n")
    assert len(fallback_diags) == 1
    assert fallback_diags[0].tool == "build"


def test_prompt_forces_call_stack_sub_cmake_files_and_options_for_notfound(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Observed upstream shape: the Backtrace detection lives in Build.cmake,
    # guarded by an option in Options.cmake; the log names Build.cmake:107.
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.5)\nproject(demo CXX)\n"
        "include(${demo_SOURCE_DIR}/Options.cmake)\n"
        "include(${demo_SOURCE_DIR}/Build.cmake)\n",
        encoding="utf-8",
    )
    (tmp_path / "Options.cmake").write_text(
        "option(ENABLE_BACKTRACE \"capture stack traces\" ON)\n"
        "option(USE_DYNAMIC_LOGGING_LEVELS \"dynamic levels\" OFF)\n",
        encoding="utf-8",
    )
    (tmp_path / "Build.cmake").write_text(
        "# build configuration\n"
        "if(ENABLE_BACKTRACE)\n"
        "  find_package(Backtrace)\n"
        "endif()\n"
    )
    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "guard backtrace for QNX", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            message="Could NOT find Backtrace (missing: Backtrace_INCLUDE_DIR)",
            tool="cmake",
            raw="CMake Error at /usr/local/share/cmake-3.31/Modules/FindPackageHandleStandardArgs.cmake:233 (message):\n"
            "  Could NOT find Backtrace (missing: Backtrace_INCLUDE_DIR)\n"
            "Call Stack (most recent call first):\n"
            "  /usr/local/share/cmake-3.31/Modules/FindBacktrace.cmake:101 (find_package_handle_standard_args)\n"
            "  Build.cmake:107 (FIND_PACKAGE)\n"
            "  CMakeLists.txt:131 (include)\n",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    prompt = captured_prompts[0]
    assert "Build.cmake" in prompt
    assert "NOTFOUND detection logic" in prompt
    assert "### ### " not in prompt
    assert "\n### Build.cmake (NOTFOUND detection logic" in prompt
    assert "find_package(Backtrace)" in prompt
    assert "Backtrace_INCLUDE_DIR" in prompt
    assert "Failure classification: external-dependency" in prompt
    assert "guarded QNX branch" in prompt


def test_prompt_negative_control_no_notfound_section_for_code_port_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.5)\nproject(demo CXX)\n", encoding="utf-8"
    )
    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "none", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            message="sys/epoll.h: No such file or directory",
            file="/project/src/net.cpp",
            line=14,
            tool="compiler",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    assert "NOTFOUND detection logic" not in captured_prompts[0]
    assert "never-produced objects" not in captured_prompts[0]


def test_prompt_includes_missing_object_archive_context(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.5)\nproject(demo CXX)\n", encoding="utf-8"
    )
    captured_prompts: list[str] = []

    def fake_urlopen(req, timeout: int = 120):  # noqa: ANN001
        body = json.loads(req.data.decode("utf-8"))
        captured_prompts.append(body["messages"][1]["content"])
        return _chat_response({"diagnosis": "none", "edits": []})

    monkeypatch.setenv("PORTWRIGHT_LLM", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-dummy")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    diags = [
        Diagnostic(
            severity="error",
            message="src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory",
            tool="archiver",
            raw="FAILED: [code=1] src/core/libcore.a \n"
            "ar: src/core/CMakeFiles/core.dir/array.cc.o: No such file or directory\n",
        ),
    ]
    llmfix.propose_and_apply(tmp_path, diags)
    assert captured_prompts
    prompt = captured_prompts[0]
    assert "Archive step failed on never-produced objects" in prompt
    assert "src/core/CMakeFiles/core.dir/array.cc.o" in prompt
    assert "(source: array.cc)" in prompt
    assert "never scheduled for compilation" in prompt
