# File migration / cleanup map

Phase 08 implementation and verified removals are recorded in [Final architecture and cleanup](reports/phase08/ARCHITECTURE_CLEANUP.md). The map below describes the original migration plan.

Based on main tree at reviewed HEAD. **No blind `rm -rf`**. Delete only after replacement passes and import/reference scan. Git history preserves old features; no need to duplicate dead code into an archive directory inside runtime package. If user still needs old Copilot, retain legacy branch before removal. No files have been deleted by creating this context.

## KEEP
- `ui.py`, `main.py` (update docstrings/CLI scope), `mac_live_translator/__init__.py`, `gui/app.py`, `asr/{whisper,segmentation,stability}.py` and package init, `audio/{devices,monitor,routing}.py`, `pipeline/{live,metrics}.py`, `config.py`, `events.py`, `pyproject.toml`, `uv.lock`, `.gitignore`, `AGENTS.md`, `README.md`.
- `translation/{models,ollama,policy,reconcile,scheduler,speculative,speculative_worker,worker,worker_jobs,cues}.py` initially keep, then modify by need. `translation/__init__.py` exports update. Keep Ollama fallback until alternative proven.
- `cli/commands.py`, `cli/__init__.py`: device list/monitor-input essential troubleshooting. Keep current CLI functionality initially.

## REFACTOR / REPLACE (Phase 2–7)
| Existing | Action / replacement |
|---|---|
| `gui/window.py` | Remove context/copilot dependencies and create local Focus composition. Session lifecycle split if >200 lines. |
| `gui/top_bar.py` | Compact controls; routing moved to settings; visible error and lifecycle. |
| `gui/translation_panel.py` | Replace Understanding stack with Focus/History; delete only once new composition no imports. |
| `gui/vietsub_view.py` | Reuse subtitle layout or replace with `focus_view.py`; not both if unused. |
| `gui/subtitle_state.py` | Keep single source of truth; update by generation/segment/revision. |
| `gui/translation_events.py` | Event adapter incremental history and stale guards; no context calls. |
| `gui/theme.py` | Neutral high contrast, consolidate QSS. |
| `gui/workers.py` | Contains Claude/document workers only at reviewed HEAD; remove after unhook. Use existing threading for pipeline; new memory UI worker only if necessary. |
| `pipeline/live.py` | Instantiate engine and warm selected backend once; capture logic unchanged unless measured reason. |
| `translation/worker_jobs.py`, `speculative_worker.py`, `reconcile.py` | Call engine instead of direct Ollama, preserve streaming/commit ownership. |
| `translation/policy.py` | Preserve affirmative short replies; semantic guards separate from filler handling. |

## DELETE candidates — after local UI replacement passes (Phase 8)
Entire packages only after their public exports and dependent imports are removed:
- `mac_live_translator/context_service/` (analysis_pipeline, analyzer, api, engine, fts_store, memory_bridge, models, prompts, server, session, init)
- `mac_live_translator/copilot/` (assistant, client, compaction_prompt, compactor, models, parser, prompts, streaming, init)
- `mac_live_translator/knowledge/` (chunker, loader, models, search, store, init)
- `mac_live_translator/meeting/` (context, memory_models, memory_store, models, question, retrieval, init): remove only when new history state replaces transcript role. New translation memory is **not** old meeting-memory compaction.
- `gui/copilot_actions.py`, `gui/copilot_panel.py`, `gui/copilot_panels.py`, `gui/memory_dialog.py`, `gui/understanding_cards.py`, `gui/understanding_controller.py`, `gui/understanding_dashboard.py`, `gui/understanding_panel.py`, `gui/understanding_reading.py`, `gui/workers.py` (if unused as above).
- Root compatibility shims: `claude_client.py`, `knowledge_store.py`, `meeting_assistant.py`, `meeting_context.py`. `live_pipeline.py` wrapper is separate, remove only if no external/internal import and compatibility no longer wanted.
- Old `SPEC.md`, `SPEC_02_REFACTOR_MAX_200_LINES.md`, `CODEX_START_HERE.md`: retire or rewrite stale scope; preserve 200-line rule in AGENTS.md before deleting old spec. Keep useful baseline/diagnostics documentation. Avoid two conflicting sources of truth.
- Remove `anthropic`, `fastapi`, `uvicorn` from pyproject only when no references remain; update lock via `uv lock` / `uv sync --locked` and test. Preserve `requests` for local Ollama, `sounddevice`, `numpy`, `scipy`, `mlx-whisper`, `huggingface-hub`, `PySide6-Essentials`, `soundfile` if still used by CLI/bench.
- Remove obsolete `CLAUDE_MODEL`, ANTHROPIC key reading/config, cloud toggles and endpoints; audit `.env` handling without printing secrets; never delete user's `.env` or API keys automatically. No cloud imports/network path in final app.

## Optional separate cleanup (not required; do not silently break CLI)
`audio/tts.py`, `cli/legacy_session.py`, `cli/legacy_workers.py` and legacy flags `--speak`, `--list-voices`, `--test-voice` are not needed for subtitle-only UI, but **currently used by cli/commands.py**. Keep unless explicitly choosing to retire CLI voice mode. If retire, update CLI commands/routing/config/tests/docs together, preserve `--list-devices` and `--monitor-input`, then delete. Do not remove `soundfile` until all usages checked. Do not delete `asr`, `audio`, `pipeline`, `translation` wholesale.

## Dependency-safe order
1. Snapshot baseline SHA; inspect `git status`, branch. `rg -n 'copilot|context_service|knowledge|meeting\.|Claude|anthropic|FastAPI|uvicorn|Understanding' --glob '*.py'` (check docs and config separately). Inspect imports and package `__init__.py` too.
2. Replace UI composition, handlers and state; remove cloud startup/threads while old modules still available. Smoke test.
3. Remove stale imports/entrypoints/wrappers; search again; delete leaf files, then packages; check dynamic imports/docs/CLI. Use `git rm` for tracked files only after reviewed candidates are confirmed unused.
4. Remove unused dependencies, update uv.lock, update README/AGENTS, regenerate tree docs. Add .gitignore for app-local DB/WAL/SHM, benchmark local outputs (keep fixture sources), .env. No user data deletion.
5. Run full unit tests, compileall, git diff --check, macOS smoke. Verify install clean and zero cloud traffic (loopback Ollama allowed).

Rollback: switch back to baseline branch (only if working tree clean) or revert the phase commit, do not reset --hard. Persistent DB schema/version migration must be backward-safe or use new path; never destroy old DB during rollback.
