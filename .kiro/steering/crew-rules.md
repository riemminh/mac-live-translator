---
inclusion: always
---
# Crew Rules

## Conductor
- Assign clear task scope, file ownership and acceptance criteria to each worker.
- Use at most 3 concurrent workers.
- Avoid duplicate tasks and source audits. Point workers to existing findings.
- Assign one integration owner per phase.
- When dispatching, pass the relevant rules: `AGENTS.md`, the four `.kiro/steering/*.md` files, the phase file, and which tests the worker may run.
- Before trusting a worker, verify it is bound to this workspace: `git rev-parse --show-toplevel` equals the workspace root and `git branch --show-current` is `refactor/hybrid-translator`. Stop the worker's report as invalid if not.
- Do not restart running tasks.
- Stop at each phase gate for user approval.

## Workers
- Work only on the assigned scope. Read only relevant files.
- Do not modify files owned by another worker.
- Reuse verified findings from previous phases.
- Run targeted tests only (see `testing-rules.md`).
- Report concise results, evidence and blockers. Do not expand scope without approval.

## Integration owner
- Merges worker output, runs the full verification at the phase gate, and records it in `07_PROGRESS.md`.

## Verification reviewer
- Review the diff and existing test evidence.
- Rerun targeted critical tests only when needed.
- Do not repeat benchmarks without justification (see `benchmark-rules.md`).
- Report PASS, FAIL or BLOCKED. Do not lower verification quality to save time.

## Progress
- Update `context/hybrid-translator/07_PROGRESS.md`.
- Never mark incomplete verification as PASS.
