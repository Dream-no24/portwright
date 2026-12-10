"""Preserve archive-failure evidence in build-*.log.errors extracts.

scripts/autoport.sh greps build logs into `build-*.log.errors` but the grep
patterns miss two things when ninja stops on an archive step (`lib*.a`) whose
input objects were never produced: the archiver's own message
(`ar: <obj>.o: No such file or directory` contains no `error:` token) and the
earlier compiler errors for those translation units. This module appends a
preserved-context section (verbatim lines with their original line numbers) so
the `.errors` file carries the root cause, not just `ninja: build stopped`.

Usage (matches the autoport.sh call):
  python -m portwright.diaglog <build-N.log>          # section to stdout
  python -m portwright.diaglog <build-N.log> --out x  # section appended to x
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from portwright.diagnostics import archive_missing_context


def render_errors_section(log_text: str) -> str:
    """Return the preserved-context section for `log_text`, or "" when the log
    has no archive step that failed on missing objects."""
    ctx = archive_missing_context(log_text)
    if ctx is None:
        return ""
    lines = [f"--- archive step failed with missing objects: {ctx.target} ---"]
    for offset, block_line in enumerate(ctx.failed_block):
        lines.append(f"{ctx.failed_block_line + offset}:{block_line}")
    if ctx.compiler_errors:
        lines.append("--- earlier compiler errors for these objects (preserved verbatim) ---")
        for line_no, line in ctx.compiler_errors:
            lines.append(f"{line_no}:{line}")
    else:
        lines.append(
            "note: no compiler diagnostics for the missing objects found in this log;"
            " the objects were never compiled (check why these sources are absent"
            " from the build graph)"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Append preserved archive-failure context to build log extracts.")
    ap.add_argument("log", help="path to the full build-N.log")
    ap.add_argument("--out", default=None, help="append the section to this file instead of stdout")
    args = ap.parse_args()
    section = render_errors_section(Path(args.log).read_text(errors="replace"))
    if not section:
        return 0
    if args.out:
        with open(args.out, "a", encoding="utf-8") as fh:
            fh.write(section)
    else:
        sys.stdout.write(section)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
