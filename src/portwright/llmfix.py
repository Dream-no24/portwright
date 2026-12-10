"""LLM fallback for errors no rule covers. Model-agnostic: any OpenAI-compatible chat endpoint.

PORTWRIGHT_LLM is a comma-separated provider chain, tried in order
(default "nvidia,openrouter,gemini,groq,kilo,gemini-lite"):
  nvidia      -> integrate.api.nvidia.com, NVIDIA_API_KEY
  openrouter  -> openrouter.ai/api/v1, OPENROUTER_API_KEY, nvidia/nemotron-3-ultra-550b-a55b:free
  gemini      -> Google AI Studio OpenAI-compatible endpoint, GEMINI_API_KEY (free tier)
  groq        -> api.groq.com, GROQ_API_KEY, openai/gpt-oss-120b (free tier)
  kilo        -> api.kilo.ai/api/gateway, optional KILO_API_KEY (free anonymous fallback)
  gemini-lite -> Google AI Studio OpenAI-compatible endpoint, GEMINI_API_KEY
  cloudflare  -> api.cloudflare.com/client/v4/accounts/<id>/ai/v1, CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN
  github      -> models.github.ai, GITHUB_TOKEN
  custom      -> PORTWRIGHT_LLM_URL / PORTWRIGHT_LLM_KEY / PORTWRIGHT_LLM_MODEL

Override a preset's primary model with PORTWRIGHT_MODEL_<NAME>, e.g.
PORTWRIGHT_MODEL_GROQ=llama-3.3-70b-versatile.
When a provider is missing credentials or returns 429/402/5xx/timeout/invalid JSON,
propose_and_apply immediately falls back through remaining models and providers in the chain.
The model only *proposes* edits; autoport keeps them only if the next build has fewer errors,
and the final port must still pass its tests on QNX.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from portwright import envcheck
from portwright.diagnostics import missing_objects_in_text, object_source_name

DEFAULT_CHAIN = "nvidia,openrouter,gemini,groq,kilo,gemini-lite"

PRESETS = {
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY", "z-ai/glm-5.3-flash"),
    "openrouter": (
        "https://openrouter.ai/api/v1",
        "OPENROUTER_API_KEY",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
    ),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-3.6-flash"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b"),
    "kilo": ("https://api.kilo.ai/api/gateway", "KILO_API_KEY", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    "github": ("https://models.github.ai/inference", "GITHUB_TOKEN", "openai/gpt-4.1-mini"),
    "gemini-lite": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-3.5-flash"),
    "cloudflare": (
        "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
        "CLOUDFLARE_API_TOKEN",
        "@cf/zai-org/glm-5.3",
    ),
}

FALLBACK_MODELS: dict[str, tuple[str, ...]] = {
    "nvidia": (
        "z-ai/glm-5.3-flash",
        "nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
    ),
    "openrouter": (
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "nvidia/nemotron-3.5-lightning:free",
        "meta/muse-ember-1.1:free",
    ),
    "gemini": (
        "gemini-3.6-flash",
        "gemini-3.8-flash",
        "gemini-2.5-flash",
    ),
    "gemini-lite": (
        "gemini-3.5-flash",
        "gemini-2.5-flash",
    ),
    "groq": (
        "openai/gpt-oss-120b",
        "llama-3.3-70b-versatile",
    ),
    "kilo": (
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "nvidia/nemotron-3.5-super-vl:free",
    ),
    "github": (
        "openai/gpt-4.1-mini",
    ),
    "cloudflare": (
        "@cf/zai-org/glm-5.3",
        "@cf/openai/gpt-oss-120b",
        "@cf/deepseek-ai/deepseek-v4.1-flash-1017",
    ),
}

_SKIP_DIRS = {".git", "build", "_deps", "third_party", "thirdparty", "vendor", "external"}
_FILE_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])"
    r"([A-Za-z0-9_./-]+\.(?:c|cc|cpp|cxx|h|hh|hpp|hxx|ipp|inl|cmake|txt|build|ac|am|mk))"
    r"(?::(\d+))?",
    re.I,
)
_IDENT_TOKEN_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{3,}\b")
_KEYWORD_STOPWORDS = {
    "error", "fatal", "warning", "note", "undefined", "reference", "declared", "undeclared",
    "first", "function", "scope", "file", "directory", "such", "from", "with", "following",
    "variables", "used", "this", "project", "they", "make", "sure", "tested", "correctly",
    "cmake", "files", "ninja", "target", "failed", "code", "have", "type", "redefinition",
    "conflicting", "types", "struct", "mean", "previous", "declaration", "build", "stopped",
}

SYSTEM = (
    "You are porting a Linux C/C++ project to QNX Neutrino 8.0 (QNX SDP 8.0, qcc/q++ = GCC front end + LLVM libc++ std::__2, "
    "x86_64/aarch64le, ELF, POSIX). Known QNX facts: BSD sockets need -lsocket; no <execinfo.h>, no epoll, no prctl; "
    "<link.h> is <sys/link.h>, <elf.h> is <sys/elf.h>; /proc/self/exe does not exist (use /proc/self/exefile, a text file); "
    "/proc/self/maps does not exist (use /proc/self/pmap CSV); strict -std modes hide POSIX unless _QNX_SOURCE is defined; "
    "<unwind.h> needs _GNU_SOURCE. Make the smallest change that compiles on QNX and keeps Linux behaviour unchanged: "
    "guard QNX code with `#if defined(__QNX__)` (or CMAKE_SYSTEM_NAME STREQUAL \"QNX\" in CMake). "
    "Separate environment failures from porting failures: if a find_package/find_path/find_library step or a Find<Dep>.cmake "
    "module fails because an external third-party dependency is not installed (and not vendored in the tree), do NOT port the "
    "dependency and do NOT keep editing its Find-module hints; instead disable the dependent feature behind its existing CMake "
    "option for QNX, or vendor the dependency, or report the port as blocked. If the project's own platform switch refuses the "
    "platform (e.g. a FATAL_ERROR in its platform dispatch), add a guarded branch for the QNX system instead of hunting for a "
    "missing dependency. "
    "Answer with JSON only."
)

FORMAT = (
    'Return JSON: {"diagnosis": "<one paragraph root cause>", '
    '"edits": [{"file": "<path relative to project root>", "find": "<exact existing text, unique in the file>", '
    '"replace": "<new text>"}], '
    '"rule": {"id": "qnx-<short-kebab-id>", "regex": "<python regex matching the compiler error>", '
    '"explanation": "<why this differs on QNX>", "fix_recipe": "<how to fix in general>"}}'
)


class _MissingCredentialsError(RuntimeError):
    """Raised when a provider has incomplete or missing credentials."""


def _provider_models(provider: str) -> list[str]:
    if provider == "custom":
        return [os.environ["PORTWRIGHT_LLM_MODEL"]]
    if provider not in PRESETS:
        raise ValueError(f"Unknown LLM provider: {provider}")
    _, _, default_model = PRESETS[provider]
    env_name = f"PORTWRIGHT_MODEL_{provider.upper().replace('-', '_')}"
    override = os.environ.get(env_name, "").strip()
    candidates = ([override] if override else []) + [default_model, *FALLBACK_MODELS.get(provider, ())]
    deduped: list[str] = []
    for m in candidates:
        if m and m not in deduped:
            deduped.append(m)
    return deduped


def _resolve_endpoint(provider: str, model_override: str | None = None) -> tuple[str, str, str]:
    if provider == "custom":
        url = os.environ.get("PORTWRIGHT_LLM_URL", "").strip()
        model = model_override or os.environ.get("PORTWRIGHT_LLM_MODEL", "").strip()
        if not url or not model:
            raise _MissingCredentialsError("PORTWRIGHT_LLM_URL or PORTWRIGHT_LLM_MODEL not set")
        return url, os.environ.get("PORTWRIGHT_LLM_KEY", ""), model

    if provider not in PRESETS:
        raise ValueError(f"Unknown LLM provider: {provider}")

    url_tpl, key_env, default_model = PRESETS[provider]
    key = os.environ.get(key_env, "").strip()
    if not key and provider != "kilo":
        raise _MissingCredentialsError(f"{key_env} not set")

    if provider == "cloudflare":
        account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        if not account_id:
            raise _MissingCredentialsError("CLOUDFLARE_ACCOUNT_ID not set")
        url = url_tpl.format(account_id=account_id)
    else:
        url = url_tpl

    env_name = f"PORTWRIGHT_MODEL_{provider.upper().replace('-', '_')}"
    model = model_override or os.environ.get(env_name, "").strip() or default_model
    return url, key, model


def _chat(provider: str, messages: list[dict], model: str | None = None) -> tuple[str, str]:
    url, key, chosen_model = _resolve_endpoint(provider, model_override=model)
    body = json.dumps({"model": chosen_model, "messages": messages, "temperature": 0.1}).encode()
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "portwright/0.1 (+https://github.com/Dream-no24/portwright)",
    }
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=body, headers=headers)
    timeout = int(os.environ.get("PORTWRIGHT_LLM_TIMEOUT", "120"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode(errors="replace").strip()[:160]
        except Exception:
            pass
        suffix = f" ({detail})" if detail else ""
        raise urllib.error.HTTPError(
            exc.url, exc.code, f"{exc.reason}{suffix}", exc.headers, None
        ) from exc
    return data["choices"][0]["message"]["content"], f"{provider}:{chosen_model}"


def _resolve_in_root(root: Path, ref: str) -> Path | None:
    if not ref:
        return None
    root_res = root.resolve()
    cand = Path(ref)
    if cand.is_absolute():
        try:
            rel = cand.resolve().relative_to(root_res)
            p = (root_res / rel).resolve()
            return p if p.is_file() else None
        except (ValueError, OSError):
            return None
    try:
        p = (root_res / cand).resolve()
        p.relative_to(root_res)
        if p.is_file():
            return p
    except (ValueError, OSError):
        pass
    name = cand.name
    if not name or name.endswith((".o", ".a", ".so")):
        return None
    for dirpath, dirnames, filenames in os.walk(root_res):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        if name in filenames:
            return Path(dirpath) / name
    return None


def _format_line_windows(lines: list[str], centers: list[int], radius: int = 35, include_head: int = 0) -> str:
    spans: list[tuple[int, int]] = []
    if include_head > 0 and lines:
        spans.append((0, min(len(lines), include_head)))
    for c in centers:
        ln = max(1, c)
        spans.append((max(0, ln - radius), min(len(lines), ln + radius)))
    if not spans:
        spans.append((0, min(len(lines), 120)))
    spans.sort()
    merged: list[tuple[int, int]] = []
    for lo, hi in spans:
        if merged and lo <= merged[-1][1] + 3:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    chunks: list[str] = []
    for idx, (lo, hi) in enumerate(merged):
        if idx > 0:
            chunks.append("...")
        chunks.extend(f"{i + 1:5d}| {lines[i]}" for i in range(lo, hi))
    return "\n".join(chunks)


def _extract_keywords(diags) -> list[str]:
    kws: list[str] = []
    seen: set[str] = set()
    for d in diags:
        blob = f"{d.message or ''} {d.raw or ''}"
        for tok in _IDENT_TOKEN_RE.findall(blob):
            low = tok.lower()
            if low in _KEYWORD_STOPWORDS or low.startswith("home") or len(tok) > 48:
                continue
            if tok not in seen:
                seen.add(tok)
                kws.append(tok)
    return kws[:20]


def _cmake_excerpt(path: Path, keywords: list[str], head_lines: int = 200) -> str:
    lines = path.read_text(errors="replace").split("\n")
    if len(lines) <= head_lines:
        return "\n".join(f"{i + 1:5d}| {lines[i]}" for i in range(len(lines)))
    centers = [1]
    kw_lower = [k.lower() for k in keywords]
    for i, line in enumerate(lines):
        low = line.lower()
        if i >= head_lines and any(k in low for k in kw_lower):
            centers.append(i + 1)
            if len(centers) >= 6:
                break
    return _format_line_windows(lines, centers[1:], radius=15, include_head=head_lines)


def _context(root: Path, diags, max_files: int = 5, radius: int = 38) -> tuple[str, set[Path]]:
    root_res = root.resolve()
    by_file: dict[Path, list] = {}
    unlocated = []
    for d in diags:
        resolved = _resolve_in_root(root_res, d.file or "")
        if resolved is not None:
            by_file.setdefault(resolved, []).append(d)
        else:
            unlocated.append(d)

    parts: list[str] = []
    included_paths: set[Path] = set()

    for p, ds in list(by_file.items())[:max_files]:
        included_paths.add(p)
        rel = p.relative_to(root_res)
        lines = p.read_text(errors="replace").split("\n")
        centers = sorted({max(1, d.line or 1) for d in ds})[:4]
        msgs = "\n".join(sorted({f"  line {d.line or '?'}: {d.message}" for d in ds})[:10])
        head_n = 25 if len(lines) > 40 else 0
        snippet = _format_line_windows(lines, centers, radius=radius, include_head=head_n)
        parts.append(f"### {rel}\nerrors:\n{msgs}\n```\n{snippet}\n```")

    if unlocated:
        ul_lines: list[str] = []
        seen_ul: set[str] = set()
        for d in unlocated[:12]:
            loc = f"{d.file}:{d.line}" if d.file else (d.tool or "build")
            entry = f"- [{d.tool}] {loc}: {d.message}"
            if entry not in seen_ul:
                seen_ul.add(entry)
                ul_lines.append(entry)
            if d.raw and d.raw.strip() != d.message.strip():
                raw_tail = "\n".join("  " + ln for ln in d.raw.splitlines()[:8])
                if raw_tail not in seen_ul:
                    seen_ul.add(raw_tail)
                    ul_lines.append(raw_tail)
        parts.append("### Unlocated / External Diagnostics\n" + "\n".join(ul_lines))

    # Include files explicitly mentioned inside error messages/raw output (e.g. libcompat.h, cmake/Find<Dep>.cmake)
    mentioned_added = 0
    for d in diags:
        blob = f"{d.message or ''}\n{d.raw or ''}"
        for m in _FILE_REF_RE.finditer(blob):
            if mentioned_added >= 3:
                break
            ref_path = _resolve_in_root(root_res, m.group(1))
            if ref_path is None or ref_path in included_paths:
                continue
            included_paths.add(ref_path)
            mentioned_added += 1
            rel = ref_path.relative_to(root_res)
            lines = ref_path.read_text(errors="replace").split("\n")
            ln = int(m.group(2)) if m.group(2) else 1
            snippet = _format_line_windows(lines, [ln], radius=radius, include_head=30 if len(lines) > 40 else 0)
            parts.append(f"### {rel} (mentioned in diagnostics)\n```\n{snippet}\n```")

    return "\n\n".join(parts), included_paths


_CMAKE_INCLUDE_RE = re.compile(r"^\s*include\s*\(\s*([^\s)]+)", re.M | re.I)
_CMAKE_FIND_PACKAGE_RE = re.compile(r"^\s*find_package\s*\(\s*([A-Za-z][\w-]*)", re.M | re.I)


def _resolve_cmake_ref(root: Path, ref: str, module_dirs: set[str]) -> list[Path]:
    """Resolve one CMake include()/find_package() reference to real files.

    References may contain variables that cannot be evaluated statically, so
    matching falls back to the file basename inside the project tree.
    """
    root_res = root.resolve()
    base = ref.strip().strip('"\'')
    if not base:
        return []
    name = base.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    if not name or "$<" in base:
        return []
    candidates = [name]
    if not name.endswith(".cmake"):
        candidates.append(f"{name}.cmake")
    found: list[Path] = []
    seen_names = set(candidates)
    for dirpath, dirnames, filenames in os.walk(root_res):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        for fn in filenames:
            if fn in seen_names and fn.endswith(".cmake"):
                p = Path(dirpath) / fn
                found.append(p)
    if not found and not name.endswith(".cmake"):
        for md in module_dirs:
            for cand in (md / f"Find{name}.cmake", root / "cmake" / f"Find{name}.cmake"):
                try:
                    cand = cand.resolve()
                    cand.relative_to(root_res)
                except (ValueError, OSError):
                    continue
                if cand.is_file():
                    found.append(cand)
    return found[:2]


# Upper bound on collected sub-CMake files. Real include()-split projects chain
# many includes (one upstream project's CMakeLists.txt alone pulls in 7 .cmake
# files, with the load-bearing Build.cmake as the 4th include), so the cap must
# cover the whole reachable list, not just the first few.
_MAX_CMAKE_REFS = 8


def _cmake_referenced_files(
    root: Path, start_paths: set[Path], keywords: list[str] | None = None, depth: int = 2
) -> list[Path]:
    """Collect sub-CMake files reachable via include()/find_package(), best-first.

    include()-split projects hide their configure-time logic (options,
    find_library calls) in sub-CMake files; a top-level-only context misses
    them entirely. Files whose text matches the diagnostics keywords are
    ordered first (BFS order as the tiebreaker) so the cap never drops the
    file that actually holds the fix.
    """
    root_res = root.resolve()
    module_dirs: set[str] = set()
    for sp in list(start_paths)[:6]:
        try:
            text = sp.read_text(errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"set\s*\(\s*CMAKE_MODULE_PATH([^\))]*)\)", text, re.I):
            for tok in re.findall(r"[\w.${}/-]+", m.group(1)):
                if "${" in tok or tok.startswith(("'", '"')):
                    continue
                cand = (sp.parent / tok).resolve()
                try:
                    cand.relative_to(root_res)
                except (ValueError, OSError):
                    continue
                if cand.is_dir():
                    module_dirs.add(cand)

    visited: list[Path] = []
    seen: set[Path] = set(start_paths)
    frontier = [p for p in start_paths if p.suffix in (".txt", ".cmake") and p.is_file()]
    for _ in range(depth):
        nxt: list[Path] = []
        for sp in frontier:
            try:
                text = sp.read_text(errors="replace")
            except OSError:
                continue
            refs: list[str] = [m.group(1) for m in _CMAKE_INCLUDE_RE.finditer(text)]
            refs += [f"Find{m.group(1)}.cmake" for m in _CMAKE_FIND_PACKAGE_RE.finditer(text)]
            for ref in refs:
                for rp in _resolve_cmake_ref(root, ref, module_dirs):
                    if rp in seen:
                        continue
                    seen.add(rp)
                    visited.append(rp)
                    nxt.append(rp)
        frontier = nxt
        if not frontier:
            break
    if keywords and visited:
        kw_lower = [k.lower() for k in keywords if k]
        if kw_lower:
            def _kw_hits(p: Path) -> int:
                try:
                    text = p.read_text(errors="replace").lower()
                except OSError:
                    return 0
                return sum(text.count(k) for k in kw_lower)
            order = {p: i for i, p in enumerate(visited)}
            visited.sort(key=lambda p: (-_kw_hits(p), order[p]))
    return visited[:_MAX_CMAKE_REFS]


def _parse(text: str) -> dict:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.S | re.I)
    if fence:
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            pass
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", cleaned):
        try:
            obj, _ = decoder.raw_decode(cleaned, m.start())
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    raise ValueError("no JSON in model answer")


def _configure_log_excerpt(root: Path) -> str:
    cfg = root / "build-configure.log"
    if not cfg.is_file():
        return ""
    lines = cfg.read_text(errors="replace").splitlines()
    hits = [i for i, ln in enumerate(lines) if re.search(r"(CMake Error|NOTFOUND|Could NOT find|Configuring incomplete)", ln)]
    if not hits:
        tail = [ln for ln in lines[-30:] if ln.strip()]
        return "\n".join(tail)
    lo = max(0, hits[0] - 3)
    hi = min(len(lines), hits[-1] + 15)
    return "\n".join(lines[lo:hi][:50])


def _notfound_var_bases(notfound_vars: tuple[str, ...]) -> list[str]:
    bases: list[str] = []
    for var in notfound_vars:
        stem = var
        for suffix in ("_INCLUDE_DIRS", "_INCLUDE_DIR", "_INCLUDE", "_LIBRARIES", "_LIBRARY", "_LIB", "_EXE"):
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                break
        if stem and stem not in bases:
            bases.append(stem)
    return bases


def _archive_missing_section(diags) -> str | None:
    missing: list[str] = []
    for d in diags:
        for obj in missing_objects_in_text(f"{d.message or ''}\n{d.raw or ''}"):
            if obj not in missing:
                missing.append(obj)
    if not missing:
        return None
    lines = ["### Archive step failed on never-produced objects"]
    for obj in missing:
        src = object_source_name(obj)
        lines.append(f"- {obj}" + (f"  (source: {src})" if src else ""))
    lines.append(
        "NOTE: the archive step failed because these objects were never built. If no compiler"
        " error for these sources appears above, they were never scheduled for compilation"
        " (excluded by a build option or missing from the build graph); find why the source is"
        " absent from the build instead of fixing the archive command."
    )
    return "\n".join(lines)


def _forced_cmake_ref_section(root: Path, rel: str, line: int | None, center_terms: list[str]) -> str | None:
    rp = _resolve_in_root(root, rel)
    if rp is None:
        return None
    lines = rp.read_text(errors="replace").split("\n")
    low_terms = [t.lower() for t in center_terms if t]
    centers: list[int] = []
    if line:
        centers.append(max(1, line))
    if low_terms:
        centers.extend(
            i + 1
            for i, ln in enumerate(lines)
            if any(t in ln.lower() for t in low_terms)
            and re.search(r"\b(?:option|find_path|find_library|find_package|set)\s*\(", ln, re.I)
        )
    if not centers:
        centers = [1]
    seen_centers: list[int] = []
    for c in centers:
        if c not in seen_centers:
            seen_centers.append(c)
    snippet = _format_line_windows(lines, seen_centers[:3], radius=18, include_head=20 if len(lines) > 30 else 0)
    at = f", line {line}" if line else ""
    return f"### {rp.relative_to(root.resolve())} (NOTFOUND detection logic{at})\n```\n{snippet}\n```"


def _append_build_context(
    root: Path,
    diags,
    ctx: str,
    nfiles: int,
    link_only: bool,
    already_included: set[Path] | None = None,
    verdict: envcheck.DependencyVerdict | None = None,
) -> str:
    keywords = _extract_keywords(diags)
    notfound_bases = _notfound_var_bases(verdict.notfound_vars) if verdict else []
    keywords = keywords + [v for v in (verdict.notfound_vars if verdict else ()) if v not in keywords]
    has_build_diag = any(d.tool in ("cmake", "ninja", "linker", "make", "configure", "build") for d in diags)
    has_external_diag = any(_resolve_in_root(root, d.file or "") is None for d in diags)

    if not (nfiles >= 2 or link_only or has_build_diag or has_external_diag):
        return ctx

    for bf in ("CMakeLists.txt", "meson.build", "configure.ac", "Makefile"):
        bp = root / bf
        if bp.exists():
            excerpt = _cmake_excerpt(bp, keywords, head_lines=200)
            ctx += f"\n\n### {bf} (excerpt)\n```\n{excerpt}\n```"
            break

    cmake_dir = root / "cmake"
    if cmake_dir.is_dir() and keywords:
        kw_lower = [k.lower() for k in keywords]
        added_cmake = 0
        for cf in sorted(cmake_dir.rglob("*.cmake")):
            if added_cmake >= 2:
                break
            text_cf = cf.read_text(errors="replace")
            low_cf = text_cf.lower()
            if any(k in low_cf for k in kw_lower):
                lines = text_cf.split("\n")
                centers = [i + 1 for i, ln in enumerate(lines) if any(k in ln.lower() for k in kw_lower)][:3]
                snippet = _format_line_windows(lines, centers, radius=18, include_head=20 if len(lines) > 30 else 0)
                ctx += f"\n\n### {cf.relative_to(root)}\n```\n{snippet}\n```"
                added_cmake += 1

    if has_build_diag:
        cfg_excerpt = _configure_log_excerpt(root)
        if cfg_excerpt:
            ctx += f"\n\n### build-configure.log (around errors)\n```\n{cfg_excerpt}\n```"

    cmake_start = {root / bf for bf in ("CMakeLists.txt", "meson.build", "configure.ac", "Makefile") if (root / bf).exists()}
    cmake_start |= (already_included or set())
    already_included = set(already_included or set())
    for rp in _cmake_referenced_files(root, cmake_start, keywords=keywords):
        if rp in already_included:
            continue
        already_included.add(rp)
        rel = rp.relative_to(root.resolve())
        lines = rp.read_text(errors="replace").split("\n")
        kw_lower = [k.lower() for k in keywords]
        kw_centers = [i + 1 for i, ln in enumerate(lines) if any(k in ln.lower() for k in kw_lower)] if keywords else []
        if not kw_centers:
            kw_centers = [1]
        snippet = _format_line_windows(lines, kw_centers[:3], radius=18, include_head=20 if len(lines) > 30 else 0)
        ctx += f"\n\n### {rel} (referenced via include()/find_package())\n```\n{snippet}\n```"

    if verdict is not None and verdict.notfound_vars and verdict.cmake_refs:
        center_terms = list(verdict.notfound_vars) + notfound_bases
        for ref, ref_line in verdict.cmake_refs:
            section = _forced_cmake_ref_section(root, ref, ref_line, center_terms)
            if section is None:
                continue
            ctx += f"\n\n{section}"

    archive_section = _archive_missing_section(diags)
    if archive_section:
        ctx += f"\n\n{archive_section}"

    if nfiles >= 3 or link_only or has_external_diag:
        ctx += (
            f"\n\nNOTE: {len(diags)} errors across {nfiles} in-tree file(s) may share a root cause. "
            "Prefer ONE build-wide fix in the build file above (guarded for QNX, placed AFTER project(...), "
            "never inside project(...)) over per-file edits, unless the error is local to a specific header/source."
        )
    return ctx


def _build_chain() -> list[str]:
    env_val = os.environ.get("PORTWRIGHT_LLM", "").strip()
    raw = env_val or DEFAULT_CHAIN
    chain = [p.strip() for p in raw.split(",") if p.strip()]
    if not env_val:
        if (
            os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
            and os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
            and "cloudflare" not in chain
        ):
            chain.append("cloudflare")
    return chain


def propose_and_apply(root: Path, diags, history: list[str] | None = None) -> dict | None:
    """Ask the provider chain for a fix and apply its edits. Returns a record (with file backups for revert) or None."""
    chain = _build_chain()
    verdict = envcheck.classify_failure(diags, root)
    ctx, included = _context(root, diags)
    nfiles = len({p for d in diags if d.file and (p := _resolve_in_root(root, d.file)) is not None})
    link_only = not ctx
    if link_only:
        ctx = "### Linker / Build errors (no source location)\n" + "\n".join(sorted({d.message for d in diags})[:20])
    ctx = _append_build_context(root, diags, ctx, nfiles, link_only, included, verdict=verdict)

    user = f"Unresolved QNX 8.0 build errors and the surrounding code:\n\n{ctx}\n\n"
    verdict_hint = verdict.hint()
    if verdict_hint:
        classification = f"Failure classification: {verdict.category}"
        if verdict.missing:
            classification += f" (suspected missing: {', '.join(verdict.missing)})"
        user += f"{classification}. {verdict_hint}\n\n"
    if history:
        user += "Earlier attempts that did NOT reduce the errors (do not repeat them):\n" + "\n".join(history) + "\n\n"
    user += FORMAT
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]

    errors: list[str] = []
    for prov in chain:
        try:
            models = _provider_models(prov)
        except Exception as e:
            errors.append(f"{prov}: {str(e)[:120]}")
            continue

        for candidate_model in models:
            try:
                text, used_model = _chat(prov, messages, model=candidate_model)
                ans = _parse(text)
            except _MissingCredentialsError as e:
                errors.append(f"{prov}: {str(e)[:120]}")
                break  # missing API key / account ID -> immediately skip to next provider
            except urllib.error.HTTPError as e:
                errors.append(f"{prov}:{candidate_model}: HTTP Error {e.code}: {str(e.reason)[:100]}")
                if e.code in (401, 403):
                    break  # auth error applies to all models of this provider
                continue  # 429 / 402 / 404 / 5xx -> try next fallback model or next provider
            except Exception as e:  # timeout / network / bad JSON -> try next model or next provider
                errors.append(f"{prov}:{candidate_model}: {str(e)[:120]}")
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
                return {
                    "model": used_model,
                    "diagnosis": ans.get("diagnosis", ""),
                    "edits": applied,
                    "rule": ans.get("rule"),
                    "backups": backups,
                    "provider_errors": errors,
                }
            errors.append(f"{prov}:{candidate_model}: no applicable edits")
    return {"model": None, "edits": [], "provider_errors": errors, "backups": {}}


def revert(record: dict) -> None:
    for path, text in (record or {}).get("backups", {}).items():
        Path(path).write_text(text)
