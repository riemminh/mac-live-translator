# Phase 08 — Dependency-safe cleanup & final integration
**Goal:** Ship clean local-first app, not a mix of old/new systems.

Tasks:
- Review 04_CLEANUP, inspect current dependency graph. Remove cloud/context/knowledge/Copilot dead paths only after replacement verified. Retire stale wrappers/specs/docs, unused deps and lock entries. Keep CLI diagnostics and legacy voice unless explicitly retiring. Update AGENTS.md (new scope, tests required, ≤200 lines), README install/run/model/preload/privacy/rollback. No secrets or user data deletion.
- Run clean install and all unit/integration checks. Mac real 15-minute replay/meeting smoke, start/stop/restart, routing/error, Mini/Focus, model offline availability, memory opt-out and no external runtime requests. Run benchmark matrix same fixture/hardware; report actual results and remaining risks. Do not preload held-out corpus.
- Produce final report per 05_BENCHMARK + phase progress, file changes/deletions, known limitations, exact run commands, rollback. No main merge automatically.

Gate checklist:
- [ ] Each deletion justified with no active imports/references; CLI diagnostics work.
- [ ] pyproject/uv.lock consistent, compileall, full tests, git diff --check pass.
- [ ] No cloud API runtime/imports, no default persisted meeting content; user data preserved.
- [ ] Mac smoke and benchmark real results or BLOCKED-HARDWARE, no fabricated values.
- [ ] Quality/coverage not regressed; latency improvement only claimed if measured.
- [ ] README/AGENTS/context current; review all phases, report commit and rollback, await user before merge.

Prompt: Execute final cleanup and integration only after previous gates. Delete only confirmed dead paths. Report all benchmark limitations; do not merge main.
