# RA: Independent review of Phase 02A (commit ef2f4d4)

Reviewer did not write the code. Scope: `git diff c5946b7..ef2f4d4`, tests, `A_lifecycle.md`. No Ollama, Whisper, audio or benchmark was run. No production code or test was edited. Scratch worktree in `/tmp` (removed afterwards).

## Verdict: PASS WITH CONDITIONS (no P0; 1 P1 must be fixed before 02B)

All FIXED claims hold in code and tests. One new P1 bug was found and reproduced. Hardware behaviour is unverified (NOT RUN, no Mac replay after the fix).

## Commands re-run (one time, at the review)
| Command | Result |
|---|---|
| `uv run --locked python -m pytest -q` | 50 passed |
| compileall (AGENTS.md list) | exit 0 |
| `git diff --check` | exit 0 |
| files over 200 lines (`mac_live_translator`, `tests`, `benchmarks`, `ui.py`, `main.py`) | none (max `window.py` 197, `segmentation.py` 196) |
| cloud call in added lines | none |
| diff in audio, copilot, CLI, `main.py` | none |
| scope creep (cache, fast model, fuzzy, UI redesign) | none. Only an alert label and error state in the UI. |

## Claim check
| Claim | Verdict | Evidence |
|---|---|---|
| session/segment/revision/fragment id, ts | OK | `pipeline/session.py:25-29` stamps `session`, `ts`. Fragment ids and revisions were already there. |
| stale results not committed | OK | `worker_jobs.py:132` checks fragment, cancel, finished. Mutation M10 fails. |
| Stop/Start race | OK (limit as stated) | `session.py` closes the emitter. `window.py` captures `stop_event`, `session_id`. UI drops other sessions. |
| cancel propagation | OK | `CancelAny(stop, frag.cancel)` at `worker_jobs.py:111`. M1, M6 fail. |
| worker exceptions | OK, but see F1 | `failure.py`, `worker.py:52-56`. |
| dedup | OK but near no-op, see F4 | M12 fails. |
| final exactly once | OK | `reconcile.py:38-45`. M11 fails. |
| EOF without done | OK | `ollama.py` `finished` flag. M3 fails. |
| scheduler busy-spin | OK | `take_next` plus `cv.wait`. Removing the wait makes the spin test hang (killed at 25 s). |
| lock on deque | OK | `scheduler.context()`. M13 fails. |
| error/skipped/delayed/health visible | OK | `safety_state.py`, `translation_events.py`. M15, M7 fail. |
| Yes/No/Okay kept | OK | `policy.py:47`. M4 fails. |
| VI context leak | Accepted as a stop-gap, see below | |

## Mutation checks (scratch worktree, one revert each)
| Mutation | Test that failed |
|---|---|
| M1 `CancelAny(stop, frag.cancel)` -> `stop` | `test_invalidation_cancels_the_in_flight_request` |
| M3 remove EOF check | `test_eof_without_done_is_rejected` |
| M4 restore old filler set | `test_short_answers_are_translated_and_shown_as_final[Yes.]` |
| M5 emitter ignores `_closed` | `test_old_session_threads_cannot_emit_into_new_session` |
| M6 no cancel on invalidate | `test_invalidation_cancels_the_in_flight_request` |
| M7 no fatal limit | `test_repeated_failures_become_fatal` |
| M8 UI ignores session | `test_ui_ignores_events_of_a_previous_session` |
| M9 `USE_CONTEXT=True` | `test_prior_context_is_not_sent_to_model` |
| M10 stale commit check removed | `test_stale_revision_result_is_not_committed_or_shown` |
| M11 `maybe_finalize` without `finished` check | `test_final_is_emitted_exactly_once_under_concurrency` |
| M12 dedup removed | `test_duplicate_fragment_is_queued_once` |
| M13 context without lock | `test_context_snapshot_is_taken_under_the_lock` |
| M14 failed segment not finished | `test_fragment_failure_skips_visibly_and_keeps_session` |
| M15 error overwritten by stopped | `test_error_is_visible_and_not_overwritten_by_stopped` |
| M2 `take_next` ignores `active_speaking` | **NOT caught** (50 passed). See F3. |
| M2b remove `cv.wait` in worker | Caught only as a hang (no assert). See F3. |

