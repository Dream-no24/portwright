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
        "    linked by target \"g3log\"\n",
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


def test_autoport_collect_diagnostics_merges_configure_log_and_never_zero_on_fail(tmp_path: Path) -> None:
    (tmp_path / "build-configure.log").write_text(
        "CMake Error: The following variables are used in this project, but they are set to NOTFOUND.\n"
        "Please set them:\n"
        "EXECINFO_LIBRARY (ADVANCED)\n"
        "    linked by target \"g3log\"\n",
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
