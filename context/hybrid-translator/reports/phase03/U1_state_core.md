# P03-U1: UI state core

Branch `refactor/hybrid-translator`, base 9b865b4. Code commit: see end of file. Not pushed.

## Facade API (for widget workers)

`from mac_live_translator.gui.state import UiState, UiChange` (pure Python, no Qt, GUI thread only).

```python
UiState(clock=time.monotonic, max_history=2000)
start_session(session_id: int) -> None          # new Start: clears captions, history, metrics, error
apply_event(kind: str, data: dict) -> UiChange  # events of another session -> UiChange(discarded=True)
snapshot() -> UiSnapshot                         # status idle|listening|stopped|error, frozen, caption, banner,
                                                 # error, history_len, history_new_below,
                                                 # history_follow_bottom, history_oldest_removed
freeze() -> None; resume() -> UiChange           # holds only the visible caption; processing continues
history_view(query="", mode="Both"|"EN"|"VI", include_pending=False, include_incomplete=True)
    -> list[(model_index | None, HistoryRow(seg_id, en, vi, state))]   # state confirmed|incomplete|pending
metrics_snapshot() -> dict                       # per series {n,p50,p95}, counts, backlog
ui.history.set_at_bottom(bool) / jump_to_latest()  # follow-bottom + 'new items below' counter
ui.history.copy_text(rows, mode)                 # static helper
UiChange: caption: bool, history: HistoryChange(inserted, updated, removed_front), banner: bool, status: bool, discarded: bool
CaptionView: pair_id, pair_en, pair_vi, vi_status(""|draft|stable|final|incomplete), tier, pending_en_id, pending_en
metrics.fmt_seconds(None) -> "N/A"; metrics.percentile(values, pct) -> None if < 5 samples
```

Rules: VI is shown with the EN of its own segment id. A newer EN is `pending_en` (separate). `stopped` keeps history and the error. Only `final` and complete pairs are `confirmed`.

## Requirements

| # | Status | Notes |
|---|--------|-------|
| 1 pairing keyed by (session, id, revision) | DONE | `captions.py`. Stale revision, draft-after-stable, post-cancel partials, old final (history only, inserted in id order), error after stopped. |
| 2 draft never in history | DONE | History gets only final or incomplete rows. Pending rows exist only with `include_pending=True`, state `pending`, index None. |
| 3 clear on cancel / empty preview | DONE | `vietnamese_cancelled` and `translation_revision` with empty preview clear only the matching provisional. Final stays. Live falls back to the latest valid final. |
| 4 incomplete coverage event | DONE | `reconcile.py` emits `translation_incomplete {id, revision, covered, total, text, is_filler}`. The 02.1 test `test_gap_with_matching_word_count...` needs a `vietnamese_final`, so it is still emitted, now with `incomplete: True`. State layer shows `incomplete`, not confirmed. Legacy `translation_events.py` ignores flagged finals; `safety_state.py` counts them and shows a banner. `final_path.py` needed no change (it calls `maybe_finalize`). |
| 5 metrics | DONE (see limits) | Real values only, None -> "N/A". Per segment: tier, first_en, first_vi_applied, first_vi_received, final. Onset = `trace.source_start` if received, else UI clock minus `latency` of the first EN event. `first_vi_applied` = onset to the moment `apply_event` accepted the first non-empty VI (draft counts). |
| 6 history model | DONE | `history.py`: bounded 2000, `oldest_removed`, ordered upsert returning indices, search EN/VI/Both (case and accent insensitive), copy helper, new-below counter, follow-bottom, clear on `start_session`. Freeze/Resume in facade. |

## Event fields

Used: `session`, `id`, `text`, `status`/`is_draft`, `revision`, `latency`, `tier`, `is_filler`, `preview`, `first_token_received_latency`, `queue_size`, trace `source_start`. Added: `translation_incomplete` event and `incomplete` flag on `vietnamese_final`.

## Files

New: `gui/state/{__init__ 5, captions 137, facade 141, history 98, metrics 82}.py`; tests `test_phase03_state_{captions,history_metrics,incomplete}.py`.
Changed: `translation/reconcile.py` (119), `gui/safety_state.py`, `gui/translation_events.py`. `subtitle_state.py`, `session_labels.py`, `asr/final_path.py` unchanged (legacy window still uses them; widgets move to `UiState`).

## Commands

- `uv run --locked python -m pytest -q tests/test_phase03_state_*.py tests/test_phase021_final_*.py tests/test_phase021_wiring.py tests/test_memory_jobs.py` -> 52 passed.
- `tests/test_lifecycle_session.py tests/test_lifecycle_support.py` -> 8 passed.
- compileall (AGENTS.md list) exit 0. `git diff --check` exit 0.
- Not run: full suite, app, Ollama, benchmarks.

## Tests

- captions: pairing vs newer EN, stale/draft downgrade, old final to history, cancel, empty preview, error after stop, old session, incomplete, flagged final, freeze/resume.
- history_metrics: draft not in history, bound and indices, search/copy, new-below, percentile None, injected-clock `first_vi_applied`, tier counts.
- incomplete: `maybe_finalize` emits the event with covered/total; complete case emits none.
- Fail on pre-change code: the incomplete test (no event, no flag). The state tests target a new module, so they cannot run on the old code (ImportError). I did not stash-verify the legacy-handler change.

## Limits

- Window not wired: `window.py` still uses the legacy handler. Widget workers must call `UiState`.
- ASR decode ms is not in any event: shown as missing. Needs a later field from `segmentation.py` (not mine).
- `trace` events may not reach the UI; then onset uses EN `latency`, which adds UI queue delay to the first measurement.
- `first_vi_applied` is state-apply time, not paint time.
- P50/P95 need at least 5 samples (`MIN_SAMPLES`).
- Pending rows are not bounded separately; caption segs are pruned beyond 300.
- Old final VI of an older segment never updates a pending EN row in the live view (history only), by design.

## Blockers

None.
