# S1 — Close Phase 01 gaps

Branch `refactor/hybrid-translator`, HEAD at start `ca42764`, 2026-11-30, M1 Pro 16 GB, AC power.

## Task status
| # | Task | Status |
|---|---|---|
| 1 | AGENTS.md rewritten (Local Hybrid Translator, tests required, new verify command) | DONE. README not changed (no contradiction found) |
| 2 | pytest dev dependency, `uv.lock` in sync | DONE (pytest 9.2.0, `uv sync --locked` ok) |
| 3 | Runner fixes | DONE: `--cold-runs N`; unload verified via `/api/ps` with timeout (`benchmarks/ollama_ctl.py`); invalid run recorded as `cold_invalid`, exit 1; exit 1 on any failed request; `percentile` returns None below n=3 (P50) / n=20 (P95), report prints `insufficient n`; `ollama_rss_mb` renamed `loaded_model_mem_mb` (/api/ps size, not RSS; report still reads the old key); output name `<prefix>_<ts>_<runid>.jsonl`, opened with mode `x` (no overwrite) |
| 4 | Unit tests | DONE: 22 tests, no network |
| 5 | `uv sync --locked`, `--list-devices` | DONE, exit 0 (see below). BlackHole present |
| 6 | Audio fixture | DONE: `benchmarks/fixtures/audio/meeting_01.wav` (34.8 s, 16 kHz mono) + `manifest.json` + `README.md` |
| 7 | `run_replay.py` | DONE, 1 smoke replay run |
| 8 | Text baseline cold n=5 | DONE (AC power, 33–53% free memory) |
| 9 | 07_PROGRESS header | DONE, Phase 01 stays BLOCKED-HARDWARE |
| 10 | pytest, compileall, diff --check, commit | DONE |

## Files changed
- Modified: `AGENTS.md`, `pyproject.toml` (dev group + pytest config), `uv.lock`, `.gitignore` (one exception so the fixture WAV is tracked; `*.wav` was ignored), `benchmarks/common.py`, `benchmarks/run_text.py`, `benchmarks/report.py`, `context/hybrid-translator/07_PROGRESS.md` (header only).
- Added: `benchmarks/ollama_ctl.py`, `benchmarks/replay_core.py`, `benchmarks/run_replay.py`, `benchmarks/make_manifest.py`, `benchmarks/fixtures/audio/{meeting_01.wav,sentences.txt,generate.sh,manifest.json,README.md}`, `tests/{__init__,test_common,test_ollama_ctl,test_run_text,test_replay_core}.py`, this report.
- Not touched: `mac_live_translator/`, `ui.py`, `main.py`. Old artifact `benchmarks/out/text_20261130_111223.jsonl` kept (git-ignored).
- Largest new/changed .py file: 114 lines.

## Commands executed (exit codes)
| Command | Exit |
|---|---|
| `uv add --dev pytest` | 0 |
| `uv sync --locked` | 0 |
| `uv run --locked python main.py --list-devices` | 0 |
| `uv run --locked python -m benchmarks.make_manifest` | 0 |
| `ollama serve` (started by me, stopped after) | n/a |
| `uv run --locked python -m benchmarks.run_text --cold-runs 5 --warm-runs 3` | 0 |
| `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 15` | 0 |
| `uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py` | 0 |
| `uv run --locked python -m pytest -q` | 0 |
| `git diff --check` | 0 |

`--list-devices` output: `3 BlackHole 2ch (in 2ch, out 2ch)`, `7 Multi-Output Device (out 2ch)`, default output `5 MacBook Pro Speakers`; others: 24B1W1, Arthur Microphone, MacBook Pro Microphone, Microsoft Teams Audio. Routing to BlackHole was NOT tested.

## Actual test results
`22 passed in 0.14s` (common/percentile 5, ollama unload 5, run_text/report 6, replay_core 6). No real inference, no network.

## Benchmark artifacts
- Text baseline: `benchmarks/out/text_20261130_112823_54169f6d.jsonl` (git-ignored). Model `translategemma:4b`, 19 sentences, git `ca42764`, all 5 cold runs verified-unloaded (0 invalid), 0 failures.

| phase | n | first-token P50 | P95 | total P50 | P95 |
|---|---:|---:|---:|---:|---:|
| cold | 5 | 2675 ms | insufficient n | 2821 ms | insufficient n |
| warm | 57 | 311 ms | 367 ms | 464 ms | 967 ms |

  Loaded-model size (/api/ps) max 2746 MB. Process RSS, CPU, GPU: NOT MEASURED.
- Replay smoke: `benchmarks/out/replay_20261130_112936_a9b3ef8f.jsonl`. 35 s fixture + 4 s tail, 0 audio drops, 0 worker errors, 8 `english_final`, 8 `vietnamese_final`. English finals appeared 3.2–4.9 s after segment start (event `latency`). One run only, not a baseline.
- NOT RUN: 15-minute replay/soak, memory/CPU over time, Wi-Fi/Teams/real BlackHole routing, UI.

## Finding from the smoke replay (not fixed, production code out of scope)
Vietnamese finals for segments 3, 4, 6, 7 contain text from earlier sentences, e.g. id 3 starts "Nhiệm vụ đầu tiên là sửa Chào buổi sáng, cảm ơn mọi người…". English was correct. This looks like the translation context/reconcile step leaking earlier text. It is a correctness bug for Phase 02/06 to investigate. Not confirmed with a second run.

## Blockers
- Phase 01 stays BLOCKED-HARDWARE: no live BlackHole capture, no long soak, no RSS/CPU/GPU.
- Ollama was not running at start; I started `ollama serve` and stopped it afterwards.
- `.gitignore` is outside my ownership list; I added one negation line for the fixture WAV.

## Recommendations
1. Investigate the Vietnamese context leak (above) first; add a replay assertion that each Vietnamese final's word count stays near its English final.
2. Run a 15-minute replay (loop the fixture) once, with a RSS/CPU sampler, on AC power.
3. For P95 on cold starts, use `--cold-runs 20`.
4. Remaining unrun items go to the user: real BlackHole + Multi-Output smoke test.
