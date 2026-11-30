# Phase 06 – L_lifecycle (counters, lifecycle, one parameter)

Branch `refactor/hybrid-translator`. Commits (no push): L1 `2953751`, L1b `406e8fd`, L2 `ab4166f`, L3 `39646f0`.
No replay, no Ollama, no Whisper run. Everything below is stubbed unit tests. **No latency claim is made.**

## L1 – counters (no behavior change)
All go through `trace` events (`kind="trace"`, field `stage`), so `run_replay` output carries them.
| Counter | Where |
|---|---|
| `spec_completed` / `spec_cancelled` (+`text_hash`, `queue_age`) | `speculative_worker.py`, one trace per *started* draft |
| `asr_decode {final, reused, ms, audio_s}` | `asr/segmentation.py` `decode()` |
| `prompt_eval_count`, `eval_count`, `text_hash` | `ollama_stats` event (`worker_jobs.py`) |
| `text_hash` | `ollama_request_start` trace |
| `reconcile_dequeued {queue_age}` | `worker.py` (age from `scheduler.reconcile_age`) |
| `events_dropped` | `EventBuffer.counters()` and `put_making_room(..., dropped)` |

Limits: `spec_started` is not emitted (started = completed + cancelled) because a Stop must emit nothing (existing tests). A draft cancelled before it started emits nothing. Draft queue age is on the outcome trace. `text_hash` is a 10-char sha1 of casefolded text, no transcript stored.

## L2 – lifecycle (regression tests in `tests/test_phase06_lifecycle.py`; 9 of 12 fail on old code, 3 are guards)
- (a) `set_speaking` (segment start/end) cancels pending and running drafts. A draft no longer runs before a due reconcile. A draft is not scheduled while a fragment waits (guard, already true).
- (b) New `translation/priority.py`: first fragment of a finished sentence goes first (never ahead of an earlier job of the same segment). Reconcile waiting behind speech runs after `MAX_RECONCILE_WAIT = 6 s`; a waiting fragment still goes first. The worker re-polls every 0.5 s (no spin; existing spin test passes).
- (c) `EventBuffer`: `translation_revision` joins `KEEP` (coalesced, never evicted). `put_making_room` evicts only non-critical events, counts them, and returns False rather than evict final/cancel/revision/error/stopped. `put_making_room` has no production caller now (`SessionRunner` uses `EventBuffer`). Cancel carries `revision`: the only emit site is `segmentation.py` (audio overflow), covered by existing `test_phase05_fences_emit.py`. Phase 04 gap: closed, no other emit site.
- (d) A result that arrives after cancel is discarded (already true) and now traced `stale_discarded`. Backlog: `translation_delayed` once when queued jobs reach `BACKLOG_WARN = 6`; hard stop stays at 16.

## L3 – one parameter
`MIN_FRAGMENT_WORDS = 8` in `asr/segmentation.py` (was 4 pending words, effectively 5 because the last word is held back). Logic moved to `fragment_candidate()` so it is testable; boundaries 0.85/0.55 s untouched. With 8, a fragment needs 9 stable words, or 8 ending in `. ? !`. Old threshold tests: none existed. New: `tests/test_phase06_fragment_threshold.py`. Integrator A/B: change the constant only.

## Commands and results
- `uv run --locked python -m pytest -q tests` → 799 passed (19 s). compileall on `mac_live_translator tests` clean. `git diff --check` clean.
- Old-code check for L2: stashed the 4 production files, 9 failed / 3 passed.

## Limitations
- A non-cancellable backend still blocks the single translation thread until its request ends (up to the 45 s read timeout); only its result is discarded. A fragment arriving mid-reconcile waits for that request (measured 0.4–0.7 s). Not fixed: needs per-job cancel of reconcile (`reconcile_job.py`, not owned).
- Final-first ordering can show a later segment's VI before an earlier segment's last fragment; the UI keeps per-segment revisions.
- L3 effect on stitching errors and latency is NOT MEASURED; needs a replay (n≥3).
- Files touched outside the list: `gui/event_drain.py`, `pipeline/session`-free. `reconcile*.py`, `final_path.py`, `memory/quality*` untouched.
