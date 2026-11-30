# Phase 02 — Safe lifecycle + exact translation memory
**Goal:** First useful engine; no fast model, template or fuzzy yet.

Tasks:
- Extend existing request/result events with generation, segment/revision/fragment identity and timestamps. Fix stale commit/cancellation fences, Stop/Start ownership, dedup, finalization once. Retain current inference/scheduler behavior except safety fixes; avoid low-job busy spin and ensure errors visible. Keep ASR algorithm unchanged.
- Add conservative normalization, bounded session exact dict and persistent SQLite opt-in, async write and RAM index. Use context/policy/model scope; separate fragments and full final. Only valid final persists. Add engine entrypoint that wraps existing Ollama; use all fragment/spec/reconcile paths consistently. LLM-only baseline available.
- JSON import/export with validation, privacy controls and explicit limits. If UI not yet ready, expose local service/tests, default persistent off. Do not send cloud requests.

Gate checklist:
- [ ] Exact hit avoids LLM; miss falls back; key collision/negation/ambiguous context tests.
- [ ] Session reset, persistence restart, opt-out, clear, malformed import, LRU/cap, user-verified precedence tests.
- [ ] Cancelled/stale draft never emits active UI or persists; race Stop/Start and final duplicate tests.
- [ ] Async DB failures visible, no blocking capture/UI; no writes by default.
- [ ] Baseline and hybrid exact benchmarks; repeated vs unseen separate, record actual or blocked.
- [ ] Full tests, compileall, diff check and progress review.

Prompt: Implement Phase 02 only. Keep exact-only hybrid + Ollama fallback; prioritize generation/revision safety over latency. Do not add embedding or models.
