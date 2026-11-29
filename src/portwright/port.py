"""One command from upstream URL to QNX 8.0 port record.

    portwright-port <name> <git-url> [ref] [--cmake-args "..."] [--arch x86_64|aarch64le]

Clones the project into ./portwright-work/<name>, cross-builds it with QNX SDP 8.0 (sourced from
$QNX_SDP_ROOT or ~/qnx800), lets portwright fix documented Linux-to-QNX differences, and writes
./portwright-out/<name>/ with the patch, AUTOPORT_REPORT.md and report.html.
Running the tests on QNX in QEMU is covered in docs/CODELAB.md (scripts/autoport.sh).
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

from portwright import autoport, htmlreport
from portwright.buildsys import repo_root


def _sdp_env(root: Path) -> dict:
    env_sh = root / "qnxsdp-env.sh"
    if not env_sh.exists():
        sys.exit(f"QNX SDP 8.0 not found at {root}. Install it first: scripts/setup-sdp.sh (needs a myQNX account).")
    out = subprocess.run(["bash", "-c", f"source {shlex.quote(str(env_sh))} >/dev/null && env -0"],
                         capture_output=True, check=True).stdout.decode()
    return dict(kv.split("=", 1) for kv in out.split("\0") if "=" in kv)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("url")
    ap.add_argument("ref", nargs="?", default="")
    ap.add_argument("--cmake-args", default="")
    ap.add_argument("--arch", default="x86_64", choices=["x86_64", "aarch64le"])
    ap.add_argument("--max-iter", type=int, default=8)
    a = ap.parse_args(argv)
    os.environ.update(_sdp_env(Path(os.environ.get("QNX_SDP_ROOT", Path.home() / "qnx800"))))
    src = Path("portwright-work", a.name).resolve()
    out = Path("portwright-out", a.name).resolve()
    if not src.exists():
        subprocess.run(["git", "clone", "-q", a.url, str(src)], check=True)
        if a.ref:
            subprocess.run(["git", "-C", str(src), "checkout", "-q", a.ref], check=True)
        subprocess.run(["git", "-C", str(src), "submodule", "update", "-q", "--init", "--depth", "1"], check=False)
    out.mkdir(parents=True, exist_ok=True)
    tc = repo_root() / "toolchains" / f"qnx-{a.arch}.cmake"
    build = (f"rm -rf build && cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE={shlex.quote(str(tc))} "
             f"-DCMAKE_BUILD_TYPE=Release {a.cmake_args} && cmake --build build -j{os.cpu_count() or 2} -- -k 0")
    r = autoport.autoport(src, build, out, a.max_iter)
    (out / "upstream-commit.txt").write_text(subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"],
                                                            capture_output=True, text=True).stdout)
    htmlreport.main([str(out), "-o", str(out / "report.html"), "--name", a.name])
    print(("builds on QNX 8.0" if r["final_rc"] == 0 else "still fails on QNX 8.0") + f": {out / 'report.html'}")
    return 0 if r["final_rc"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
