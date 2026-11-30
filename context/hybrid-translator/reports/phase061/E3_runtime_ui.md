# E3: runtime, UI and replay without Ollama

## Changes
- `pipeline/live.py`: startup calls `envit5.check_ready()` (model dir + manifest, then load + warm). The engine is a process singleton, so Start/Stop/Start loads it once. No Ollama check. If the model is missing, `ModelNotSetUp` carries the setup command and becomes the fatal error banner.
- `gui/engine_status.py` (new): `engine_line()` (engine id + revision, read-only) and `model_problem()` (plain message + exact setup command, no download).
- `gui/settings_panel.py`: read-only engine label; `block_reason()` falls back to `model_problem()`, so Start is disabled and the diagnostics text shows the command. Mode labels no longer say LLM. No model choice existed in Settings.
- `gui/debug_drawer.py`: first line shows engine id + revision.
- `benchmarks/run_replay.py`, `replay_config.py`: `check_ready()` instead of Ollama; progress lines; meta records `engine_id`, `engine_revision`, `engine_compute`, `intra_threads`, `inter_threads`, `beam_size`, `engine_loads`. Old artifacts untouched.
- `tests/conftest.py` (new): autouse stub so unit tests do not depend on the model being installed.
- `tests/test_phase061_runtime.py` (new, 4 tests): Start->Stop->Start loads the engine once and the second run works (through `live._run`); Stop during an in-flight translation discards the result (no `vietnamese_final`), then restart reuses the engine; Start disabled with setup command and engine label when the model is missing; message has no "ollama".

## Commands and real results
- `uv run --locked python -m pytest -q tests/test_phase061_runtime.py` -> 4 passed.
- Targeted UI/lifecycle/replay/engine set (13 files) -> 93 passed (before the 4th new test); `git diff --check` clean.
- Real replay (this Mac, model installed, memory off, 1 pass): `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --memory off` -> exit 0, no `ollama serve`. Artifact `benchmarks/out/replay_20261130_162000_346956af.jsonl`; meta `engine_loads=1`, intra 2, inter 1, beam 1. `replay_check`: OK, 8 finals, missing=0, duplicate=0, leaks=0. Single run: preliminary.

## Not done / limitations
- Not verified: live Start/Stop with BlackHole audio and the real window (no hardware session). `ui_smoke.py` not run.
- Event name `ollama_stats` is still emitted by `translation/worker_jobs.py` (not mine) and handled in `events.py`, `event_drain.py`, `safety_state.py`, `replay_summary.py`; renaming needs the translation owner. It is internal, not shown in UI.
- `benchmarks/common.py::system_snapshot` still records `ollama_version` (not in my ownership; `run_text` uses it).
- `translation/ollama.py` shim is still imported by `reconcile_job.py`, legacy CLI, `run_phase04.py`, `run_memory.py`, `run_text.py` (left as instructed).
- The Start gate re-checks the model on any settings change, not on a timer: after running setup, change any setting or reopen the app.
- Thread counts in replay meta are copied from `envit5.py` (not exposed by the engine).
- Replay was run with memory off to avoid E2's in-progress memory edits.