## VI context leak fix (`USE_CONTEXT = False`, `ollama.py:24`)
Evidence in `benchmarks/out/replay_20261130_112936_a9b3ef8f.jsonl`: finals with revision 2 (ids 3, 4, 6, 7) contain earlier sentences. Finals with revision 1 are clean. This matches the stated cause: the context line in the prompt gets translated. So the fix removes a real cause, it does not hide a different bug.
Cost: fragment 2+ loses pronoun and term context. Not measured. Reconcile already uses no context. Acceptable as a stop-gap. Condition: user replay on the Mac to confirm the leak is gone (NOT RUN), and a later guarded context format (Phase 03+). `translate_stream` still takes `context`, the scheduler still builds it: dead work, harmless.

## Findings
### F1 (P1) Failure of a stale fragment kills the live segment
`mac_live_translator/translation/worker_jobs.py:125-127` -> `failure.py:17-35`.
`fail_fragment` does not check whether the fragment is still current. Repro (scratch, stubbed `translate_stream`): fragment is invalidated (`cancel` set, removed from `seg.fragments`) and then the stream raises `ConnectionError`. Result: `seg.finished=True`, `seg.cancelled=True`, event `translation_skipped`, `scheduler.failures=1`.
Expected: a cancelled or stale fragment ends quietly (count as dropped), the segment and its new fragment keep going, failure counter unchanged.
Actual: the whole segment is skipped (sentence lost) and 3 such events stop the session as fatal.
Likelihood: needs an exception (not `TranslationCancelled`) after cancel, for example a closed HTTP stream. Real Ollama behaviour is unmeasured.
Fix: at the top of the `except Exception` branch in `worker_jobs.py`, if `frag.cancel.is_set() or stop.is_set() or frag not in seg.fragments`, count `dropped` and return. Add a test.

### F2 (P2) `Window.post` can raise on overflow
`gui/window.py:~120-122`. `self.events.get_nowait()` raises `queue.Empty` if the UI drained the queue in between, and `put_nowait` can raise `Full` with several producers. In the worker thread `finally` this can lose the `stopped` event (Start button state wrong). Fix: wrap in `try/except (queue.Empty, queue.Full)` and retry once.

### F3 (P2) Spin test is weak
`tests/test_lifecycle_scheduler.py:22`. Mutation M2 survives, M2b only hangs. Add a direct assertion: `take_next` returns `None` while `active_speaking` is true and a reconcile job is queued, and returns the job after `set_speaking(False)`.

### F4 (P2) Dedup is nearly a no-op
`scheduler.py:137`. It matches only an identical English span still queued for the same segment. Real repeats are rare because fragments are the words after the committed prefix. Harmless, no word is lost (the span is retried after dequeue). The final path in `segmentation.py:~70-96` does not use `enqueue` and has no dedup or shared queue-full code. Duplicated queue-full logic: keep in mind for 02B.

### F5 (P2) Partial can be emitted after invalidation
`worker_jobs.py:74-102` (`token`). The check `frag not in seg.fragments` is under the lock, but `emit` runs after the lock is released. A partial of a just-cancelled fragment can reach the UI once. UI revision check limits the damage. Fix: also check `frag.cancel.is_set()` and emit the revision captured under the lock (already captured). Low impact.

### F6 (P2, UX note) Late partials of older segments are now dropped
`gui/translation_events.py:77-78`. While the speaker is already in segment N+1, partials of N no longer update the live cue; only the final shows. This is the stated intent (P1-7) but it makes slow translations look frozen. Measure on hardware.

### Not regressions
`AGENTS.md` is modified in the main tree and `.kiro/` is untracked. Neither is part of ef2f4d4 and neither is from this review.

## Must-fix before Phase 02B
1. F1: ignore failures of cancelled/stale fragments in `worker_jobs.py` (plus one test).
2. F3: add a direct `take_next` test for `active_speaking` (test only).

Should-fix (may go into 02B): F2. Optional: F4, F5, F6.
User action (not blocking code review): replay on the Mac to confirm no Vietnamese leak after `USE_CONTEXT=False`.

## NOT RUN
Hardware replay, Ollama cancel timing, 15-minute soak, UI smoke with a real Qt window. Reason: out of scope for this review.
