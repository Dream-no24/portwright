"""Command-line interface for portwright."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from portwright.buildsys import (
    SUPPORTED_ARCHS,
    BuildSystemError,
    SdpNotFoundError,
    detect_build_system,
    discover_sdp,
    load_port_manifest,
    run_build,
    toolchain_file_for_arch,
)
from portwright.diagnostics import parse_diagnostics
from portwright.llm import ProviderCallError, ProviderConfigError, create_provider
from portwright.patcher import PatchError, PatchRecord, SafetyViolationError, run_fix_loop
from portwright.qemu import QemuConfig, QemuToolMissingError, run_qemu_tests
from portwright.rules import RuleKnowledgeBase, default_rules_path
from portwright.report import emit_port_package


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level CLI parser with plan/build/fix/test/package/run-all."""
    parser = argparse.ArgumentParser(
        prog="portwright",
        description="AI porting agent for Linux/POSIX C/C++ projects to QNX SDP 8.0",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # plan
    p_plan = sub.add_parser("plan", help="Detect build system and print a QNX porting plan.")
    p_plan.add_argument("--project", type=Path, default=Path("."), help="Target project directory.")
    p_plan.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_plan.add_argument("--port-yaml", type=Path, default=None, help="Optional port.yaml descriptor.")
    p_plan.add_argument("--sdp-root", type=Path, default=None, help="Optional QNX SDP 8.0 root.")
    p_plan.add_argument("--rules", type=Path, default=None, help="Path to QNX rules YAML.")
    p_plan.add_argument("--json", action="store_true", help="Output plan as JSON.")

    # build
    p_build = sub.add_parser("build", help="Cross-build for QNX SDP 8.0 and classify diagnostics.")
    p_build.add_argument("--project", type=Path, default=Path("."))
    p_build.add_argument("--build-dir", type=Path, default=None)
    p_build.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_build.add_argument("--sdp-root", type=Path, default=None)
    p_build.add_argument("--rules", type=Path, default=None)
    p_build.add_argument("--cmake-arg", action="append", default=[], help="Extra configure/build arg.")

    # fix
    p_fix = sub.add_parser("fix", help="Run iterative worktree patch + rebuild loop.")
    p_fix.add_argument("--project", type=Path, default=Path("."))
    p_fix.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_fix.add_argument("--provider", choices=("none", "gemini"), default="none")
    p_fix.add_argument("--max-iterations", type=int, default=5)
    p_fix.add_argument("--sdp-root", type=Path, default=None)
    p_fix.add_argument("--rules", type=Path, default=None)
    p_fix.add_argument("--strict-qnx-guard", action="store_true")

    # test
    p_test = sub.add_parser("test", help="Run test binaries on QNX 8.0 QEMU and emit JUnit XML.")
    p_test.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_test.add_argument("--image-dir", type=Path, default=Path(".portwright/qemu-x86_64"))
    p_test.add_argument("--junit", type=Path, default=Path(".portwright/junit.xml"))
    p_test.add_argument("--sdp-root", type=Path, default=None)
    p_test.add_argument("--ssh-port", type=int, default=2222)
    p_test.add_argument("--no-build-image", action="store_true")
    p_test.add_argument("binaries", nargs="+", type=Path, help="Compiled QNX test binaries.")

    # package
    p_pkg = sub.add_parser(
        "package",
        help="Emit qnx-ports/build-files package, patch series, PORT_REPORT.md, and UPSTREAM_PR.md.",
    )
    p_pkg.add_argument("--project", type=Path, default=Path("."))
    p_pkg.add_argument("--name", type=str, default=None, help="Port package name.")
    p_pkg.add_argument("--version", type=str, default="0.1.0")
    p_pkg.add_argument("--upstream", type=str, default="https://example.com/upstream")
    p_pkg.add_argument("--issue", type=str, default=None)
    p_pkg.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_pkg.add_argument("--port-yaml", type=Path, default=None)
    p_pkg.add_argument("--patches-dir", type=Path, default=None)
    p_pkg.add_argument("--junit", type=Path, default=None)
    p_pkg.add_argument("--output-dir", type=Path, default=Path("portwright-out"))
    p_pkg.add_argument("--rules", type=Path, default=None)

    # run-all
    p_all = sub.add_parser(
        "run-all",
        help="Execute end-to-end plan -> fix -> (optional) QEMU test -> package pipeline.",
    )
    p_all.add_argument("--project", type=Path, default=Path("."))
    p_all.add_argument("--arch", choices=SUPPORTED_ARCHS, default="x86_64")
    p_all.add_argument("--provider", choices=("none", "gemini"), default="none")
    p_all.add_argument("--max-iterations", type=int, default=5)
    p_all.add_argument("--port-yaml", type=Path, default=None)
    p_all.add_argument("--sdp-root", type=Path, default=None)
    p_all.add_argument("--rules", type=Path, default=None)
    p_all.add_argument("--output-dir", type=Path, default=Path("portwright-out"))
    p_all.add_argument("--skip-qemu", action="store_true", help="Skip QEMU test execution.")
    p_all.add_argument("--test-binary", action="append", type=Path, default=[])

    return parser


def _cmd_plan(args: argparse.Namespace) -> int:
    detection = detect_build_system(args.project)
    kb = RuleKnowledgeBase.from_yaml(args.rules)
    manifest = load_port_manifest(args.port_yaml) if args.port_yaml else {}
    tc = toolchain_file_for_arch(args.arch) if detection.system == "cmake" else None

    try:
        sdp = discover_sdp(sdp_root=args.sdp_root)
        sdp_status = f"found (QNX_TARGET={sdp.qnx_target})"
    except SdpNotFoundError:
        sdp_status = "not found (set QNX_HOST/QNX_TARGET or mount /opt/qnx800)"

    plan_data = {
        "project": str(Path(args.project).resolve()),
        "port_name": manifest.get("name", Path(args.project).resolve().name),
        "arch": args.arch,
        "build_system": detection.system,
        "marker_file": str(detection.marker_file),
        "cmake_toolchain": str(tc) if tc else None,
        "rules_loaded": len(kb.rules),
        "rules_file": str(args.rules or default_rules_path()),
        "sdp_status": sdp_status,
        "notes": list(detection.notes),
    }

    if args.json:
        print(json.dumps(plan_data, indent=2))
    else:
        print(f"Portwright Plan for '{plan_data['port_name']}'")
        print(f"  Build system : {plan_data['build_system']} ({plan_data['marker_file']})")
        print(f"  Target arch  : {plan_data['arch']} (QNX SDP 8.0)")
        if tc:
            print(f"  Toolchain    : {tc}")
        print(f"  Rules loaded : {plan_data['rules_loaded']} ({plan_data['rules_file']})")
        print(f"  QNX SDP 8.0  : {sdp_status}")
        for note in detection.notes:
            print(f"  Note         : {note}")
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    build_dir = args.build_dir or (Path(args.project) / f"build-qnx-{args.arch}")
    kb = RuleKnowledgeBase.from_yaml(args.rules)
    result = run_build(
        project_dir=args.project,
        build_dir=build_dir,
        arch=args.arch,
        sdp_root=args.sdp_root,
        extra_args=args.cmake_arg,
    )
    if result.success:
        print(f"Build succeeded ({result.build_system}, {result.arch}) in {result.build_dir}")
        return 0

    diagnostics = parse_diagnostics(result.log)
    report = kb.classify(diagnostics)
    print(f"Build failed with {len(diagnostics)} diagnostics:", file=sys.stderr)
    for item in report.classified:
        rules_str = ", ".join(r.id for r in item.matched_rules)
        print(
            f"  [{rules_str}] {item.diagnostic.file or '?'}:{item.diagnostic.line or '?'} - {item.diagnostic.message}",
            file=sys.stderr,
        )
    for u in report.unmatched:
        print(
            f"  [unclassified] {u.file or '?'}:{u.line or '?'} - {u.message}",
            file=sys.stderr,
        )
    return result.returncode or 1


def _cmd_fix(args: argparse.Namespace) -> int:
    kb = RuleKnowledgeBase.from_yaml(args.rules)
    provider = create_provider(args.provider)
    result = run_fix_loop(
        project_dir=args.project,
        arch=args.arch,
        provider=provider,
        kb=kb,
        max_iterations=args.max_iterations,
        sdp_root=args.sdp_root,
        strict_qnx_guard=args.strict_qnx_guard,
    )
    print(f"Worktree : {result.worktree_dir} (branch {result.branch_name})")
    print(f"Patches  : {len(result.patches)}")
    print(f"Status   : {'PASS' if result.success else 'STOPPED'} ({result.stop_reason})")
    return 0 if result.success else 1


def _cmd_test(args: argparse.Namespace) -> int:
    config = QemuConfig(
        arch=args.arch,
        image_dir=args.image_dir,
        ssh_port=args.ssh_port,
    )
    run = run_qemu_tests(
        binaries=args.binaries,
        config=config,
        junit_path=args.junit,
        sdp_root=args.sdp_root,
        build_image=not args.no_build_image,
    )
    passed = sum(1 for c in run.cases if c.passed)
    print(f"QEMU tests: {passed}/{len(run.cases)} passed. JUnit XML: {run.junit_path}")
    return 0 if run.success else 1


def _load_patch_records_from_dir(patches_dir: Path | None) -> list[PatchRecord]:
    if patches_dir is None or not patches_dir.is_dir():
        return []
    records: list[PatchRecord] = []
    for idx, pfile in enumerate(sorted(patches_dir.glob("*.patch")), start=1):
        records.append(
            PatchRecord(
                iteration=idx,
                patch_path=pfile,
                rule_ids=(),
                doc_urls=(),
                rationale=f"Imported patch {pfile.name}",
                unified_diff=pfile.read_text(encoding="utf-8"),
                provider="imported",
            )
        )
    return records


def _cmd_package(args: argparse.Namespace) -> int:
    kb = RuleKnowledgeBase.from_yaml(args.rules)
    manifest = load_port_manifest(args.port_yaml) if args.port_yaml else {}
    port_name = args.name or manifest.get("name") or Path(args.project).resolve().name
    version = str(manifest.get("version", args.version))
    upstream = str(manifest.get("upstream", {}).get("repo", args.upstream))
    issue = manifest.get("upstream", {}).get("issue", args.issue)
    cmake_args = manifest.get("build", {}).get("cmake_args", [])

    try:
        build_system = detect_build_system(args.project).system
    except BuildSystemError:
        build_system = str(manifest.get("build", {}).get("system", "cmake"))

    patches = _load_patch_records_from_dir(args.patches_dir)
    artifacts = emit_port_package(
        output_dir=args.output_dir,
        port_name=port_name,
        version=version,
        upstream_repo=upstream,
        arch=args.arch,
        build_system=build_system,
        build_success=bool(patches),
        patches=patches,
        kb=kb,
        cmake_args=cmake_args,
        junit_path=args.junit,
        upstream_issue=issue,
    )
    print(f"Port package emitted at {artifacts.port_dir}")
    print(f"  Report      : {artifacts.report_md}")
    print(f"  Upstream PR : {artifacts.upstream_pr_md}")
    return 0


def _cmd_run_all(args: argparse.Namespace) -> int:
    kb = RuleKnowledgeBase.from_yaml(args.rules)
    manifest = load_port_manifest(args.port_yaml) if args.port_yaml else {}
    port_name = manifest.get("name") or Path(args.project).resolve().name
    version = str(manifest.get("version", "0.1.0"))
    upstream = str(manifest.get("upstream", {}).get("repo", "https://example.com/upstream"))
    issue = manifest.get("upstream", {}).get("issue")
    cmake_args = manifest.get("build", {}).get("cmake_args", [])

    provider = create_provider(args.provider)
    fix_res = run_fix_loop(
        project_dir=args.project,
        arch=args.arch,
        provider=provider,
        kb=kb,
        max_iterations=args.max_iterations,
        sdp_root=args.sdp_root,
    )

    junit_path: Path | None = None
    if not args.skip_qemu and fix_res.success and args.test_binary:
        junit_path = Path(args.output_dir) / "junit.xml"
        cfg = QemuConfig(arch=args.arch)
        run_qemu_tests(
            binaries=args.test_binary,
            config=cfg,
            junit_path=junit_path,
            sdp_root=args.sdp_root,
        )

    build_system = detect_build_system(args.project).system
    artifacts = emit_port_package(
        output_dir=args.output_dir,
        port_name=port_name,
        version=version,
        upstream_repo=upstream,
        arch=args.arch,
        build_system=build_system,
        build_success=fix_res.success,
        patches=fix_res.patches,
        kb=kb,
        cmake_args=cmake_args,
        junit_path=junit_path,
        upstream_issue=issue,
    )
    print(f"Pipeline finished ({'PASS' if fix_res.success else 'INCOMPLETE'}). Package: {artifacts.port_dir}")
    return 0 if fix_res.success else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the `portwright` CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    handlers = {
        "plan": _cmd_plan,
        "build": _cmd_build,
        "fix": _cmd_fix,
        "test": _cmd_test,
        "package": _cmd_package,
        "run-all": _cmd_run_all,
    }
    try:
        return handlers[args.command](args)
    except (
        SdpNotFoundError,
        QemuToolMissingError,
        ProviderConfigError,
        ProviderCallError,
        BuildSystemError,
        PatchError,
        SafetyViolationError,
        FileNotFoundError,
    ) as exc:
        print(f"portwright error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
