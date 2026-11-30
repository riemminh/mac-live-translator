# Instructions for Codex & Copilot Development

## Goal: Local Hybrid Translator

English → Vietnamese live translation, **local-only**, for 1-1 meetings on macOS Apple Silicon (M1 Pro 16 GB).

- Pipeline: BlackHole 2ch capture → MLX Whisper (local) → local translation (Ollama `translategemma:4b`).
- UI direction: Focus UI for 1-1 meetings. Correctness before latency.
- Later phases add exact memory, typed templates and fuzzy matching (guarded). Details per phase: `context/hybrid-translator/` (start at `00_START_HERE.md`; progress in `07_PROGRESS.md`).
- Work happens phase by phase. Do not start a phase before the user approves the previous one.
- The Meeting Copilot (`mac_live_translator/copilot`, `context_service`, `knowledge`, `meeting`, legacy CLI) is legacy. It is kept until Phase 08 cleanup. Do not extend it.

## Rules

- **Simple → Correct → Maintainable → Optimize when needed.**
- Each handwritten Python file must stay **≤ 200 physical lines**. Split by single responsibility.
- Python 3.12 only (`requires-python = ">=3.12,<3.13"`), managed with `uv` and `uv.lock`.
- Readable Python, explicit type annotations, dataclasses, minimal inheritance.
- Entrypoints: `ui.py` (PySide6 app), `main.py` (audio/model helpers, `--list-devices`).
- **Privacy**: no transcript or audio written to disk by default. The translation app never calls a cloud API. Benchmark raw output stays in git-ignored `benchmarks/out/` and is never deleted.
- **Metrics**: never fake or estimate. Anything not run is recorded as NOT RUN / BLOCKED with the reason.
- **Tests**: unit tests (pytest) are required for new functionality and the benchmark runner. Tests must not need Ollama, Whisper or audio hardware (stub them).
- Do not claim hardware runs unless actually executed on macOS.

## Verification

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
Crew roles, test and benchmark scheduling: `.kiro/steering/`.

## Git

Work on the feature branch (`refactor/hybrid-translator`). Never commit to `main`. Stage files by name.

## Reporting format

**what changed**, **files modified**, **how to run on Mac**, **what was / was not verified**, **known limitations**, **next step**.
