# Phase 02.1 B1: lifecycle fixes

Branch refactor/hybrid-translator, base 131977f. Not run: full suite, benchmarks, hardware, Ollama.

## Status per requirement
| Req | Status | Where |
|---|---|---|
| 2a dedup by span | DONE (needs B2 call-site change, see below) | `translation/scheduler.py` enqueue(`start=`), `models.py` Fragment.start |
| 2b cancel to speculative + reconcile | PARTIAL: reconcile DONE; speculative helper ready, B2 must call it | `translation/cancel.py` (`job_cancel`, `SegmentCancel`), `translation/reconcile_job.py`, `worker.py` |
| 2c commit/invalidate race | DONE for the fragment commit; final "full" commit is in maybe_finalize (B2) | `translation/worker_jobs.py` lines ~108-135 |
| 2d truncated Ollama replies | DONE | `translation/ollama.py` (`NUM_PREDICT`, `reject_truncated`) |
| 2e stale results | DONE | `tests/test_phase021_life_commit.py` |

## What changed
- 2a: Fragment has `start` (index of its first word). `enqueue(..., start=None)`: a live fragment with the same start and words is a duplicate (one job). A start that is not the committed length is stale and dropped. With no `start`, the span is taken after the committed words, so repeated text ("no no no", "very very") is kept. Removed the text-only `high_jobs` check. The `>1000 chars` rule is kept.
- 2b: reconcile now streams (`translate_stream`) with `job_cancel(stop, SegmentCancel(seg))`; it checks the token while streaming and again under the lock. After Stop it emits and commits nothing, and does not call `maybe_finalize`. `execute_reconcile_job` moved to the new `reconcile_job.py` (re-exported from `worker_jobs`) and takes `stop`. `worker.py` passes `stop`.
- 2c: in `execute_fragment_job` the validity check, `memory.commit`, and the final partial emit now run in one `scheduler.cv` block, the same lock `invalidate_from` uses. Token partials are also emitted under the lock and check `stop`. After Stop the job returns before finalize/reconcile. Lock order: scheduler.cv, then memory lock or emitter lock (neither takes cv).
- 2d: `done_reason == "length"` or `eval_count >= num_predict` raises, for stream and non-stream `translate`. Invalid JSON lines and non-object lines raise RuntimeError. Error lines and missing `done` already raised.

## For B2 (not my files)
- `segmentation.py`: call `scheduler.enqueue(seg, candidate, ctx, dropped, emit, start=len(prefix))`. Without it dedup is off (nothing collapses).
- `speculative_worker.py`: use `from mac_live_translator.translation.cancel import job_cancel` and pass `job_cancel(stop, job.cancel_event)` to `translate_stream` instead of `job.cancel_event`. Skip the final emit if the token is set.
- `maybe_finalize` (B2): its `memory.commit(..., "full", ...)` runs after the lock is released, so a Stop or invalidation in that gap is not covered. Re-check stop and `seg.finished` under the lock, or commit inside it.

## Tests (new: tests/test_phase021_life_{dedup,commit,ollama,cancel}.py; edited test_lifecycle_scheduler.py for the reconcile stub and `start=0`)
- dedup: same span queued 3x is 1 job; repeat at new span kept; repeat with no span kept; stale span dropped; requeue after invalidation.
- commit: commit runs with the scheduler lock held; invalidate_from cannot finish while a commit is in progress (uses a 0.2 s `Event.wait` timeout, no sleeps); Stop mid-stream gives no commit/emit; old memory generation not stored; closed SessionEmitter gets nothing.
- ollama: length, eval_count, error line, truncated JSON, non-stream length rejected; normal stop accepted.
- cancel: Stop mid-reconcile and after-stream emit/commit nothing; already stopped makes no call; `job_cancel` and `SegmentCancel` semantics.
- Fail on pre-fix source (verified by git stash of the 5 source files): 11 of 21 (all 5 dedup, both commit tests, 4 ollama). Cancel tests are not in that count: they target the new `reconcile_job.py`, which did not exist (old reconcile used non-cancellable `translate`, reasoning only). Stale-revision/old-generation/old-session tests pass on old code except the lock-related ones; they extend existing coverage as asked.

## Commands
- `uv run --locked python -m pytest -q tests/test_lifecycle_*.py tests/test_phase021_life_*.py`: 55 passed, exit 0
- compileall (AGENTS.md list): exit 0. `git diff --check`: exit 0.
- Files: scheduler.py 184, worker_jobs.py 163, ollama.py 171, all <= 200.

## Limits
- `token()` emit under cv relies on emit not blocking (SessionEmitter + queue put_nowait).
- Dedup needs B2's `start=`; until then behaviour is "never collapse".
- The Fragment.english mutation in segmentation (single queued fragment extended) leaves `start` valid but `end` implicit.
- Not run on hardware.
