"""Render one autoport run (logs/auto-<name>/) as a single self-contained HTML page.

    python -m portwright.htmlreport logs/auto-cpptrace -o cpptrace.html [--name cpptrace]

The page reads top to bottom the way a reviewer checks a port: what failed, which documented
QNX difference explains it, what was changed, and what the library's own tests say on QNX 8.0.
Timing values are never shown (QNX license terms: results describe the ported library only).
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

try:
    import yaml
except ImportError:  # the report still renders without rule links
    yaml = None

from portwright.buildsys import repo_root

ROOT = repo_root()

CSS = """
:root{--paper:#fff;--ink:#16202a;--muted:#556270;--line:#d8dee4;--err:#b42318;--ok:#1a7f37;--link:#0b5cad;--code:#f6f8fa}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.6 -apple-system,"Segoe UI","Noto Sans",Roboto,sans-serif}
main{max-width:46rem;margin:0 auto;padding:3rem 1.25rem 5rem}
h1{font-size:2.6rem;line-height:1.35;margin:0 0 .75rem;letter-spacing:-.02em}
h2{font-size:1.45rem;line-height:1.35;margin:3rem 0 .75rem}
h3{font-size:1.1rem;line-height:1.4;margin:2rem 0 .25rem}
p{margin:.5rem 0}
.lede{font-size:1.25rem;line-height:1.5;color:var(--ink);max-width:38rem}
.meta{color:var(--muted);font-size:.95rem}
a{color:var(--link)}
a:focus-visible{outline:3px solid var(--link);outline-offset:2px}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.86rem}
pre{background:var(--code);padding:1rem;overflow-x:auto;line-height:1.5;margin:.75rem 0}
.stairs{margin:2rem 0 .5rem}
.stairs svg{width:100%;height:auto;display:block}
.stairs figcaption{color:var(--muted);font-size:.95rem}
ol.iters{list-style:none;padding:0;margin:0}
ol.iters>li{border-top:1px solid var(--line);padding:1.25rem 0}
.count{font-weight:700}
.count.bad{color:var(--err)}.count.good{color:var(--ok)}
.rule{margin:.75rem 0 0}
.rule b{font-family:ui-monospace,Menlo,monospace;font-weight:600;font-size:.92rem}
ul.files{margin:.4rem 0 0;padding-left:1.2rem;color:var(--muted)}
.unres{color:var(--err)}
.d-add{color:var(--ok)}.d-del{color:var(--err)}.d-hunk{color:var(--muted)}.d-file{font-weight:700}
table{border-collapse:collapse;width:100%;margin:.75rem 0}
td,th{text-align:left;padding:.4rem .75rem .4rem 0;border-bottom:1px solid var(--line);vertical-align:top}
th{font-weight:600;color:var(--muted);font-size:.9rem}
.verdict{font-size:1.15rem;font-weight:700}
.verdict.ok{color:var(--ok)}.verdict.bad{color:var(--err)}
@media (max-width:600px){h1{font-size:2rem}body{font-size:16px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def _rules() -> dict:
    out = {}
    if yaml is None:
        return out
    for f in ("rules/qnx80.yaml", "rules/learned.yaml"):
        p = ROOT / f
        if p.exists():
            data = yaml.safe_load(p.read_text()) or {}
            for r in data.get("rules", data if isinstance(data, list) else []):
                if isinstance(r, dict) and r.get("id"):
                    out[r["id"]] = r
    return out


def _stairs(iters: list[dict]) -> str:
    counts = [max(0, int(i.get("errors", 0))) for i in iters] + [0]
    top = max(counts) or 1
    w, h, pad = 640, 200, 40
    step = (w - 2 * pad) / max(1, len(counts) - 1)
    ys = [pad + (h - 2 * pad) * (1 - c / top) for c in counts]
    d = f"M{pad},{ys[0]:.1f}"
    for k in range(1, len(counts)):
        x = pad + k * step
        d += f" H{x:.1f} V{ys[k]:.1f}"
    labels = []
    for k, c in enumerate(counts):
        x = pad + k * step
        txt = "clean build" if k == len(counts) - 1 and iters and iters[-1].get("rc") == 0 else f"{c}"
        if k == len(counts) - 1 and not (iters and iters[-1].get("rc") == 0):
            continue
        if k > 0 and c == counts[k - 1] and k != len(counts) - 1:
            continue  # same count as the step before: one label is enough
        if c == 0 and k != len(counts) - 1:
            continue  # the final "clean build" label covers it
        anchor = "end" if k == len(counts) - 1 else "start"
        labels.append(f'<text x="{x + (-4 if anchor == "end" else 4):.1f}" y="{ys[k] - 8:.1f}" text-anchor="{anchor}" '
                      f'font-size="22" fill="#16202a" font-weight="700">{txt}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Compiler errors per build: {", ".join(map(str, counts[:-1]))}">'
            f'<line x1="{pad}" y1="{h - pad}" x2="{w - pad}" y2="{h - pad}" stroke="#d8dee4"/>'
            f'<path d="{d}" fill="none" stroke="#b42318" stroke-width="4" stroke-linejoin="round"/>'
            + "".join(labels) + "</svg>")


def _diff(text: str, limit: int = 400) -> str:
    out = []
    for line in text.splitlines()[:limit]:
        e = html.escape(line)
        if line.startswith("diff --git"):
            out.append(f'<span class="d-file">{e}</span>')
        elif line.startswith("+") and not line.startswith("+++"):
            out.append(f'<span class="d-add">{e}</span>')
        elif line.startswith("-") and not line.startswith("---"):
            out.append(f'<span class="d-del">{e}</span>')
        elif line.startswith("@@"):
            out.append(f'<span class="d-hunk">{e}</span>')
        else:
            out.append(e)
    return "\n".join(out)


def _tests(run: Path) -> tuple[str, str]:
    """Return (verdict sentence, detail html). Timing values are stripped."""
    texts = []
    for f in sorted(run.glob("test-results*.txt")) + sorted(run.glob("qemu-tests*.log")):
        texts.append(f.read_text(errors="replace").replace("\r", ""))
    blob = "\n".join(texts)
    logs = sorted(run.glob("qemu-tests*.log"))
    last = logs[-1].read_text(errors="replace").replace("\r", "") if logs else ""
    if len(re.findall(r"^RES ", last, re.M)) > 1:  # several gtest binaries: add them up
        ran_b = [int(x) for x in re.findall(r"^\[=+\] (\d+) tests? from .* ran\.$", last, re.M)]
        fail_b = [int(x) for x in re.findall(r"^\[  FAILED  \] (\d+) tests?, listed below", last, re.M)]
        if ran_b:
            n, f = sum(ran_b), sum(fail_b)
            names = re.findall(r"^\[  FAILED  \] ([A-Za-z_][\w./]*)$", last, re.M)
            rows = "".join(f"<tr><td><code>{html.escape(x)}</code></td></tr>" for x in dict.fromkeys(names))
            detail = f"<table><tr><th>Failing test</th></tr>{rows}</table>" if rows else ""
            return (f"{n - f} of {n} of the library's own tests pass on QNX 8.0 (QEMU, x86_64)" + (f", {f} fail." if f else "."), detail)
    m = re.findall(r"\[\s*PASSED\s*\]\s*(\d+) tests", blob)
    ran = re.findall(r"(\d+) tests? from \d+ test suites? ran", blob)
    if m:
        p, n = int(m[-1]), int(ran[-1]) if ran else int(m[-1])
        return (f"{p} of {n} of the library's own tests pass on QNX 8.0 (QEMU, x86_64).", "")
    tap = re.findall(r"TAP_OK (\d+) TAP_NOTOK (\d+)", blob)
    if tap and int(tap[-1][0]) + int(tap[-1][1]) > 0:
        ok, bad = int(tap[-1][0]), int(tap[-1][1])
        names = re.findall(r"^not ok \d+ - (\S+)", blob, re.M)
        rows = "".join(f"<tr><td><code>{html.escape(n)}</code></td></tr>" for n in dict.fromkeys(names))
        detail = f"<table><tr><th>Failing test</th></tr>{rows}</table>" if rows else ""
        return (f"{ok} of {ok + bad} of the library's own tests pass on QNX 8.0 (QEMU, x86_64)" + (f", {bad} fail." if bad else "."), detail)
    res = re.findall(r"^RES (\S+) (-?\d+)", blob, re.M)
    if res:
        last = {}
        for name, rc in res:
            last[name] = int(rc)
        ok = sorted(k for k, v in last.items() if v == 0)
        skip = sorted(k for k, v in last.items() if v == 77)
        bad = sorted(k for k, v in last.items() if v not in (0, 77))
        rows = "".join(f"<tr><td><code>{html.escape(k)}</code></td><td>exit {last[k]}</td></tr>" for k in bad)
        detail = f"<table><tr><th>Failing test binary</th><th>Result</th></tr>{rows}</table>" if bad else ""
        s = f"{len(ok)} of {len(last)} test binaries pass on QNX 8.0 (QEMU, x86_64)"
        s += f", {len(skip)} skip themselves" if skip else ""
        s += f", {len(bad)} fail." if bad else "."
        return s, detail
    return "Tests were not run on QNX for this library.", ""


def render(run: Path, name: str) -> str:
    data = json.loads((run / "autoport.json").read_text())
    rules = _rules()
    iters = data.get("iterations", [])
    built = data.get("final_rc") == 0
    commit = (run / "upstream-commit.txt").read_text().strip()[:12] if (run / "upstream-commit.txt").exists() else ""
    verdict, test_detail = _tests(run)
    human = "no human edits" if built else "not finished"
    untouched = built and not any(it.get("edits") for it in iters)
    lede = ("Builds on QNX 8.0 unmodified; portwright found nothing to change. " if untouched
            else f"Builds on QNX 8.0 after {len(iters)} build{'s' if len(iters) != 1 else ''}, {human}. " if built
            else f"Still fails to build on QNX 8.0 after {len(iters)} builds. ") + verdict
    parts = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>{html.escape(name)} on QNX 8.0: portwright port record</title><style>{CSS}</style></head><body><main>",
             f"<h1>{html.escape(name)} on QNX 8.0</h1><p class='lede'>{html.escape(lede)}</p>",
             f"<p class='meta'>Upstream commit {html.escape(commit)}, QNX SDP 8.0, x86_64. Patch: {html.escape(data.get('diffstat', ''))}.</p>",
             f"<figure class='stairs'>{_stairs(iters)}<figcaption>Build errors after each build. Each step down is one round of fixes.</figcaption></figure>",
             "<h2>What portwright changed, build by build</h2><ol class='iters'>"]
    for it in iters:
        n, errs = it.get("n"), int(it.get("errors", 0))
        cls = "good" if it.get("rc") == 0 else "bad"
        state = "builds cleanly" if it.get("rc") == 0 else f"{errs} build error{'s' if errs != 1 else ''}"
        parts.append(f"<li><h3>Build {n}: <span class='count {cls}'>{state}</span></h3>")
        by_rule: dict[str, list[dict]] = {}
        for e in it.get("edits", []):
            by_rule.setdefault(e.get("rule", "?"), []).append(e)
        for rid, edits in by_rule.items():
            r = rules.get(rid, {})
            if rid.startswith("llm:"):
                why = "No documented rule matched. A language model proposed this edit; it was kept because the next build had fewer errors."
                head = f"Model fallback ({html.escape(rid[4:])})"
            else:
                why = (r.get("explanation") or "").strip()
                head = html.escape(rid)
            link = f" <a href='{html.escape(r['doc_url'])}'>QNX documentation</a>" if r.get("doc_url") else ""
            files = "".join(f"<li><code>{html.escape(e.get('file', ''))}</code>: {html.escape(e.get('what', ''))}</li>" for e in edits)
            parts.append(f"<div class='rule'><p><b>{head}</b></p><p>{html.escape(why)}{link}</p><ul class='files'>{files}</ul></div>")
        un = it.get("unresolved") or []
        if un and it.get("rc") != 0:
            items = "".join(f"<li><code>{html.escape(u)}</code></li>" for u in un[:6])
            parts.append(f"<p class='unres'>Errors no rule explained yet:</p><ul class='files'>{items}</ul>")
        if not it.get("edits") and it.get("rc") != 0 and not un:
            parts.append("<p>No further change was possible.</p>")
        parts.append("</li>")
    parts.append("</ol>")
    patch = next(iter(sorted(run.glob("*.patch"))), None)
    if patch:
        parts.append(f"<h2>The patch</h2><p>Every change is guarded so other platforms build exactly as before. "
                     f"File: <code>{html.escape(patch.name)}</code>.</p><pre>{_diff(patch.read_text(errors='replace'))}</pre>")
    vcls = "ok" if "fail." not in verdict and "not run" not in verdict else "bad"
    parts.append(f"<h2>The library's own tests on QNX 8.0</h2><p class='verdict {vcls}'>{html.escape(verdict)}</p>{test_detail}"
                 "<p class='meta'>These counts describe the ported library running on QNX. They are not measurements of QNX itself.</p>")
    parts.append("<h2>Reproduce</h2><pre>pip install git+https://github.com/Dream-no24/portwright\n"
                 f"portwright-port {html.escape(name)} &lt;git-url&gt; &lt;ref&gt;</pre>")
    parts.append("</main></body></html>")
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render an autoport run as HTML.")
    ap.add_argument("run", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--name")
    a = ap.parse_args(argv)
    name = a.name or a.run.name.removeprefix("auto-").split("-2026")[0]
    out = a.out or a.run / "report.html"
    out.write_text(render(a.run, name), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
