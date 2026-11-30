# Phase 04 — Curated templates + preloaded memory
**Goal:** Fast safe reuse of recurring speech.

Tasks:
- Versioned local JSON domain data: daily conversation, interview practice, workplace, software development. Curate small representative pairs, validate schema/provenance, keep held-out separate. No auto-learning templates from arbitrary text.
- Strict anchored typed templates with number/date/time/unit slots. Preserve slot values, context and grammar; reject ambiguity, extra words or altered polarity. Integrate exact → template → LLM short-circuit.
- Add Settings domain switches; invalidate applicable cache namespace when templates/glossary change; update hit counts and source tier events.

Gate checklist:
- [ ] Slot roundtrip, punctuation, decimal, timezone, AM/PM, ambiguous date, negation, extra-token tests.
- [ ] Preloaded enabled/disabled, duplicate and provenance tests; curated/user verified not overwritten.
- [ ] Correct fallbacks on unsafe input; no held-out answers in preloaded dataset.
- [ ] Actual lookup P50/P95 hit/miss, quality, LLM reduction vs phase 02 (or blocked).
- [ ] All tests/compile/diff, progress review.

Prompt: Implement Phase 04 only. Prefer a few correct templates over a broad regex system. Every unsafe match must fall back.
