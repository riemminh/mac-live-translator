# Phase 02A Lifecycle Safety

Branch `refactor/hybrid-translator`, base HEAD `c5946b7`. No hardware, Ollama, Whisper or benchmark was run. All behaviour below is proven by stubbed unit tests only.

## Task status

| Item | Status | Notes |
|---|---|---|
| Session id, segment id, revision, fragment id, timestamps on events | FIXED | `pipeline/session.py` stamps `session` and `ts` on every event. Partials already had `id`, `fragment_id`, `revision`. |
| Stale results never committed or shown | FIXED | Stale fragments (removed by `invalidate_from`) are never stored or emitted. UI drops events of another session and partials of an older segment (P1-7). Stale-revision test already passed on old code (the old `frag in seg.fragments` check); kept as regression. |
| Stop/Start race | FIXED (code), PARTIAL (limit) | `run()` closes its `SessionEmitter` on return, so leftover threads cannot emit. `Window.start` captures its own `stop_event` and `session_id` (old code read `self.stop_event` inside the thread, so a quick restart could hand the new event to the old run). Limit: a leftover thread (for example inside a Whisper decode) can still use CPU/GPU after Stop; join waits 3 s. |
| In-flight cancel propagates (P1-2) | FIXED | Each `Fragment` has `cancel`. `invalidate_from`, audio-gap discard and failure set it. The request token is `CancelAny(stop, frag.cancel)`, checked on every streamed line. |
| Worker exceptions (P1-3) | FIXED | A failed fragment emits `translation_skipped`, marks the segment finished with no final, and the session continues. 3 failures in a row raise `FatalTranslationError` and stop with a visible error. Any other job exception emits non-fatal `error`. |
| Request dedup | FIXED | `enqueue` ignores an identical span already queued for the segment. `set_speculative` ignores an identical pending draft. Reconcile dedup already existed. |
| Final exactly once | FIXED (already true, now tested) | `maybe_finalize` sets `finished` under the lock. Test: 8 threads, 1 final, 1 history entry. A failed or cancelled segment can never be finalized. |
| EOF without done (P1-10) | FIXED | `translate_stream` raises unless a `done` chunk arrived. A stream `error` line also raises. |
| Scheduler busy-spin (P1-1) | FIXED | `scheduler.take_next` picks only runnable jobs. The worker sleeps on the condition otherwise. `set_speaking` notifies when speech ends. |
| Deque iterated outside lock (P1-4) | FIXED | Two unlocked callers now use `scheduler.context()` (takes the lock). |
| Segment discard on audio gap (P1-5) | PARTIAL | Discard kept (ASR algorithm unchanged). Now cancels in-flight fragments, marks `seg.cancelled`, and the skip is visible. Root cause (Whisper decode blocks draining) is not changed. |
| error / skipped / delayed / health visible (P0-1, P0-2) | FIXED | New `alert_label` in the top bar fed by `SafetyState`. Error is never overwritten by "stopped". Window posts `error` (was `status "Error:"`). Telemetry no longer stops the session on a full queue; `stopped` and `error` make room by dropping the oldest event. |
| Short answers (P1-9) | FIXED | `FILLER_WORDS` is now only um, uh, er, erm, ah, hmm. Yes, No, Okay, Right, So, Yeah, Well, mhm, uh-huh are shown and translated as normal text. |
| VI context leak (S1 finding) | FIXED (unverified on hardware) | See below. |

## VI context leak: root cause
The replay output `benchmarks/out/replay_20261130_112936_a9b3ef8f.jsonl` shows leaks only in finals with `revision` 2 (multi-fragment: ids 3, 4, 6, 7). Single-fragment finals (ids 1, 2, 5, 8) are clean. The second fragment is sent with `context` = the last 28 words (earlier sentences plus earlier fragments). The prompt `Recent English context (do not translate): ...` (`translation/ollama.py` before: line 86 `prompt = text if not context else (...)`) makes TranslateGemma translate the context too, so the fragment's Vietnamese contains earlier sentences. This is a prompt-context bug, not a lifecycle one, but it lives in my files.
Fix: `USE_CONTEXT = False` (`ollama.py:24`); the prompt is the fragment alone (`ollama.py:97`). Cost: less context for pronouns across fragments. NOT verified with a replay run (Ollama was out of scope). Re-run the replay and compare Vietnamese length to English length before enabling a guarded context format later.

