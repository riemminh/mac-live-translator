# Phase 07 — Memory & Debug UI, optional semantic retrieval
**Goal:** Manage memory and observe real performance without clutter.

Tasks:
- Implement Memory view per UI spec, async load/search/import/export/clear/edit, explicit persistent opt-in and provenance. Update RAM index and DB coherently; disable persistent reads/writes when opt-out. Preloaded immutable with override path.
- Implement Debug drawer real metrics, sample counts, last source, hit/rejection rate, P50/P95, queue/cancellation/errors, resources if measurable. Missing is dash; default closed. Settings model changes apply next run.
- Semantic embedding is OPTIONAL. Only benchmark if retrieval adds measurable safe hits vs exact/template/fuzzy and no significant CPU/GPU/RAM overhead. English-only source candidate embedding may be suitable; verify local model/runtime. Similarity is not equivalence, no auto-reuse without guard. No vector DB. If no evidence or benefit, mark semantic subtask skipped with rationale.

Gate checklist:
- [ ] Memory CRUD, import/export schema, provenance, opt-out, clear confirmation and concurrent lookup/reset tests.
- [ ] Debug values match raw runtime events and benchmark definitions, no fake values.
- [ ] UI default Focus uncluttered, settings apply safely, no cloud.
- [ ] Semantic optional: evidence and quality gate or documented SKIPPED.
- [ ] All tests/compile/diff, progress review.

Prompt: Finish memory/settings/debug UI without slowing live captions. Skip embeddings unless evidence warrants it.
