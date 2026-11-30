# Instructions for Codex & Copilot Development

## Goal: Local Hybrid Translator

English → Vietnamese live translation, **local-only**, for 1-1 meetings on macOS Apple Silicon (M1 Pro 16 GB).

- Pipeline: BlackHole 2ch capture → MLX Whisper (local) → local translation (Ollama `translategemma:4b`).
- UI direction: Focus UI for 1-1 meetings. Correctness before latency.
- Later phases add exact memory, typed templates and fuzzy matching (guarded). Details per phase: `context/hybrid-translator/` (start at `00_START_HERE.md`; progress in `07_PROGRESS.md`).
- Work happens phase by phase. Do not start a phase before the user approves the previous one.
- The Meeting Copilot (`mac_live_translator/copilot`, `context_service`, `knowledge`, `meeting`, legacy CLI) is legacy. It is kept until Phase 08 cleanup. Do not extend it.

## Coding rules

- **Simple → Correct → Maintainable → Optimize when needed.**
- Each handwritten Python file must stay **≤ 200 physical lines**. Split by single responsibility.
- Python 3.12 only (`requires-python = ">=3.12,<3.13"`), managed with `uv` and `uv.lock`.
- Readable Python, explicit type annotations, dataclasses, minimal inheritance.
- Entrypoints: `ui.py` (PySide6 app), `main.py` (audio/model helpers, `--list-devices`).
- **Privacy**: no transcript or audio written to disk by default. The translation app never calls a cloud API. Benchmark raw output stays in git-ignored `benchmarks/out/` and is never deleted.
- **Metrics**: never fake or estimate. Anything not run is recorded as NOT RUN / BLOCKED with the reason.
- **Tests**: unit tests (pytest) are required for new functionality and the benchmark runner. Tests must not need Ollama, Whisper or audio hardware (stub them).
- Do not claim hardware runs unless actually executed on macOS.
- Read the relevant source before editing. Reuse existing logic and verified findings in `context/hybrid-translator/07_PROGRESS.md` to avoid duplicate audits.
- Avoid unnecessary abstractions. Preserve working audio and ASR behavior.
- Stay within the approved phase. Review dependencies using `context/hybrid-translator/04_CLEANUP.md` before removing legacy code.

## Agent coordination

### Conductor

- Assign each worker a clear scope, file ownership and acceptance criteria. Use at most three concurrent workers and assign one integration owner per phase.
- Avoid duplicate tasks and source audits. Direct workers to existing findings.
- Give each worker the applicable instructions from this file, the current phase document and the tests they may run.
- Have each worker report `git rev-parse --show-toplevel` and `git branch --show-current`. Accept work only when the root matches the assigned workspace and the branch is `refactor/hybrid-translator`. Stop work and treat the report as invalid on a mismatch.
- Keep running tasks in place. Stop at each phase gate for user approval.

### Workers

- Read relevant files, stay within the assigned scope and edit only owned files. Get approval before expanding scope.
- Reuse verified findings from earlier phases. Run targeted tests for changed modules and `git diff --check`.
- Report results, evidence and blockers concisely.

### Integration owner and verification reviewer

- The integration owner merges worker output, runs the full phase gate and records the results in `context/hybrid-translator/07_PROGRESS.md`.
- The reviewer inspects the diff and existing evidence and reruns targeted critical tests only when needed. Apply the benchmark reuse rules below.
- Report `PASS`, `FAIL` or `BLOCKED`. Keep verification quality and acceptance criteria intact and mark `PASS` only after completing the required checks.

## Testing rules

- Prioritize implementation, then test risky behavior. Prefer meaningful coverage of risk over test counts or coverage percentages. Extend existing tests before creating new files.
- Cover new and critical business logic, translation and cache correctness, data integrity and privacy, cancellation, stale revisions, concurrency, and audio/ASR regressions. Add one regression test per critical bug fixed.
- Skip tests for trivial accessors, simple UI styling or layout, duplicate behavior, and implementation details. Keep test abstractions minimal and retain working tests unless there is a concrete reason to rewrite them.
- Stub only Whisper, Ollama and audio hardware. Unit tests use no real inference and require none of those dependencies.
- Review existing evidence in `07_PROGRESS.md` and worker reports before rerunning tests. Reuse valid evidence and reserve the full suite for the phase gate or final solo verification.
- Always cover critical regressions for audio/ASR, stale revisions, cancellation and privacy. Keep valid tests and acceptance criteria intact when addressing failures.
- Report the actual commands, results and failures. Exclude `.venv` from source scans and compilation. Stop testing once acceptance criteria are met.

## Verification commands

Full gate (integration owner, at each phase gate; a solo agent runs it before finishing):

```bash
uv sync --locked
uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py \
  claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py
uv run --locked python -m pytest -q
git diff --check
```

Workers run only targeted tests (`uv run --locked python -m pytest -q tests/<file>`) plus `git diff --check`.
Do not run `compileall .`: it walks `.venv` and fails on PySide6 templates.

## Benchmark rules

Use the metric definitions, benchmark matrix and gate template in `context/hybrid-translator/05_BENCHMARK.md`. The target hardware is an Apple M1 Pro with 16 GB RAM.

- Run at most one inference benchmark at a time across all workers. Benchmark only when relevant to the current phase and reserve the 15-minute stress test for phases that require it.
- Compare runs with the same dataset and configuration. Report cold and warm runs separately, and keep repeated and unseen inputs separate.
- Use one warm run for development by default and label single-run results preliminary. Reserve three or more warm runs for final performance qualification.
- Reuse existing baselines when the dataset and configuration match. Avoid repeating expensive LLM baseline measurements. Reviewers reuse existing artifacts unless the code under test changed.
- Print progress and save partial results incrementally. Preserve raw artifacts in `benchmarks/out/`.
- Measure real latency. Mark unavailable measurements as `NOT RUN` with the reason. Report performance gains only when supported by measured evidence.

## Git

Work on the feature branch (`refactor/hybrid-translator`). Never commit to `main`. Stage files by name.

## Reporting format

**what changed**, **files modified**, **how to run on Mac**, **what was / was not verified**, **known limitations**, **next step**.
