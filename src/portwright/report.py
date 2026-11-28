"""Emit qnx-ports/build-files compatible port packages, patch series, PORT_REPORT.md, and PR drafts."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from portwright.patcher import PatchRecord
from portwright.rules import RuleKnowledgeBase


@dataclass(frozen=True)
class JUnitSummary:
    """Parsed summary from a JUnit XML report."""

    tests: int
    failures: int
    errors: int
    duration_s: float

    @property
    def passed(self) -> int:
        return max(0, self.tests - self.failures - self.errors)


@dataclass(frozen=True)
class PackageArtifacts:
    """Paths to all generated port package artifacts."""

    port_dir: Path
    makefile: Path
    common_mk: Path
    patches_dir: Path
    patch_files: tuple[Path, ...]
    report_md: Path
    upstream_pr_md: Path


def parse_junit_summary(junit_path: Path | None) -> JUnitSummary | None:
    """Read test counts from a JUnit XML file if present."""
    if junit_path is None or not Path(junit_path).is_file():
        return None
    tree = ET.parse(junit_path)
    root = tree.getroot()
    suites = root.findall("testsuite") if root.tag == "testsuites" else [root]
    tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
    failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
    errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
    duration = sum(float(s.attrib.get("time", 0.0)) for s in suites)
    return JUnitSummary(tests=tests, failures=failures, errors=errors, duration_s=duration)


def render_qnx_ports_makefile(port_name: str) -> str:
    """Render top-level Makefile compatible with github.com/qnx-ports/build-files layout."""
    # TODO-verify: Confirm exact recursion/include conventions in github.com/qnx-ports/build-files for SDP 8.0.
    return (
        f"# QNX port Makefile for {port_name}\n"
        "# Layout compatible with https://github.com/qnx-ports/build-files\n"
        "# TODO-verify: Confirm exact qnx-ports/build-files target recursion macros for SDP 8.0.\n\n"
        "LIST=CPU\n"
        "include recurse.mk\n"
    )


def render_qnx_ports_common_mk(
    port_name: str,
    version: str,
    upstream_repo: str,
    build_system: str,
    cmake_args: Sequence[str] = (),
) -> str:
    """Render common.mk compatible with github.com/qnx-ports/build-files style."""
    extra_flags = " ".join(cmake_args)
    # TODO-verify: Confirm exact qnx-ports/build-files common.mk variable names (e.g. EXTRA_CMAKE_FLAGS / DIST_ARCHIVE).
    return (
        f"# common.mk for {port_name} ({version})\n"
        f"# Upstream: {upstream_repo}\n"
        "# TODO-verify: Verify qnx-ports/build-files common.mk macro names against QNX SDP 8.0 port templates.\n\n"
        "ifndef QCONFIG\n"
        "QCONFIG=qconfig.mk\n"
        "endif\n"
        "include $(QCONFIG)\n\n"
        f"NAME={port_name}\n"
        f"PORT_VERSION={version}\n"
        f"UPSTREAM_URL={upstream_repo}\n"
        f"BUILD_SYSTEM={build_system}\n"
        "USEFILE=\n\n"
        f"CMAKE_ARGS += -DCMAKE_SYSTEM_NAME=QNX {extra_flags}\n\n"
        "include $(MKFILES_ROOT)/qtargets.mk\n"
    )


def render_port_report(
    port_name: str,
    upstream_repo: str,
    arch: str,
    build_system: str,
    build_success: bool,
    patches: Sequence[PatchRecord],
    kb: RuleKnowledgeBase,
    junit_summary: JUnitSummary | None = None,
    upstream_issue: str | None = None,
) -> str:
    """Generate PORT_REPORT.md citing rule IDs, QNX doc URLs, patches, and test evidence."""
    lines: list[str] = [
        f"# QNX SDP 8.0 Port Report: {port_name}",
        "",
        "## Overview",
        f"- **Upstream Repository**: {upstream_repo}",
    ]
    if upstream_issue:
        lines.append(f"- **Tracking Issue**: {upstream_issue}")
    lines.extend(
        [
            f"- **Target Architecture**: `{arch}` (QNX SDP 8.0)",
            f"- **Detected Build System**: `{build_system}`",
            f"- **Cross-Build Status**: {'PASS' if build_success else 'FAIL / INCOMPLETE'}",
            "",
            "## QEMU Test Evidence",
        ]
    )
    if junit_summary is not None:
        lines.append(
            f"- **JUnit Summary**: {junit_summary.passed}/{junit_summary.tests} passed, "
            f"{junit_summary.failures} failures, {junit_summary.errors} errors "
            f"({junit_summary.duration_s:.2f}s)"
        )
    else:
        lines.append("- **JUnit Summary**: Not executed yet (QNX SDP 8.0 / QEMU required for target execution).")

    lines.extend(
        [
            "",
            "## Patch Series & Evidence",
            "",
            "| Patch | Rule IDs | QNX Documentation | Verification | Rationale |",
            "| --- | --- | --- | --- | --- |",
        ]
    )

    if not patches:
        lines.append("| (none) | - | - | - | No patches generated |")
    else:
        for idx, patch in enumerate(patches, start=1):
            patch_name = f"{idx:04d}-{port_name}-qnx.patch"
            rules_str = ", ".join(f"`{rid}`" for rid in patch.rule_ids) or "unclassified"
            urls = list(patch.doc_urls)
            if not urls:
                for rid in patch.rule_ids:
                    rule = kb.get(rid)
                    if rule:
                        urls.append(rule.doc_url)
            docs_str = "<br>".join(f"[docs]({u})" for u in dict.fromkeys(urls)) or "-"
            test_status = (
                f"{junit_summary.passed}/{junit_summary.tests} passed"
                if junit_summary is not None
                else ("Build PASS" if build_success else "Pending target test")
            )
            rationale_clean = patch.rationale.replace("\n", " ").replace("|", "\\|")
            lines.append(
                f"| `{patch_name}` | {rules_str} | {docs_str} | {test_status} | {rationale_clean} |"
            )

    lines.extend(
        [
            "",
            "## Safety & Verification Notes",
            "- All patches were produced inside an isolated git worktree.",
            "- `portwright` never pushes branches or opens PRs automatically; review `UPSTREAM_PR.md` before submitting.",
        ]
    )
    return "\n".join(lines) + "\n"


def render_upstream_pr_draft(
    port_name: str,
    upstream_repo: str,
    patches: Sequence[PatchRecord],
    junit_summary: JUnitSummary | None = None,
    upstream_issue: str | None = None,
) -> str:
    """Generate UPSTREAM_PR.md ready for human review before manual submission."""
    issue_ref = f"Addresses {upstream_issue}." if upstream_issue else ""
    test_note = (
        f"Verified in QNX SDP 8.0 QEMU (`x86_64`): {junit_summary.passed}/{junit_summary.tests} tests passed."
        if junit_summary is not None
        else "Cross-build and QEMU target verification notes should be attached prior to submitting."
    )
    patch_bullets = "\n".join(
        f"- **Patch {idx:04d}** ({', '.join(p.rule_ids) or 'manual'}): {p.rationale.splitlines()[0]}"
        for idx, p in enumerate(patches, start=1)
    ) or "- (No patches attached)"

    return (
        f"# Draft PR: Add QNX SDP 8.0 support for {port_name}\n\n"
        f"Target repository: {upstream_repo}\n"
        f"{issue_ref}\n\n"
        "## Summary\n"
        f"This PR adds minimal QNX Neutrino (SDP 8.0) compatibility guards (`#ifdef __QNX__` / `if(QNX)`) "
        f"for `{port_name}` without altering existing Linux, macOS, or Windows behavior.\n\n"
        "## Changes\n"
        f"{patch_bullets}\n\n"
        "## Testing\n"
        f"- {test_note}\n\n"
        "## Maintainer Checklist\n"
        "- [ ] Confirmed all `#ifdef __QNX__` blocks are minimal and localized.\n"
        "- [ ] Verified against QNX SDP 8.0 (`qcc` / `q++`) before manual push.\n"
    )


def emit_port_package(
    output_dir: Path,
    port_name: str,
    version: str,
    upstream_repo: str,
    arch: str,
    build_system: str,
    build_success: bool,
    patches: Sequence[PatchRecord],
    kb: RuleKnowledgeBase,
    cmake_args: Sequence[str] = (),
    junit_path: Path | None = None,
    upstream_issue: str | None = None,
) -> PackageArtifacts:
    """Emit qnx-ports/build-files package, patch series, PORT_REPORT.md, and UPSTREAM_PR.md."""
    output_dir = Path(output_dir)
    port_dir = output_dir / "ports" / port_name
    patches_dir = port_dir / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    makefile = port_dir / "Makefile"
    makefile.write_text(render_qnx_ports_makefile(port_name), encoding="utf-8")

    common_mk = port_dir / "common.mk"
    common_mk.write_text(
        render_qnx_ports_common_mk(
            port_name=port_name,
            version=version,
            upstream_repo=upstream_repo,
            build_system=build_system,
            cmake_args=cmake_args,
        ),
        encoding="utf-8",
    )

    patch_files: list[Path] = []
    for idx, record in enumerate(patches, start=1):
        dest = patches_dir / f"{idx:04d}-{port_name}-qnx.patch"
        dest.write_text(record.unified_diff, encoding="utf-8")
        patch_files.append(dest)

    junit_summary = parse_junit_summary(junit_path)
    report_md = port_dir / "PORT_REPORT.md"
    report_md.write_text(
        render_port_report(
            port_name=port_name,
            upstream_repo=upstream_repo,
            arch=arch,
            build_system=build_system,
            build_success=build_success,
            patches=patches,
            kb=kb,
            junit_summary=junit_summary,
            upstream_issue=upstream_issue,
        ),
        encoding="utf-8",
    )

    upstream_pr_md = port_dir / "UPSTREAM_PR.md"
    upstream_pr_md.write_text(
        render_upstream_pr_draft(
            port_name=port_name,
            upstream_repo=upstream_repo,
            patches=patches,
            junit_summary=junit_summary,
            upstream_issue=upstream_issue,
        ),
        encoding="utf-8",
    )

    return PackageArtifacts(
        port_dir=port_dir,
        makefile=makefile,
        common_mk=common_mk,
        patches_dir=patches_dir,
        patch_files=tuple(patch_files),
        report_md=report_md,
        upstream_pr_md=upstream_pr_md,
    )
