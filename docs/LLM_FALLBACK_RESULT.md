# LLM fallback — ablation on libzmq (2026-11-29)

Setup: libzmq @ 4649337, the two rules learned from libzmq disabled (`PORTWRIGHT_DISABLE_RULES=qnx-feature-test-macros,qnx-probe-feature-macros`),
so no rule matches the 134 errors. Provider chain `gemini,groq,gemini-lite` (free tiers; any OpenAI-compatible endpoint can be swapped in).
An LLM edit is kept only if the next QNX build has fewer errors; otherwise it is reverted and the model is told it failed.

| Run | Prompt | Result |
|---|---|---|
| libzmq-llm (v1) | error context only | 8 iterations, 134 → 132 errors, not built. Models found the right cause (_QNX_SOURCE) but applied it per file, which cannot work once a system header was already included. 1 of 4 proposals accepted, 3 reverted. |
| libzmq-llm2 (v2) | + build file and "prefer one build-wide fix" | **built in 3 iterations**: gemini-3.6-flash added `-D_QNX_SOURCE` in CMakeLists (134 → 1), gpt-oss-120b (Groq; Gemini returned 503) guarded the duplicate `strlcpy` (1 → 0). 2 files, +6 lines. |

Tests on QEMU for the v2 build: 106 pass, 9 skipped (exit 77), 3 fail (test_reconnect_ivl and test_system as in the rule-based build,
plus test_hwm_pubsub — not seen in the rule-based run; not yet investigated, could be timing under TCG emulation).

Both accepted fixes were written to `rules/learned.yaml` with `verified: false` and `source: llm`, ready for review.
Compared with the rule-based fix: same root cause; the LLM chose to skip libzmq's own strlcpy on QNX instead of fixing the configure probe.
