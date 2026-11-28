"""Pluggable LLM provider interface for proposing minimal QNX porting patches."""

from __future__ import annotations

import difflib
import json
import os
import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from portwright.rules import ClassificationReport, Rule


class ProviderConfigError(RuntimeError):
    """Raised when an LLM provider is misconfigured (e.g. missing API key)."""


class ProviderCallError(RuntimeError):
    """Raised when an LLM API call fails or returns an unusable response."""


@dataclass(frozen=True)
class PatchContext:
    """Inputs supplied to a patch provider for a single fix iteration."""

    project_dir: Path
    build_system: str
    arch: str
    report: ClassificationReport
    file_snippets: dict[str, str]
    iteration: int = 1


@dataclass(frozen=True)
class PatchProposal:
    """Proposed minimal patch and its rule/documentation provenance."""

    unified_diff: str
    rationale: str
    rule_ids: tuple[str, ...]
    doc_urls: tuple[str, ...]
    provider: str
    manual_required: bool = False


class LLMProvider(ABC):
    """Abstract base class for patch-proposing providers."""

    name: str

    @abstractmethod
    def propose_patch(self, context: PatchContext) -> PatchProposal:
        """Propose a minimal unified diff guarded by #ifdef __QNX__ (or #ifndef __QNX__)."""


class NoneProvider(LLMProvider):
    """Deterministic rule-recipe provider that never calls an external LLM."""

    name = "none"

    def propose_patch(self, context: PatchContext) -> PatchProposal:
        diffs: list[str] = []
        applied_rules: list[Rule] = []
        rationale_lines: list[str] = []

        seen_rule_ids: set[str] = set()
        for item in context.report.classified:
            for rule in item.matched_rules:
                if rule.id in seen_rule_ids:
                    continue
                seen_rule_ids.add(rule.id)

                diff = self._apply_recipe(context.project_dir, item.diagnostic.file, rule)
                if diff:
                    diffs.append(diff)
                    applied_rules.append(rule)
                    rationale_lines.append(f"- {rule.id}: {rule.fix_recipe}")

        if not diffs:
            rule_refs = [
                rule
                for item in context.report.classified
                for rule in item.matched_rules
            ]
            unique_ids = tuple(dict.fromkeys(r.id for r in rule_refs))
            unique_urls = tuple(dict.fromkeys(r.doc_url for r in rule_refs))
            summary = (
                "No deterministic auto_patch recipe matched the current diagnostics; "
                "manual patching or `--provider gemini` is required."
            )
            return PatchProposal(
                unified_diff="",
                rationale=summary,
                rule_ids=unique_ids,
                doc_urls=unique_urls,
                provider=self.name,
                manual_required=True,
            )

        return PatchProposal(
            unified_diff="\n".join(diffs),
            rationale="\n".join(rationale_lines),
            rule_ids=tuple(r.id for r in applied_rules),
            doc_urls=tuple(dict.fromkeys(r.doc_url for r in applied_rules)),
            provider=self.name,
            manual_required=False,
        )

    def _apply_recipe(
        self,
        project_dir: Path,
        diag_file: str | None,
        rule: Rule,
    ) -> str:
        if not rule.auto_patch:
            return ""
        kind = rule.auto_patch.get("kind")

        if kind == "cmake_link_library":
            return self._patch_cmake_link_library(
                project_dir, str(rule.auto_patch.get("library", ""))
            )
        if kind == "cmake_compile_definition":
            return self._patch_cmake_compile_definition(
                project_dir, str(rule.auto_patch.get("definition", ""))
            )
        if kind == "guard_header" and diag_file:
            return self._patch_guard_header(
                project_dir, diag_file, str(rule.auto_patch.get("header", ""))
            )
        return ""

    @staticmethod
    def _unified_diff(rel_path: str, old_text: str, new_text: str) -> str:
        if old_text == new_text:
            return ""
        lines = list(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
            )
        )
        return "".join(lines)

    def _patch_cmake_link_library(self, project_dir: Path, library: str) -> str:
        cmake_path = project_dir / "CMakeLists.txt"
        if not library or not cmake_path.is_file():
            return ""
        old_text = cmake_path.read_text(encoding="utf-8")
        if f"PRIVATE {library})" in old_text or f" {library})" in old_text:
            return ""

        targets = re.findall(
            r"^\s*add_(?:executable|library)\s*\(\s*([A-Za-z0-9_.-]+)",
            old_text,
            flags=re.MULTILINE,
        )
        if not targets:
            return ""

        snippet_lines = ["\nif(QNX)"]
        for target in targets:
            snippet_lines.append(f"  target_link_libraries({target} PRIVATE {library})")
        snippet_lines.append("endif()\n")
        new_text = old_text.rstrip("\n") + "\n" + "\n".join(snippet_lines)
        return self._unified_diff("CMakeLists.txt", old_text, new_text)

    def _patch_cmake_compile_definition(self, project_dir: Path, definition: str) -> str:
        cmake_path = project_dir / "CMakeLists.txt"
        if not definition or not cmake_path.is_file():
            return ""
        old_text = cmake_path.read_text(encoding="utf-8")
        if definition in old_text:
            return ""
        addition = f"\nif(QNX)\n  add_compile_definitions({definition})\nendif()\n"
        new_text = old_text.rstrip("\n") + "\n" + addition
        return self._unified_diff("CMakeLists.txt", old_text, new_text)

    def _patch_guard_header(self, project_dir: Path, diag_file: str, header: str) -> str:
        if not header:
            return ""
        rel_path = _resolve_relative_path(project_dir, diag_file)
        if rel_path is None:
            return ""
        file_path = project_dir / rel_path
        if not file_path.is_file():
            return ""
        old_text = file_path.read_text(encoding="utf-8")
        pattern = re.compile(rf'^(\s*#\s*include\s*<{re.escape(header)}>.*)$', re.MULTILINE)
        if not pattern.search(old_text):
            return ""
        if "#ifndef __QNX__" in old_text:
            return ""
        new_text = pattern.sub(
            r"#ifndef __QNX__\n\1\n#endif",
            old_text,
            count=1,
        )
        return self._unified_diff(rel_path.as_posix(), old_text, new_text)


