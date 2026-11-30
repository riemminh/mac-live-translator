# P05-FB: replay wiring + revision fences

Branch refactor/hybrid-translator, base c6987f9. No inference, no benchmark run.

## Item 1: replay persistent opt-in: DONE
- New `benchmarks/replay_config.py` (35 lines): `add_memory_args`, `make_config`, `memory_meta`.
- `run_replay.py`: removed the env pop. `Config(memory_persistent=bool(--memory-db), memory_db_path=<flag>)`. `build_memory` only reads the env var when `memory_persistent` is True, and an explicit path wins, so env has no effect either way.
- New flags `--memory-domains`, `--templates on|off`, `--preloaded on|off`. Defaults come from `Config` field defaults (same as production).
- JSONL `meta` now has `memory_persistent`, `memory_domains`, `memory_templates`, `memory_preloaded`, `memory_policy`, `translation_model`. The DB path is not recorded.
- Limit: `meta` is emitted after the workers start (idle until feed), so an early `error` from `build_memory` could precede it.

## Item 2: revision fences: DONE
(a) `asr/segmentation.py:129` cancel now sends `revision` = the run being cancelled (value before the `+= 1`). The state layer already handled `revision` (cancel R clears provisional <= R, sets `min_revision` R+1). Missing revision keeps the defensive rule (clears what is shown, blocks up to the stored revision).

(b) Emitter table (session is stamped on every event by `SessionEmitter`, `pipeline/session.py`):

| Event | File:line | revision | session |
|---|---|---|---|
| vietnamese_cancelled | asr/segmentation.py:130 | yes (new) | yes |
| translation_revision | translation/scheduler.py:184 | yes | yes |
| vietnamese_partial | translation/speculative_worker.py:41 | yes | yes |
| vietnamese_partial | translation/worker_jobs.py:75, :134 | yes | yes |
| translation_incomplete | translation/reconcile.py:96 | yes | yes |
| vietnamese_final | translation/reconcile.py:109 | yes | yes |
| english_partial | asr/segmentation.py:85 | no (EN keyed by id; not revisioned) | yes |
| english_final | asr/final_path.py:35 | no (same) | yes |
| vietnamese_partial/final | cli/legacy_workers.py:125,131 | no | n/a (legacy CLI, not stamped, not extended) |

No unowned emitter in the live path misses revision/session. Only the legacy CLI does.

Consumer edge cases (`gui/state/captions.py`, `facade.py`) already behaved as defined, so no production change there. Tests lock them (they pass pre- and post-fix; only the emitter test fails pre-fix).
Rules defined and tested: equal or higher partial after a final is dropped. A final replaces a final only with a strictly newer revision (an incomplete is terminal). A final without revision never replaces a final. None counts as revision 0. A late partial of a cancelled revision is dropped even when the cancel came first. Cancel of id N never touches id N+1. A new session resets counters and drops old-session events. Stale events during freeze are fenced; resume shows the newest.

## Files
- `benchmarks/run_replay.py` (110), `benchmarks/replay_config.py` (35), `mac_live_translator/asr/segmentation.py` (167)
- `tests/test_phase05_replay_config.py` (52, 3 tests), `tests/test_phase05_fences_state.py` (121, table-driven, 21 cases), `tests/test_phase05_fences_emit.py` (35, fails pre-fix: verified by stashing segmentation.py)

## Commands
- `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_replay_*.py tests/test_phase05_*.py tests/test_phase03_state_*.py tests/test_preflight_state_*.py tests/test_phase021_final_*.py tests/test_phase021_wiring.py`: 107 passed
- compileall (AGENTS.md list): exit 0. `git diff --check`: exit 0. `run_replay --help`: ok.

## Limits
- Full suite not run (rule). Replay not run (needs Ollama/Whisper). The emit test uses a stubbed `transcribe`.
- Persistence test waits up to 3 s for the writer thread to create the DB file.
