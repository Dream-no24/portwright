"""LLM fallback for errors no rule covers. Model-agnostic: any OpenAI-compatible chat endpoint.

PORTWRIGHT_LLM is a comma-separated provider chain, tried in order (default "gemini,groq"):
  gemini  -> Google AI Studio OpenAI-compatible endpoint, GEMINI_API_KEY (free tier)
  groq    -> api.groq.com, GROQ_API_KEY, openai/gpt-oss-120b (free tier)
  nvidia  -> integrate.api.nvidia.com, NVIDIA_API_KEY
  github  -> models.github.ai, GITHUB_TOKEN
  custom  -> PORTWRIGHT_LLM_URL / PORTWRIGHT_LLM_KEY / PORTWRIGHT_LLM_MODEL
Override a preset's model with PORTWRIGHT_MODEL_<NAME>, e.g. PORTWRIGHT_MODEL_GROQ=llama-3.3-70b-versatile.
The model only *proposes* edits; autoport keeps them only if the next build has fewer errors,
and the final port must still pass its tests on QNX.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

PRESETS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-3.6-flash"),
    "gemini-lite": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-3.5-flash"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", "z-ai/glm-5.3-flash"),
    "github": ("https://models.github.ai/inference", "GITHUB_TOKEN", "openai/gpt-4.1-mini"),
}

SYSTEM = (
    "You are porting a Linux C/C++ project to QNX Neutrino 8.0 (QNX SDP 8.0, qcc/q++ = GCC front end + LLVM libc++ std::__2, "
    "x86_64/aarch64le, ELF, POSIX). Known QNX facts: BSD sockets need -lsocket; no <execinfo.h>, no epoll, no prctl; "
    "<link.h> is <sys/link.h>, <elf.h> is <sys/elf.h>; /proc/self/exe does not exist (use /proc/self/exefile, a text file); "
    "/proc/self/maps does not exist (use /proc/self/pmap CSV); strict -std modes hide POSIX unless _QNX_SOURCE is defined; "
    "<unwind.h> needs _GNU_SOURCE. Make the smallest change that compiles on QNX and keeps Linux behaviour unchanged: "
    "guard QNX code with `#if defined(__QNX__)` (or CMAKE_SYSTEM_NAME STREQUAL \"QNX\" in CMake). "
    "Answer with JSON only."
)

FORMAT = (
    'Return JSON: {"diagnosis": "<one paragraph root cause>", '
    '"edits": [{"file": "<path relative to project root>", "find": "<exact existing text, unique in the file>", '
    '"replace": "<new text>"}], '
    '"rule": {"id": "qnx-<short-kebab-id>", "regex": "<python regex matching the compiler error>", '
    '"explanation": "<why this differs on QNX>", "fix_recipe": "<how to fix in general>"}}'
)


def _chat(provider: str, messages: list[dict]) -> tuple[str, str]:
    if provider == "custom":
        url, key, model = os.environ["PORTWRIGHT_LLM_URL"], os.environ.get("PORTWRIGHT_LLM_KEY", ""), os.environ["PORTWRIGHT_LLM_MODEL"]
    else:
        url, key_env, model = PRESETS[provider]
        key = os.environ.get(key_env, "")
        model = os.environ.get(f"PORTWRIGHT_MODEL_{provider.upper().replace('-', '_')}", model)
        if not key:
            raise RuntimeError(f"{key_env} not set")
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.1}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "User-Agent": "portwright/0.1 (+https://github.com/Dream-no24/portwright)"})
    with urllib.request.urlopen(req, timeout=int(os.environ.get("PORTWRIGHT_LLM_TIMEOUT", "120"))) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"], f"{provider}:{model}"


def _context(root: Path, diags, max_files: int = 4, radius: int = 30) -> str:
    by_file: dict[str, list] = {}
    for d in diags:
        if d.file:
            by_file.setdefault(d.file, []).append(d)
    parts = []
    for f, ds in list(by_file.items())[:max_files]:
        p = Path(f) if Path(f).is_absolute() else root / f
        try:
            rel = p.resolve().relative_to(root.resolve())
            lines = p.read_text(errors="replace").split("\n")
        except (ValueError, OSError):
            continue
        ln = max(1, ds[0].line or 1)
        lo, hi = max(0, ln - radius), min(len(lines), ln + radius)
        msgs = "\n".join(sorted({f"  line {d.line}: {d.message}" for d in ds})[:8])
        snippet = "\n".join(f"{i+1:5d}| {lines[i]}" for i in range(lo, hi))
        parts.append(f"### {rel}\nerrors:\n{msgs}\n```\n{snippet}\n```")
    return "\n\n".join(parts)


def _parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in model answer")
    return json.loads(m.group(0))


def propose_and_apply(root: Path, diags, history: list[str] | None = None) -> dict | None:
    """Ask the provider chain for a fix and apply its edits. Returns a record (with file backups for revert) or None."""
    chain = [p.strip() for p in os.environ.get("PORTWRIGHT_LLM", "gemini,groq,gemini-lite").split(",") if p.strip()]
    ctx = _context(root, diags)
    nfiles = len({d.file for d in diags if d.file})
    link_only = not ctx  # e.g. "undefined reference" from the linker: no source location, the fix is in the build file
    if link_only:
        ctx = "### Linker errors (no source location)\n" + "\n".join(sorted({d.message for d in diags})[:20])
    if nfiles >= 3 or link_only:
        for bf in ("CMakeLists.txt", "meson.build", "configure.ac", "Makefile"):
            bp = root / bf
            if bp.exists():
                head = bp.read_text(errors="replace").split("\n")[:80]
                ctx += f"\n\n### {bf} (first 80 lines)\n```\n" + "\n".join(head) + "\n```"
                break
        ctx += (f"\n\nNOTE: {len(diags)} errors in {nfiles} files share the same root cause. Prefer ONE build-wide fix "
                "in the build file above (guarded for QNX) over per-file edits, because a macro defined inside one header "
                "has no effect if a system header was already included earlier.")
    user = f"Unresolved QNX 8.0 build errors and the surrounding code:\n\n{ctx}\n\n"
    if history:
        user += "Earlier attempts that did NOT reduce the errors (do not repeat them):\n" + "\n".join(history) + "\n\n"
    user += FORMAT
    errors = []
    for prov in chain:
        try:
            text, model = _chat(prov, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])
            ans = _parse(text)
        except Exception as e:  # provider down / quota / bad JSON -> next provider
            errors.append(f"{prov}: {str(e)[:120]}")
            continue
        applied, backups = [], {}
        for e in ans.get("edits", [])[:12]:
            p = (root / e.get("file", "")).resolve()
            try:
                p.relative_to(root.resolve())
                t = p.read_text(errors="replace")
            except (ValueError, OSError):
                continue
            find, rep = e.get("find", ""), e.get("replace", "")
            if find and t.count(find) == 1:
                backups.setdefault(str(p), t)
                p.write_text(t.replace(find, rep, 1))
                applied.append({"file": str(p.relative_to(root.resolve())), "find": find[:200], "replace": rep[:400]})
        if applied:
            return {"model": model, "diagnosis": ans.get("diagnosis", ""), "edits": applied, "rule": ans.get("rule"),
                    "backups": backups, "provider_errors": errors}
        errors.append(f"{prov}: no applicable edits")
    return {"model": None, "edits": [], "provider_errors": errors, "backups": {}}


def revert(record: dict) -> None:
    for path, text in (record or {}).get("backups", {}).items():
        Path(path).write_text(text)
