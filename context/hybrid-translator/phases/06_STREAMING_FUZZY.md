# Phase 06 — Streaming optimization + optional fuzzy lookup
**Goal:** Reduce duplicate inference and lag without subtitle regressions.

Tasks:
- Use phase 01/02 measurements to tune stable interval, speculative candidate cooldown and queue scheduling one change at a time. Keep Whisper model unchanged unless separately benchmarked. Do not treat Config.chunk_seconds as effective ASR window without verifying code.
- Improve cancellation of stale work, dedup identical effective inputs, avoid draft when high priority waiting; prioritize final, prevent reconcile starvation/busy spin. Handle non-cancellable backend and bound backlog visibly; improve coverage and preserve short meaningful answers.
- If justified, add bounded RapidFuzz retrieval top-K from scoped candidates; guard requires proven equivalence. Similarity alone never reuse; curated alias only if safe. If no useful acceptance path, leave disabled/skip retrieval, not overengineer.

Gate checklist:
- [ ] Replay partial rewrite/negation, short yes/no, long continuous speech, queue overload, stale output and cancel tests.
- [ ] No loss of final coverage, no UI stale updates, no duplicate final commit; compare cancellation/wasted work and queue age.
- [ ] Fuzzy false acceptance zero on adversarial cases; ambiguous candidates miss; bounded search cost or explicitly skipped.
- [ ] Actual latency comparison before/after per single tuning; no invented speedups.
- [ ] Tests/compile/diff/progress review.

Prompt: Improve measured bottlenecks only. Fuzzy optional, candidate retrieval not translation. Correctness before fast draft.
