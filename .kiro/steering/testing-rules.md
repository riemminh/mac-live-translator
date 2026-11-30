---
inclusion: always
---
# Testing Rules

Exact verification commands live in `AGENTS.md`. This file defines what to test, who runs what, and when.

## Principles

- Simple → Correct → Maintainable.
- Risk-based: prefer meaningful tests over high test counts. Do not chase coverage percentages.
- Prioritize implementation over increasing test count.
- Reuse existing tests whenever possible. Extend an existing test before adding a new file.

## Required tests

Add tests only for:

- Critical business logic and new business logic.
- Translation and cache correctness.
- Data integrity and privacy (no transcript or audio on disk by default).
- Cancellation, stale revision and concurrency.
- Audio/ASR regressions.
- Regression tests for critical bugs (one test per fixed bug).

## Avoid

- Tests for trivial getters and setters.
- Tests for simple UI styling and layout.
- Duplicate tests for the same behavior.
- Testing implementation details.
- Excessive mocking and test abstractions. Stub only Whisper, Ollama and audio hardware.
- Rewriting or refactoring working tests without justification.

## Execution

- Implement the feature first, then test the risky behavior.
- Workers run targeted tests only (the test files for modules they changed), plus `git diff --check`.
- Do not run the full suite after every small change.
- One integration owner per phase runs the full suite, `uv sync --locked`, compileall and `git diff --check` at the phase gate.
- Review existing test evidence (`07_PROGRESS.md`, worker reports) before rerunning tests. Reviewers reuse valid evidence.
- Never skip critical regression tests (audio/ASR, stale revision, cancellation, privacy).
- Never remove or weaken a valid test, and never reduce acceptance criteria, just to pass.
- No real inference in unit tests. Tests must not need Ollama, Whisper or audio hardware.
- Report actual commands, results and failures. Never fabricate results.
- Exclude `.venv` from compileall and source scans. Use the explicit path list from `AGENTS.md`.
- Stop testing when acceptance criteria are met.
