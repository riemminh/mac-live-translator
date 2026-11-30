# E1: EnViT5 CT2 INT8 engine (replaces TranslateGemma/Ollama)

Commits (branch refactor/hybrid-translator, not pushed): `4376291` engine API, `acc24bb` rest.

## What changed
- `translation/envit5.py`: `Envit5Engine` (CT2 cpu, int8, intra 2, inter 1, beam 1, max_decoding_length 256, prefix `en: `, strips echoed `vi:`). One app-wide instance via `get_engine()`, loaded once, warm-up call, serialized by a lock. API for E2/E3: `check_ready()`, `translate(text)`, `translate_stream(text, model, on_token, stop, on_request_start, on_stats, context)` (same signature as before; `model`/`context` ignored; `on_token` gets the validated result once, no partial tokens).
- Exceptions: `TranslationCancelled` (cancel before start), `StaleResult(TranslationCancelled)` (cancel while CT2 ran; result discarded, worker emits `stale_discarded`), `IncompleteTranslation` (empty, hit 256 tokens without EOS, output > 4x input tokens + 16 or > 1000 chars). These go through the existing `fail_fragment` -> `translation_skipped` path; nothing is emitted, committed or cached.
- `translation/model_files.py`: `check_model_dir()` requires files + `manifest.json` (engine_id, revision). Error: `Translation model not set up at <dir>. Run: uv run --locked --group setup python -m mac_live_translator.setup_model`. No download at runtime.
- `config.py`: `ENGINE_ID='envit5-ct2-int8'`, `ENVIT5_REPO`, `ENVIT5_REVISION=840bc88104d5a4277af740eaedb024df8c3093e7`, `MODEL_DIR=~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8`. `OLLAMA_URL` removed. `TRANSLATION_MODEL=ENGINE_ID` (informational, nothing selects it).
- `setup_model.py`: downloads the pinned revision (allow_patterns json/spiece/pytorch_model.bin; no scripts, no remote code), loads the pickle only with `weights_only=True` (exits if torch lacks it), converts to int8, copies tokenizer files, writes manifest + prints sha256. Idempotent. `--from-converted DIR` copies a CT2 dir only if model.bin sha256 equals `aa117dc0...` (F_benchmark.md).
- `worker_jobs.py`: imports envit5, trace `ollama_request_start` -> `translate_request_start`, `StaleResult` -> `stale_discarded`. Event `ollama_stats` name kept (GUI/benchmarks read it).
- `policy.py`: `IT_GLOSSARY` removed (no glossary).
- `pyproject.toml`/`uv.lock`: runtime `ctranslate2==4.9.1`, `sentencepiece==0.2.3` (cp312 macosx arm64 wheels, installed OK). Group `setup`: transformers==4.57.6, torch==2.15.0, huggingface_hub==0.36.2 (not installed by `uv sync`).

## Not removed: `translation/ollama.py`
Now a 10-line shim re-exporting envit5 names (`check_ollama`=`check_ready`, `translate`, `translate_stream`, `TranslationCancelled`). Still imported by not-owned `translation/reconcile_job.py`, `pipeline/live.py`, `cli/legacy_workers.py`, `cli/legacy_session.py`. No HTTP, no requests. Delete after E2/E3 switch those imports. `pipeline/live.py` still calls `check_ollama(cfg.translation_model)` + `translate("Hello.")`, which now load and warm the CT2 engine (works as is).

## Tests
- Added `tests/test_envit5_engine.py` (12 tests, CT2 stubbed): empty/truncated/absurd rejected and never emitted, whitespace input, cancel before (engine not called) and after (StaleResult), echo strip, missing model + manifest mismatch, offline import (subprocess: transformers/huggingface_hub/requests/torch absent), single load with int8/intra2/inter1.
- Deleted `tests/test_lifecycle_ollama.py`, `tests/test_phase021_life_ollama.py`: they tested the Ollama HTTP stream parser, which no longer exists. Their cancel/truncation intent is covered by the new file.
- Run: targeted set (envit5 + lifecycle_jobs, memory_jobs, phase06_lifecycle, phase021_final_core, phase06_counters, phase04_int_jobs, phase021_wiring, phase021_life_cancel, lifecycle_scheduler): **86 passed**. compileall and `git diff --check` exit 0. Files <= 200 lines.
- Full suite at that moment: 5 failed, 784 passed. The 5 failures (`test_phase021_cache_persist` legacy rows, `test_phase021_cache_quality` x3 tense, `test_phase04_int_chain` old namespace) are in memory tests; the shared tree has other workers' uncommitted edits in `memory/*`, `reconcile*`, `gui/*`. At edd7f57 in a clean worktree those 3 files pass (83 passed), so they come from that in-flight work, not from E1. Integration owner must re-run the full gate.
- Real smoke (not a unit test): sha256 of `/tmp/f_envit5_ct2/model.bin` = `aa117dc06b26f018f1ae8a89f99af4f369c0a26a6bac543f575bce0c62bd2f08`, matches. Installed it with `--from-converted` into MODEL_DIR. Load+warm 0.86 s, then 58-147 ms per sentence. "Let's roll back the deployment." -> "Hãy rút lại việc triển khai." transformers/huggingface_hub not imported.

## Limits / notes
- Fresh download+convert path (`convert()`) NOT run here (1.1 GB + torch); only the `--from-converted` path was executed.
- Pinning `transformers==4.57.6` forces `huggingface-hub<1`: `uv sync --locked` downgraded huggingface-hub 2.4.0 -> 0.36.2 in the project venv (mlx-whisper path not re-tested).
- Beam 1 per task; Phase 05 hard-term errors (IT jargon) remain, no glossary by decision.
- Unit test for the `stale_discarded` trace in worker_jobs not added.
- `cfg.translation_model` still read by memory/engine.py (cache namespace) and CLI `--translation-model`; E2/E3 decide.
