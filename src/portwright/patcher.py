"""Git worktree management, QNX guard validation, and iterative patch-rebuild loop."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from portwright.buildsys import BuildResult, detect_build_system, run_build
from portwright.diagnostics import Diagnostic, parse_diagnostics
from portwright.llm import LLMProvider, PatchContext, PatchProposal
from portwright.rules import ClassificationReport, RuleKnowledgeBase

CXX_EXTENSIONS: tuple[str, ...] = (".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx")
QNX_GUARD_RE = re.compile(r"(?:#\s*if(?:n?def)?\s+__QNX__|defined\s*\(\s*__QNX__\s*\))")


class PatchError(RuntimeError):
    """Raised when a patch fails QNX guard checks or cannot be applied cleanly."""


class SafetyViolationError(RuntimeError):
    """Raised if an operation would push to or mutate an upstream remote."""


@dataclass(frozen=True)
class PatchRecord:
    """Recorded patch applied during one iteration of the fix loop."""

    iteration: int
    patch_path: Path
    rule_ids: tuple[str, ...]
    doc_urls: tuple[str, ...]
    rationale: str
    unified_diff: str
    provider: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FixLoopResult:
    """Final outcome of the iterative build-classify-patch-rebuild loop."""

    success: bool
    iterations: int
    worktree_dir: Path
    branch_name: str
    patches: tuple[PatchRecord, ...] = field(default_factory=tuple)
    last_build: BuildResult | None = None
    last_report: ClassificationReport | None = None
    stop_reason: str = ""


class WorktreeManager:
    """Creates and manages isolated git worktrees for porting attempts.

    Safety invariant: portwright never pushes branches or commits to upstream remotes.
    """

    def __init__(self, repo_dir: Path) -> None:
        self.repo_dir = Path(repo_dir).resolve()

    def ensure_git_repo(self) -> None:
        proc = subprocess.run(
            ["git", "-C", str(self.repo_dir), "rev-parse", "--is-inside-work-tree"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or proc.stdout.strip() != "true":
            raise PatchError(
                f"{self.repo_dir} is not a git repository. "
                "Initialize git before running worktree patching."
            )

    def create_worktree(self, arch: str, worktree_root: Path | None = None) -> tuple[Path, str]:
        """Create an isolated git worktree and branch for QNX porting."""
        self.ensure_git_repo()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        branch_name = f"portwright/qnx-{arch}-{stamp}"
        base_dir = (
            Path(worktree_root)
            if worktree_root is not None
            else self.repo_dir / ".portwright" / "worktrees"
        )
        base_dir.mkdir(parents=True, exist_ok=True)
        worktree_dir = base_dir / f"qnx-{arch}-{stamp}"

        proc = subprocess.run(
            [
                "git",
                "-C",
                str(self.repo_dir),
                "worktree",
                "add",
                "-b",
                branch_name,
                str(worktree_dir),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise PatchError(f"Failed to create git worktree: {proc.stderr.strip()}")
        return worktree_dir, branch_name

    def remove_worktree(self, worktree_dir: Path) -> None:
        """Remove a previously created worktree (does not delete commits unless pruned)."""
        subprocess.run(
            ["git", "-C", str(self.repo_dir), "worktree", "remove", "--force", str(worktree_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )

    @staticmethod
    def assert_never_push(args: list[str]) -> None:
        """Safety guard ensuring git push is never invoked programmatically."""
        if any(tok == "push" for tok in args):
            raise SafetyViolationError(
                "Safety policy forbids automatic `git push` to upstream remotes."
            )


def validate_qnx_guards(diff_text: str) -> list[str]:
    """Check that C/C++ source edits in a unified diff are guarded with __QNX__.

    Returns a list of warning strings for any C/C++ file hunk lacking `#ifdef __QNX__`,
    `#ifndef __QNX__`, or `defined(__QNX__)`.
    """
    warnings: list[str] = []
    current_file: str | None = None
    added_lines: list[str] = []

    def _check_current() -> None:
        if not current_file or not added_lines:
            return
        if Path(current_file).suffix.lower() in CXX_EXTENSIONS:
            joined = "\n".join(added_lines)
            if not QNX_GUARD_RE.search(joined):
                warnings.append(
                    f"C/C++ change in '{current_file}' is missing an explicit "
                    "`#ifdef __QNX__` / `#ifndef __QNX__` guard."
                )

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            _check_current()
            current_file = line[6:].strip()
            added_lines = []
        elif line.startswith("+") and not line.startswith("+++"):
            added_lines.append(line[1:])

    _check_current()
    return warnings


def apply_patch(
    worktree_dir: Path,
    proposal: PatchProposal,
    patch_output_path: Path,
    iteration: int,
    strict_qnx_guard: bool = False,
) -> PatchRecord:
    """Validate, apply, and commit a PatchProposal inside an isolated git worktree."""
    if not proposal.unified_diff.strip():
        raise PatchError("Cannot apply an empty unified diff.")

    guard_warnings = validate_qnx_guards(proposal.unified_diff)
    if strict_qnx_guard and guard_warnings:
        raise PatchError("; ".join(guard_warnings))

    patch_output_path.parent.mkdir(parents=True, exist_ok=True)
    patch_output_path.write_text(proposal.unified_diff, encoding="utf-8")

    check_proc = subprocess.run(
        ["git", "-C", str(worktree_dir), "apply", "--check", str(patch_output_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if check_proc.returncode != 0:
        raise PatchError(
            f"Patch check failed for {patch_output_path}: {check_proc.stderr.strip()}"
        )

    apply_proc = subprocess.run(
        ["git", "-C", str(worktree_dir), "apply", str(patch_output_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if apply_proc.returncode != 0:
        raise PatchError(
            f"Failed to apply patch {patch_output_path}: {apply_proc.stderr.strip()}"
        )

    subprocess.run(
        ["git", "-C", str(worktree_dir), "add", "-A"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    rules_label = ", ".join(proposal.rule_ids) if proposal.rule_ids else "unclassified"
    commit_msg = (
        f"portwright(qnx): iteration {iteration} ({rules_label})\n\n"
        f"{proposal.rationale}\n"
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(worktree_dir),
            "-c",
            "user.name=portwright",
            "-c",
            "user.email=portwright@users.noreply.github.com",
            "commit",
            "-m",
            commit_msg,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )

    return PatchRecord(
        iteration=iteration,
        patch_path=patch_output_path,
        rule_ids=proposal.rule_ids,
        doc_urls=proposal.doc_urls,
        rationale=proposal.rationale,
        unified_diff=proposal.unified_diff,
        provider=proposal.provider,
        warnings=tuple(guard_warnings),
    )


def _collect_snippets(worktree_dir: Path, diagnostics: list[Diagnostic], radius: int = 12) -> dict[str, str]:
    snippets: dict[str, str] = {}
    for diag in diagnostics:
        if not diag.file or diag.file in snippets:
            continue
        candidate = Path(diag.file)
        if candidate.is_absolute():
            try:
                candidate = candidate.resolve().relative_to(worktree_dir.resolve())
            except ValueError:
                continue
        full = worktree_dir / candidate
        if not full.is_file():
            continue
        lines = full.read_text(encoding="utf-8", errors="replace").splitlines()
        if diag.line is not None and 1 <= diag.line <= len(lines):
            start = max(0, diag.line - radius - 1)
            end = min(len(lines), diag.line + radius)
        else:
            start, end = 0, min(len(lines), 60)
        numbered = [f"{i + 1}: {lines[i]}" for i in range(start, end)]
        snippets[candidate.as_posix()] = "\n".join(numbered)
    return snippets


BuildCallable = Callable[[Path, Path, str], BuildResult]


def run_fix_loop(
    project_dir: Path,
    arch: str,
    provider: LLMProvider,
    kb: RuleKnowledgeBase,
    max_iterations: int = 5,
    sdp_root: Path | None = None,
    worktree_root: Path | None = None,
    strict_qnx_guard: bool = False,
    build_fn: BuildCallable | None = None,
) -> FixLoopResult:
    """Run the iterative build -> parse -> classify -> patch -> rebuild loop in a git worktree."""
    if max_iterations < 1:
        raise ValueError("max_iterations must be >= 1")

    manager = WorktreeManager(project_dir)
    worktree_dir, branch_name = manager.create_worktree(arch=arch, worktree_root=worktree_root)
    detection = detect_build_system(worktree_dir)
    patches_dir = worktree_dir / ".portwright" / "patches"

    def _default_build(src_dir: Path, bld_dir: Path, target_arch: str) -> BuildResult:
        return run_build(
            project_dir=src_dir,
            build_dir=bld_dir,
            arch=target_arch,
            sdp_root=sdp_root,
        )

    runner = build_fn or _default_build
    applied_records: list[PatchRecord] = []
    last_build: BuildResult | None = None
    last_report: ClassificationReport | None = None

    for iteration in range(1, max_iterations + 1):
        build_dir = worktree_dir / f"build-qnx-{arch}"
        last_build = runner(worktree_dir, build_dir, arch)
        if last_build.success:
            return FixLoopResult(
                success=True,
                iterations=iteration,
                worktree_dir=worktree_dir,
                branch_name=branch_name,
                patches=tuple(applied_records),
                last_build=last_build,
                last_report=last_report,
                stop_reason="Build succeeded.",
            )

        diagnostics = parse_diagnostics(last_build.log)
        last_report = kb.classify(diagnostics)
        snippets = _collect_snippets(worktree_dir, diagnostics)

        proposal = provider.propose_patch(
            PatchContext(
                project_dir=worktree_dir,
                build_system=detection.system,
                arch=arch,
                report=last_report,
                file_snippets=snippets,
                iteration=iteration,
            )
        )

        if proposal.manual_required or not proposal.unified_diff.strip():
            return FixLoopResult(
                success=False,
                iterations=iteration,
                worktree_dir=worktree_dir,
                branch_name=branch_name,
                patches=tuple(applied_records),
                last_build=last_build,
                last_report=last_report,
                stop_reason=proposal.rationale or "Provider could not generate a patch.",
            )

        patch_path = patches_dir / f"{iteration:04d}-qnx-{arch}.patch"
        record = apply_patch(
            worktree_dir=worktree_dir,
            proposal=proposal,
            patch_output_path=patch_path,
            iteration=iteration,
            strict_qnx_guard=strict_qnx_guard,
        )
        applied_records.append(record)

    return FixLoopResult(
        success=False,
        iterations=max_iterations,
        worktree_dir=worktree_dir,
        branch_name=branch_name,
        patches=tuple(applied_records),
        last_build=last_build,
        last_report=last_report,
        stop_reason=f"Reached max_iterations ({max_iterations}) without a clean build.",
    )
