# Preflight PB: stale revision fences + safe EventBuffer

## Fix 1: revision fences — DONE (`gui/state/captions.py`, 165 lines)
Rules now enforced per (session, segment id):
- Partial / translation_revision with revision older than the stored one, or below `min_revision` (cancelled run): discarded.
- Cancel of revision R clears only a provisional with revision <= R, never a newer one or a final. It also raises `min_revision` to R+1, so late partials of the cancelled run stay out.
- Final: replaces a stored final only if its revision is strictly newer. Never replaces an incomplete. An older or cancelled-run final never lands over a newer provisional.
- Missing revision: partial counts as 0 (cannot beat newer data); final accepted only if nothing final is stored; cancel clears what is shown and fences up to the stored revision. Malformed revision is treated as missing. EN partial: optional revision fence.
- Tests: `tests/test_preflight_state_revision.py` (22 table rows kind x older/equal/newer x draft/stable/final, plus 5 more). On pre-fix captions.py 6 fail: cancel older (draft, stable), final older over draft, newer final over older final, malformed revision, EN partial revision.

## Fix 2: EventBuffer — DONE (`gui/event_drain.py`, 112 lines)
- Draft = english_partial, vietnamese_partial, translation_revision, trace, coverage, ollama_stats: coalesced per (kind, session, id), the newest moves to the end of the queue (no reorder vs critical events of its segment). Only drafts are dropped, oldest first, past `max_drafts` (256).
- `health` is coalesced (cumulative) but never evicted. All other events are critical, kept in arrival order, never dropped.
- Past `max_critical` (5000) critical events are still kept; `overflow_critical` counts them and one `buffer_overflow` event per episode is queued. `SafetyState` shows it in the banner ("Hàng đợi sự kiện UI đầy ...").
- Counter API: `EventBuffer.counters() -> dict` with keys `dropped_drafts, coalesced, overflow_critical, queued, queued_critical, overflowing` (also attributes `dropped_drafts`, `coalesced`, `overflow_critical`). PC wires display.
- Tests: `tests/test_preflight_state_buffer.py` (8): ordering, draft after cancel/final, drafts-only bound, critical flood, rearm, terminal events, producer-thread smoke.

## Emitter gaps (handled defensively, not fixed here)
- `asr/segmentation.py:129` emits `vietnamese_cancelled` with only `{"id"}` (no revision, although `seg.revision += 1`). Suggest `"revision": seg.revision - 1`. Until then a revision-less cancel clears whatever provisional is shown.
- `english_partial/final` carry no revision.
- `session` is added by SessionEmitter; the buffer keys on it when present.

## Commands
- `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_phase03_state_*.py tests/test_preflight_state_*.py tests/test_phase021_final_gui.py tests/test_phase03_window_events.py`: 61 passed.
- compileall (AGENTS.md list): exit 0. `git diff --check`: exit 0.

## Limits
- `max_critical` is a soft cap (warn, never block). No benchmark, no real app run.
