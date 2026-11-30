# B2 integration: speculative cache, finalization, old finals vs live caption

Branch `refactor/hybrid-translator`, base HEAD 131977f. Nothing run on hardware, Ollama or Whisper. No full suite, no benchmark.

## Requirements
| # | Requirement | Status |
|---|---|---|
| 3 | Speculative: exact lookup (read-only) before LLM; hit emits normal draft partial with `tier`; never committed; stop/cancel fences; `job_cancel(stop, job.cancel_event)` (B1 helper) | DONE in `speculative_worker.py`. PARTIAL end to end: `worker.py` (B1) must pass `memory` (see Blockers) |
| 4 | All finalization through one helper: exact lookup first, LLM on miss, commit only for full source coverage + one generation, never cancelled/stale/stopped | DONE in `reconcile.maybe_finalize`. PARTIAL end to end: callers must pass `stop` and ASR must get `memory` (see Blockers) |
| 5 | Old VI final: history only, live caption kept | DONE (`translation_events.py`, `subtitle_state.py`) |

## Finalization paths (all call `maybe_finalize`)
| Path | Before | After |
|---|---|---|
| ASR final, no remainder | `segmentation.py:102` `maybe_finalize(...)`, **no memory, so no full commit ever** | `asr/final_path.py:64` passes `memory`, `stop` (needs `run_asr_worker(memory=...)` from live.py) |
| ASR final, remainder queued | inline block in `segmentation.py:80-100`, own queue-full check | moved verbatim to `asr/final_path.py:36-62` (must stay atomic with `final_english`; `scheduler.enqueue` cannot set it; documented shortcut) |
| Fragment job done | `worker_jobs.py:188` | unchanged call; `maybe_finalize` now does the exact full lookup, strict coverage, stop/cancel fence |
| Reconcile job | `worker_jobs.py:21-48` | B1 moved to `reconcile_job.py` (CancelAny + SegmentCancel); lookup full -> LLM on miss -> `maybe_finalize` |
| Fragment failure | `failure.py:25` marks finished, no final | unchanged (no final, correct) |
| Legacy CLI | `cli/legacy_workers.py:131` | out of scope (legacy) |

## Changes
- `translation/reconcile.py` (now 113 lines): `source_covered(seg)` = fragments in order equal the final words by `key()` (no gap, overlap, reorder; old check compared only counts). `maybe_finalize(..., stop=None)`: returns with no emit/commit if stop set or `seg.cancelled`; exact full lookup first when not a reconcile result (hit tier = `session_exact`/`persistent_exact`, never recommitted); commit needs tier llm, not filler, `source_covered`, one `mem_gen`, and stop/cancel re-checked right before commit.
- `translation/speculative_worker.py` (68): memory lookup first, draft event carries `tier`; every emit under `scheduler.cv` after `cancel.is_set()` (same lock as `cancel_speculative`/`invalidate_from`); no commit.
- `asr/final_path.py` (new, 67), `asr/segmentation.py` 196 -> 165 (ASR algorithm unchanged; new `memory=None` param).
- `gui/translation_events.py` (163): final with id < `current_id` skips live caption, recent captions, pill, final metric; goes to history and bilingual. A newer final sets `current_id`.
- `gui/subtitle_state.py` (83): `update_vietnamese` ignores an older segment id (defense in depth).
- Tests: `tests/test_phase021_final_core.py` (11), `tests/test_phase021_final_gui.py` (5).

## Tests and proof (regression on pre-fix code)
| Test | Proves | Pre-fix result |
|---|---|---|
| source_covered_rules | gap/overlap/order rejected | fails with count-based check (mutation) |
| gap_with_matching_word_count_is_not_committed | same count, different words: no commit | fails (mutation) |
| mixed_generations / complete_final_is_committed | one-generation rule, normal commit | pass (guards) |
| stop_and_cancel_emit_and_commit_nothing | no final/commit after Stop or cancel | pre-fix has no `stop` arg (TypeError) |
| exact_full_hit_used_before_fragments | hit text/tier used, not recommitted | pre-fix ignores memory (reasoned, not run) |
| handle_final_* (2) | no-remainder final reaches memory; remainder queued, coverage complete | segmentation passed no memory before |
| speculative_* (3) | hit skips LLM with tier; draft never stored; cancel/stop fenced | 3 failed with old `speculative_worker.py` (stash) |
| gui old_final_after_newer_partial, subtitle_state_guard | old final keeps live caption | 2 failed with old gui files (stash) |
| gui current_final, repeated_final, old_session | unchanged behaviors | pass (guards) |

Pure-logic: GUI tests use a stub window, not offscreen Qt.

## Commands
- `uv run --locked python -m pytest -q tests/test_phase021_final_*.py tests/test_lifecycle_*.py tests/test_memory_jobs.py`: 61 passed, exit 0.
- compileall (AGENTS.md list): exit 0. `git diff --check`: exit 0.
- Files max 200 lines: yes (largest mine: `translation_events.py` 163).

## Blockers / integration items (files owned by others)
1. `translation/worker.py` (B1): `execute_speculative_job(cfg, scheduler, payload, emit, stop, memory)` needs `memory` added.
2. `pipeline/live.py` (B1): `run_asr_worker(..., recent_final_en, memory=memory)`.
3. `reconcile_job.py` and `worker_jobs.py` (B1): pass `stop=stop` to `maybe_finalize` (the fragment job already returns on stop before it).
Until these land, behavior is as before for those calls (stop=None, memory=None), so nothing breaks.

## Limits
- Queue-full check still exists twice (`final_path.py`, `scheduler.enqueue`); unify needs a scheduler API that sets `final_english` atomically.
- Exact lookup of a full final happens in `maybe_finalize` and also in `reconcile_job.py` (B1).
- A final ASR decode with empty text never finalizes the segment (pre-existing).
- Old-final rule uses id order only; ids are monotonic per session.
- Not verified with real Qt window, hardware, Ollama.
