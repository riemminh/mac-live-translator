---
inclusion: always
---
# Testing Rules

Exact verification commands live in `AGENTS.md`. This file defines who runs what, and when.

- Workers run targeted tests only (the test files for modules they changed), plus `git diff --check`.
- Do not run the full suite after every small change.
- One integration owner per phase runs the full suite, `uv sync --locked`, compileall and `git diff --check` at the phase gate.
- Review existing test evidence (`07_PROGRESS.md`, worker reports) before rerunning tests.
- Never skip critical regression tests (audio/ASR, stale revision, cancellation, privacy).
- Mock Whisper, Ollama and audio hardware in unit tests. No real inference in unit tests.
- Report actual commands, results and failures. Never fabricate results.
- Exclude `.venv` from compileall and source scans. Use the explicit path list from `AGENTS.md`.
