"""Rule knowledge base for classifying QNX SDP 8.0 build and porting diagnostics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

from portwright.buildsys import repo_root
from portwright.diagnostics import Diagnostic

REQUIRED_RULE_KEYS: tuple[str, ...] = (
    "id",
    "regex",
    "explanation",
    "fix_recipe",
    "doc_url",
)


class RuleValidationError(ValueError):
    """Raised when a rule knowledge base YAML file is malformed."""


@dataclass(frozen=True)
class Rule:
    """A single QNX 8.0 compatibility rule."""

    id: str
    regex: str
    explanation: str
    fix_recipe: str
    doc_url: str
    category: str = "general"
    verified: bool = False
    auto_patch: dict[str, Any] | None = None
    _compiled: re.Pattern[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        try:
            compiled = re.compile(self.regex)
        except re.error as exc:
            raise RuleValidationError(
                f"Invalid regex in rule '{self.id}': {exc}"
            ) from exc
        object.__setattr__(self, "_compiled", compiled)

    def matches(self, diagnostic: Diagnostic) -> bool:
        """Return True if this rule matches either the diagnostic message or raw line."""
        return bool(
            self._compiled.search(diagnostic.message)
            or (diagnostic.raw and self._compiled.search(diagnostic.raw))
        )


@dataclass(frozen=True)
class ClassifiedDiagnostic:
    """A diagnostic paired with every matching QNX rule."""

    diagnostic: Diagnostic
    matched_rules: tuple[Rule, ...]


@dataclass(frozen=True)
class ClassificationReport:
    """Summary of classifying a batch of build diagnostics."""

    classified: tuple[ClassifiedDiagnostic, ...]
    unmatched: tuple[Diagnostic, ...]
    rule_hit_counts: dict[str, int]

    @property
    def matched_rule_ids(self) -> list[str]:
        """Return ordered unique rule IDs triggered in this report."""
        return list(self.rule_hit_counts.keys())


def default_rules_path() -> Path:
    """Return the default path to rules/qnx80.yaml."""
    return repo_root() / "rules" / "qnx80.yaml"


class RuleKnowledgeBase:
    """Loads and applies QNX SDP 8.0 porting rules."""

    def __init__(self, version: str, rules: list[Rule]) -> None:
        self.version = version
        self.rules = rules
        self._by_id = {rule.id: rule for rule in rules}

    @classmethod
    def from_yaml(cls, path: Path | None = None) -> "RuleKnowledgeBase":
        """Load and validate a YAML rule file."""
        rules_path = Path(path) if path is not None else default_rules_path()
        if not rules_path.is_file():
            raise FileNotFoundError(f"Rule knowledge base file not found: {rules_path}")

        data = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "rules" not in data or not isinstance(data["rules"], list):
            raise RuleValidationError(f"Rule file {rules_path} must contain a top-level 'rules' list.")

        seen_ids: set[str] = set()
        parsed_rules: list[Rule] = []
        for idx, raw_rule in enumerate(data["rules"]):
            if not isinstance(raw_rule, dict):
                raise RuleValidationError(f"Rule #{idx} in {rules_path} must be a mapping.")
            missing = [key for key in REQUIRED_RULE_KEYS if not raw_rule.get(key)]
            if missing:
                raise RuleValidationError(
                    f"Rule #{idx} in {rules_path} is missing required fields: {', '.join(missing)}"
                )
            rule_id = str(raw_rule["id"])
            if rule_id in seen_ids:
                raise RuleValidationError(f"Duplicate rule id '{rule_id}' in {rules_path}")
            seen_ids.add(rule_id)

            auto_patch = raw_rule.get("auto_patch")
            if auto_patch is not None and not isinstance(auto_patch, dict):
                raise RuleValidationError(f"Rule '{rule_id}' auto_patch must be a mapping.")

            parsed_rules.append(
                Rule(
                    id=rule_id,
                    regex=str(raw_rule["regex"]),
                    explanation=str(raw_rule["explanation"]).strip(),
                    fix_recipe=str(raw_rule["fix_recipe"]).strip(),
                    doc_url=str(raw_rule["doc_url"]).strip(),
                    category=str(raw_rule.get("category", "general")),
                    verified=bool(raw_rule.get("verified", False)),
                    auto_patch=auto_patch,
                )
            )

        return cls(version=str(data.get("version", "8.0")), rules=parsed_rules)

    def get(self, rule_id: str) -> Rule | None:
        """Lookup a rule by ID."""
        return self._by_id.get(rule_id)

    def classify(self, diagnostics: Iterable[Diagnostic]) -> ClassificationReport:
        """Match diagnostics against all loaded rules."""
        classified: list[ClassifiedDiagnostic] = []
        unmatched: list[Diagnostic] = []
        hit_counts: dict[str, int] = {}

        for diag in diagnostics:
            if diag.severity == "note":
                continue
            matches = tuple(rule for rule in self.rules if rule.matches(diag))
            if matches:
                classified.append(ClassifiedDiagnostic(diagnostic=diag, matched_rules=matches))
                for rule in matches:
                    hit_counts[rule.id] = hit_counts.get(rule.id, 0) + 1
            else:
                unmatched.append(diag)

        return ClassificationReport(
            classified=tuple(classified),
            unmatched=tuple(unmatched),
            rule_hit_counts=hit_counts,
        )
