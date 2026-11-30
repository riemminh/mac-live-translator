# BM: Phase 02B exact memory benchmark

## Task status
DONE. All parts ran for real on Apple M1 Pro, AC power, 51% memory free, Ollama 0.40.14 (started by this worker, stopped afterwards), `translategemma:4b`. Exit code 0.

## Files
- `benchmarks/run_memory.py` (runner), `benchmarks/memory_core.py` (phases), `benchmarks/memory_summary.py` (stats, exit status)
- `benchmarks/fixtures/memory_en.json` (22 held-out sentences, 9 near-miss pairs, 3 context probes)
- `tests/test_run_memory.py` (7 tests, stubs only)

## Commands and exit codes
| Command | Exit |
|---|---|
| `uv run --locked python -m pytest -q tests/test_run_memory.py` | 0 (7 passed) |
| `uv run --locked python -m compileall -q <AGENTS.md path list>` | 0 |
| `git diff --check` | 0 |
| `uv run --locked python -m benchmarks.run_memory --cold-runs 3 --warm-runs 3` | 0 |

## Method
Each request does what the worker does for a full sentence: `TranslationMemory.lookup(kinds=("full",))`, on a miss the production `translate_stream`, then `commit`. Baseline passes `memory=None`. Hybrid starts each warm run with an empty memory. Fixture: `text_en.json` (19 sentences, same as run_text). Short replies get a context question (the engine refuses to cache them without one). This does not run the full worker/scheduler path (`worker_jobs`), only the engine plus Ollama.

## Results (all REAL)
Latency in ms. Warm runs = 3. P95 shown only when n>=20.

| Case | n | first token P50 / P95 | total P50 / P95 | LLM calls | Hits |
|---|---|---|---|---|---|
| Baseline cold (verified unload) | 3 | 1896 / insufficient n | 2030 / insufficient n | 3 | 0 |
| Hybrid cold, empty memory | 3 | 1893 / insufficient n | 2027 / insufficient n | 3 | 0 |
| Baseline warm pass 1 | 57 | 290 / 1889 | 426 / 2282 | 57 | 0 |
| Hybrid warm pass 1 (empty memory, miss path) | 57 | 291 / 346 | 426 / 1144 | 57 | 0 |
| Baseline warm pass 2 | 57 | 290 / 346 | 425 / 1141 | 57 | 0 |
| Hybrid warm pass 2 (repeat) | 57 | 0.022 / 58 | 0.023 / 116 | 3 | 54 |
| Baseline held-out (unseen) | 66 | 290 / 346 | 558 / 641 | 66 | 0 |
| Hybrid held-out (unseen) | 66 | 289 / 344 | 561 / 634 | 66 | 0 |

Pass 1 baseline P95 (1889 / 2282) is inflated: in warm run 0, four requests had Ollama `load_duration` of 1.6 to 3.1 s (model reloaded after the cold-run unloads). Runs 1 and 2 only (n=38 each): baseline first token 290 / 345, total 427 / 879; hybrid 291 / 345, total 426 / 883. Miss-path overhead is not visible at this resolution (under 1 ms; lookup is a dict read).

| Metric | Value |
|---|---|
| Repeat hit rate (pass 2) | 54 / 57 = 94.7% |
| Hit lookup latency (n=54) | P50 0.018 ms, P95 0.027 ms |
| LLM calls avoided, pass 1 + 2 workload | 47.4% (hybrid 60 calls vs baseline 114) |
| False hits, empty memory (pass 1) | 0 |
| False hits, unseen held-out (66 lookups) | 0 |
| Adversarial probes | 21 run, 20 stored, 1 not stored |
| False-accepted adversarial hits | 0 |
| Persistent: reload hit (40 lookups) | 40 / 40, P50 0.012 ms, P95 0.014 ms, reload ready in 12.8 ms |
| Persistent: false hits (B sides / held-out) | 0 / 0 |
| Memory growth | NOT RUN (not measured) |
| Stress test (15 min) | NOT RUN (not in scope) |

Calls: baseline p1+p2 = 57 + 57 = 114; hybrid = 57 + 3 = 60; avoided = 1 - 60/114 = 47.4%. Only possible on a workload that repeats every sentence once; it is not a prediction for real meetings.

## Misses on repeat
3 of 57 repeat lookups missed: `The meeting starts at 3 PM.` (once per run). The model wrote "15:00", the quality gate refused it (`number mismatch`), so it is never cached. This also made the `3 PM` / `3 AM` adversarial pair untestable in the `3 PM` stored direction (1 vacuous probe). The `3 AM` stored direction ran and gave no false hit.

## Raw artifact
- `benchmarks/out/memory_20261130_120101_96b6b7f4.jsonl` (git-ignored, kept)

## Limits
- Synthetic sentences, 19 repeated + 22 held-out. Zero false hits here is necessary, not proof for all inputs.
- Engine-level run, not the full GUI/worker pipeline. Persistent test used A-side entries only, reload in the same process.
- Working tree had uncommitted edits to `mac_live_translator/memory/*` (another worker's review fixes) during the run. Git HEAD was 2eebea5. The numbers reflect that working tree.
- Cold n=3 only (P95 not reported). Quality of the Vietnamese output was not rated here.

## Blockers
None.