## Files changed (lines after change)
Modified: `asr/segmentation.py` 196, `events.py` 33, `gui/top_bar.py` 128, `gui/translation_events.py` 157, `gui/window.py` 197, `pipeline/live.py` 126, `translation/models.py` 60, `translation/ollama.py` 155, `translation/policy.py` 80, `translation/scheduler.py` 175, `translation/worker.py` 56, `translation/worker_jobs.py` 171.
New: `pipeline/session.py` 33, `translation/cancel.py` 15, `translation/failure.py` 36, `gui/safety_state.py` 62, `gui/session_labels.py` 17, tests `test_lifecycle_{support,ollama,scheduler,jobs,session}.py`. All handwritten files are at most 200 lines. `git diff --stat`: 12 files, +182/-89 (before new files).

## Before / after evidence
| Bug | Before | After |
|---|---|---|
| P1-2 cancel | `worker_jobs.py:66` `cancel = threading.Event()` never set; `:110` `cancel if not stop.is_set() else stop` | `worker_jobs.py:111` `CancelAny(stop, frag.cancel)`; `frag.cancel` set in `scheduler.cancel_fragments` |
| P1-3 exception | only `TranslationCancelled` caught (`worker_jobs.py:121`) | `except Exception` -> `failure.fail_fragment`; `worker.py` loop catches the rest |
| P1-10 EOF | `ollama.py:112-135` returned partial text | `ollama.py:145-151` `finished` flag, raise if no `done` |
| P1-1 spin | `worker.py:34,54,58-62` wait exits on `low_jobs`, then `continue` | `worker.py:27-31` `take_next` plus `cv.wait`; `scheduler.py:29-33 set_speaking` notifies |
| P1-4 deque | `segmentation.py:137,143` `build_context` unlocked | `scheduler.py:102 context()` under lock |
| P1-9 filler | `policy.py:45-48` | `policy.py:47` |
| P0-1/2 | `window.py:173-176`, `translation_events.py:146`, no handlers | `gui/safety_state.py`, `translation_events.py:28-33`, `top_bar.py` alert label |
| Start race | `window.py` thread used `self.stop_event` | `window.py` captures `stop_event`, `session_id` before the thread |

## Commands and exit codes
| Command | Exit |
|---|---|
| `uv sync --locked` | 0 |
| `uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py claude_client.py knowledge_store.py live_pipeline.py meeting_assistant.py meeting_context.py` | 0 |
| `uv run --locked python -m pytest -q` | 0 (50 passed, 3 runs, stable) |
| `git diff --check` | 0 |
| `git stash push -- mac_live_translator`, run lifecycle tests, `git stash pop` | tests: 20 failed, 8 passed on old code |

## Tests (28 new, 22 old, 50 total)
Failed on old code (verified by stash): cancel on invalidation, cancel on stop, fragment failure skip, repeated failure fatal, worker loop survives exception, short answers (4 params), EOF without done, stream error line, no context in prompt, scheduler no spin, context under lock, dedup, short answers not filler, UI ignores old session, error not overwritten, skipped/delayed/health shown, late partial. Passed on old code (new behaviour or already correct, kept as regression): stale revision not committed, final exactly once, clean stop, session emitter tests (new class, so import-level only), non-fatal error state, "No." translated (not a filler before). The spin test counts lock entries in 0.4 s (new code at most 6).
GUI tests use `MagicMock` windows and need no Qt display. PySide6 imports fine. No offscreen widget test was written.

## Blockers
None.

## Known remaining risks
- Nothing ran on a Mac with BlackHole, Ollama or Whisper. Cancel timing against real Ollama (token cadence) is unmeasured.
- Context off may lower quality on fragment 2+. Needs a replay comparison.
- Leftover threads after Stop can still hold Whisper or Ollama for up to a decode (join is 3 s). Start is blocked only while the outer thread lives.
- Audio gap still discards the segment (P1-5 root cause: decode blocks draining).
- `done_reason: length` (num_predict 160) is still accepted as complete.
- Reconcile uses non-streaming `translate()`, not cancellable (P2-2).
- `Window.post` overflow of a non-telemetry event still stops the session without its own message.
- Not touched: P1-6 draft latency 0, P1-8 recent captions, other P2.

## Recommendations
1. User: run the replay once on the Mac and check that Vietnamese finals no longer repeat earlier sentences.
2. Independent review of `scheduler.take_next` and `failure.py` before 02B.
3. Next: decouple Whisper decode from block draining (P1-5) in a later phase.
4. 02B can rely on: `Fragment.cancel`, `seg.cancelled`, `seg.finished` set once, and events carrying `session`, `ts`, `fragment_id`, `revision`.