class GeminiProvider(LLMProvider):
    """Google Gemini REST provider configured via GEMINI_API_KEY."""

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        endpoint_base: str = "https://generativelanguage.googleapis.com/v1beta/models",
        timeout_s: int = 60,
    ) -> None:
        resolved_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        if not resolved_key:
            raise ProviderConfigError(
                "GEMINI_API_KEY environment variable is not set. "
                "Export GEMINI_API_KEY or run with `--provider none` for deterministic rule recipes."
            )
        self.api_key = resolved_key
        self.model = model or os.environ.get("PORTWRIGHT_GEMINI_MODEL", "gemini-2.5-flash")
        self.endpoint_base = endpoint_base.rstrip("/")
        self.timeout_s = timeout_s

    def build_prompt(self, context: PatchContext) -> str:
        """Build a concise, rule-grounded prompt instructing the model to emit a minimal QNX patch."""
        diag_blocks: list[str] = []
        for idx, item in enumerate(context.report.classified, start=1):
            d = item.diagnostic
            rules_desc = "\n".join(
                f"    - Rule {r.id} ({r.doc_url}): {r.explanation} | Recipe: {r.fix_recipe}"
                for r in item.matched_rules
            )
            diag_blocks.append(
                f"{idx}. [{d.tool}] {d.file or '<unknown>'}:{d.line or '?'}: {d.message}\n{rules_desc}"
            )
        for u in context.report.unmatched:
            diag_blocks.append(
                f"- [unclassified/{u.tool}] {u.file or '<unknown>'}:{u.line or '?'}: {u.message}"
            )

        snippets_block = "\n\n".join(
            f"### {path}\n```\n{snippet}\n```"
            for path, snippet in context.file_snippets.items()
        )

        return (
            "You are portwright, an expert QNX SDP 8.0 C/C++ porting assistant.\n"
            f"Target architecture: {context.arch} | Build system: {context.build_system} | Iteration: {context.iteration}\n"
            "Requirements:\n"
            "1. Propose the MINIMAL unified diff (`git apply` compatible, `--- a/...` / `+++ b/...`) to fix the errors below.\n"
            "2. Every C/C++ source change MUST be guarded with `#ifdef __QNX__` or `#ifndef __QNX__` so non-QNX platforms stay intact.\n"
            "3. Every CMake change MUST be guarded with `if(QNX)`.\n"
            "4. Respond with JSON containing keys `rationale` (string) and `unified_diff` (string).\n\n"
            "## Diagnostics & Matched Rules\n"
            + "\n".join(diag_blocks)
            + "\n\n## Source Snippets\n"
            + (snippets_block or "(none)")
        )

    def propose_patch(self, context: PatchContext) -> PatchProposal:
        prompt = self.build_prompt(context)
        url = f"{self.endpoint_base}/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ProviderCallError(f"Gemini API HTTP error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise ProviderCallError(f"Gemini API connection error: {exc.reason}") from exc

        text = _extract_gemini_text(body)
        parsed = _parse_patch_json(text)
        rule_refs = [
            rule for item in context.report.classified for rule in item.matched_rules
        ]
        diff = parsed.get("unified_diff", "").strip()
        if diff and not diff.endswith("\n"):
            diff += "\n"
        return PatchProposal(
            unified_diff=diff,
            rationale=parsed.get("rationale", "Gemini proposed patch."),
            rule_ids=tuple(dict.fromkeys(r.id for r in rule_refs)),
            doc_urls=tuple(dict.fromkeys(r.doc_url for r in rule_refs)),
            provider=self.name,
            manual_required=not bool(diff),
        )


def _extract_gemini_text(response_json: dict[str, Any]) -> str:
    try:
        candidates = response_json["candidates"]
        parts = candidates[0]["content"]["parts"]
        return "".join(str(p.get("text", "")) for p in parts)
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderCallError(f"Unexpected Gemini response format: {response_json}") from exc


def _parse_patch_json(raw_text: str) -> dict[str, str]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ProviderCallError(f"Gemini response was not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ProviderCallError("Gemini JSON response must be an object.")
    return {
        "rationale": str(data.get("rationale", "")),
        "unified_diff": str(data.get("unified_diff", "")),
    }


def _resolve_relative_path(project_dir: Path, diag_file: str) -> Path | None:
    candidate = Path(diag_file)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(project_dir.resolve())
        except ValueError:
            return None
    return candidate


def create_provider(name: str, **kwargs: Any) -> LLMProvider:
    """Factory returning an LLMProvider for 'none' or 'gemini'."""
    normalized = name.strip().lower()
    if normalized == "none":
        return NoneProvider()
    if normalized == "gemini":
        return GeminiProvider(**kwargs)
    raise ProviderConfigError(
        f"Unknown LLM provider '{name}'. Supported providers: none, gemini."
    )
