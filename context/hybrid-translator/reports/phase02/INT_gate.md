# INT: Phase 02 integration gate

Branch `refactor/hybrid-translator`, HEAD at start `e458d2b`, 2026-11-30. Toplevel verified. No production file edited. Hardware smoke NOT RUN.

## Changes in this step
- `benchmarks/memory_core.py`: `ctx_of` now calls the production `normalize.is_ambiguous` (was a hand-copied 2-word rule, stale after F3 widened it to 4 words or a yes/no/okay opener). Fixes `test_repeat_hits_and_calls_avoided`. Production checks untouched; the test still asserts hits > 0 and 0 LLM calls on repeats.
- `tests/test_memory_exchange.py`: previous worker's edit reviewed and kept (sample sentence lengthened to 5 words so it is not a short reply under F3; assertions unchanged in meaning).

## Commands
| Command | Exit |
|---|---|
| `uv run --locked python -m pytest -q tests/test_run_memory.py tests/test_memory_exchange.py` | 0 (20 passed) |
| `uv sync --locked` | 0 |
| `uv run --locked python -m compileall -q <AGENTS.md list>` | 0 |
| `uv run --locked python -m pytest -q` (once) | 0 (130 passed) |
| `git diff --check` | 0 |
| `uv run --locked python -m benchmarks.run_memory --cold-runs 3 --warm-runs 3` | 0 |
| `.py` files over 200 lines (excluding `.venv`, `.git`) | none |

## Benchmark (real, M1 Pro, AC power 98%, 65% memory free, `translategemma:4b`, started and stopped `ollama serve` myself, one inference at a time, `mac_live_translator/` clean)
Raw: `benchmarks/out/memory_20261130_120859_b8fb3327.jsonl` (new). Old `memory_20261130_120101_96b6b7f4.jsonl` kept.

| Metric | New (clean e458d2b) | Old (dirty tree, BM report) |
|---|---|---|
| Repeat hits | 54/57 = 94.7% | 54/57 = 94.7% |
| Lookup hit P50 / P95 | 0.016 / 0.025 ms | 0.018 / 0.027 ms |
| LLM calls avoided (p1+p2, repeat-once workload only) | 47.4% (60 vs 114) | 47.4% |
| False hits: empty memory / unseen (66) | 0 / 0 | 0 / 0 |
| Adversarial probes: stored / false accepted | 20 of 21 / 0 | 20 of 21 / 0 |
| Persistent reload hits / false | 40/40 / 0 | 40/40 / 0 |
| Warm pass 1 first token P50/P95: baseline | 290 / 346 ms (n=57) | 290 / 1889 |
| Warm pass 1 first token P50/P95: hybrid | 291 / 346 ms (n=57) | 291 / 346 |
| Held-out first token P50/P95: baseline / hybrid | 289/344 / 289/344 (n=66) | 290/346 / 289/344 |
| Cold first token P50 (n=3, no P95): baseline / hybrid | 2635 / 1894 ms | 1896 / 1893 |

What changed: hits and misses are identical. The same 3 misses (`The meeting starts at 3 PM.`, model wrote "15:00", rejected as `number mismatch`) and the same 1 vacuous adversarial probe. F3/F1 did not change hit counts here because the fixture now supplies context for short replies. The old baseline P95 outlier (1889 ms, model reload) did not repeat; this is run-to-run variation, not an improvement. Cold n=3 is too small to compare (baseline 2635 vs 1896 ms is noise from model load). Not measured: memory growth, 15-minute stress, Vietnamese quality. This is an engine-level benchmark, not the GUI/worker path.

## Gate checklist (`phases/02_EXACT_MEMORY_LIFECYCLE.md`)
| Item | Evidence | Verdict |
|---|---|---|
| Exact hit avoids LLM; miss falls back; collision/negation/ambiguous tests | `test_miss_calls_llm_then_hit_skips_it`, `test_exact_hit_and_miss`, `test_near_miss_pairs_never_collide`, `test_short_reply_needs_context`, `test_f3_reply_openers_and_four_words_need_context`, `test_f1_numbers_compared_in_order`; real benchmark 0 false hits | evidenced (stub tests + real run) |
| Session reset, restart, opt-out, clear, malformed import, LRU/cap, user-verified | `test_session_reset_clears_and_fences_inflight_commit`, `test_restart_reloads_full_final_but_not_fragments`, `test_opt_out_purges_index_and_stops_writes`, `test_clear_is_logical_delete_and_fences_old_writes`, `test_f4_clear_survives_full_queue`, `test_malformed_import_is_rejected_and_stores_nothing`, `test_lru_cap_and_eviction_order`, `test_user_verified_precedence_and_never_overwritten`, `test_user_verified_not_overwritten_in_db` | evidenced |
| Cancelled/stale never emits or persists; Stop/Start race; duplicate final | `test_stale_revision_is_not_stored`, `test_stale_revision_result_is_not_committed_or_shown`, `test_cancelled_and_failed_requests_store_nothing`, `test_stop_start_race_does_not_commit_into_new_session`, `test_old_session_threads_cannot_emit_into_new_session`, `test_final_is_emitted_exactly_once_under_concurrency`, `test_duplicate_final_commits_once` | evidenced (stub/threads only; no real Qt or Ollama cancel timing) |
| Async DB failures visible, non-blocking, no default writes | `test_db_failure_is_reported_and_never_blocks`, `test_write_failure_surfaces_through_events`, `test_full_queue_drops_without_blocking`, `test_f5_db_failure_reported_once_until_recovered`; `test_default_config_creates_no_file` (tests/test_memory_store.py:23) | evidenced |
| Baseline and hybrid exact benchmarks, repeated vs unseen separate | table above, real | evidenced |
| Full tests, compileall, diff check, progress review | commands above; `07_PROGRESS.md` updated | evidenced |

Extra checks: `memory_enabled=False` restores LLM-only: `test_baseline_flag_disables_memory` (build_memory returns None) and `test_memory_off_is_the_llm_only_baseline` (2 LLM calls for 2 identical requests). Network grep: translation app only talks to `OLLAMA_URL = http://127.0.0.1:11434` (`config.py:9`, `translation/ollama.py` via `requests`). Only other network client is legacy `mac_live_translator/copilot/client.py` (Claude, legacy, not extended, removal in Phase 08); no network import in `memory/`.

## Phase 02 status: PASS (checklist items only)
Every checklist item is evidenced by tests or the real benchmark. This is not a hardware PASS. Phase 01 stays BLOCKED-HARDWARE.

## NOT RUN
Live BlackHole capture, real Qt UI, 15-minute soak, RSS/CPU/GPU, replay to confirm `USE_CONTEXT=False` removed the Vietnamese leak, memory growth, cold n>=20, Vietnamese quality rating.

## Known limits
RB-F2 rule-only quality gate misses tense/person/question loss and added negation; RB-F7 export/import edge cases; RB-F8 logical delete and `-wal` file permissions; RA-F4 dedup near no-op; RA-F6 late partials of older segments hidden; `USE_CONTEXT=False` is a stop-gap; P1-5 partial; `memory_enabled` defaults to True (session RAM only, SQLite off); `3 PM` style sentences are never cached when the model rewrites numbers.

## Blockers
None for the gate. Next: Phase 03 only after user approval.
