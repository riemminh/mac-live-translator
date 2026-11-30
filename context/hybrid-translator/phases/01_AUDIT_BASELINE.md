# Phase 01 — Audit & baseline
**Goal:** Establish real state, no feature rewrite yet.

Tasks:
- Inspect git status/HEAD, all packages/import graph, runtime entrypoints, config, AGENTS and docs. Record actual source evidence for review assumptions, flag discrepancies in 01_REVIEW.
- Preserve baseline commit and uv.lock; record arm64/Python/OS/RAM/installed model list without secrets. Confirm actual device routing (physical output vs system Multi-Output). Check `uv sync --locked`, `uv run --locked python main.py --list-devices` on Mac.
- Implement benchmark runner and fixture plan from 05_BENCHMARK; instrument noninvasively or separate worktree. Collect baseline cold/warm text and realtime audio (same corpus for later); log event counts, P50/P95 and quality. Capture known bugs as regression cases, not fabricated results.
- Decide explicit scope for legacy CLI; default preserve. Confirm cloud removal target, no new cloud requests.

Gate checklist:
- [ ] Audit tree/imports and actual source, list P0/P1/P2 with file:line.
- [ ] Baseline reproducible command + config + raw metrics or BLOCKED-HARDWARE.
- [ ] Existing app run/CLI smoke on Mac or NOT RUN stated.
- [ ] New runner unit tests/compileall/diff check pass.
- [ ] No changes to working translation behavior except measured instrumentation.
- [ ] Update progress; stop for review.

Prompt: Read context and implement Phase 01 only. Establish a reproducible baseline, don't optimize until measured. Report blockers instead of guessing.
