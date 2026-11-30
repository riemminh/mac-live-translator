# Phase 03 INT gate: Focus/Mini/History UI

Branch `refactor/hybrid-translator`, HEAD before `4a65c7c`. Integration owner: one worker.
Environment: macOS 27.2.1, Apple M1 Pro, Python 3.12, PySide6 6.12.0, Qt 6.12.0. Real platform plugin: `cocoa` (smoke). `offscreen` (unit tests).

## Integration check

- `MainWindow` uses `HistoryView.bind/apply_change/refresh_all/back_requested`, `SettingsPanel(settings=, devices_fn=)/values()/valid()/set_running()/settings_changed`, `DebugDrawer.update_from/toggle` with the real signatures. No mismatch found. Tests and the real smoke both pass through these calls.
- `ui.py` -> `gui.app.main` -> `MainWindow` (new window is the default). `gui/window.py` re-exports it. `uv run --locked python ui.py` stayed running 6 s with no error (see Commands).
- Added `HistoryRow.ts` (wall clock at first apply; `None` = unknown). History rows now show `HH:MM`. Copy text has no timestamp. Test: `test_row_shows_real_hhmm_timestamp_and_none_shows_none`.
- ASR decode ms is in no event: Debug does not show it (N/A). Not changed.

## Gate checklist (`phases/03_FOCUS_UI.md`)

| Item | Result | Evidence |
|---|---|---|
| Focus default, min, resize, VI/EN font, hide EN, Mini/Pin, opacity, history search/copy | PASS (real cocoa) | `benchmarks.ui_smoke`: 25 checks pass, 0 fail (680x440, min 420x250, resize 900x600, hide EN, font 40, pin flag, Mini opacity 0.60, History search "budget", copy 137 chars). Offscreen: `test_phase03_window_core.py`, `test_phase03_widgets_focus_*.py`. |
| Freeze/Resume, auto-scroll, no focus steal, no restart on view change | PASS with limit | Freeze/Resume and `runner.starts == 0` after view switches: smoke + `test_view_switches_never_start_second_pipeline`, `test_freeze_holds_caption_but_events_keep_applying`. Follow-bottom: `test_new_below_counter_and_follow_bottom`, history view tests. No-focus-steal: only the `WA_ShowWithoutActivating` attribute is verified. The smoke printed `isActiveWindow()=True` for Mini, because Focus had just hidden. Not proven against another app in front. |
| State tests: stale generation/revision, out-of-order final, EN/VI pair, error survives stopped | PASS | `test_phase03_state_captions.py` (`test_stale_revision_and_draft_downgrade_discarded`, `test_old_final_goes_to_history_only`, `test_vi_pairs_with_own_segment_not_newer_en`, `test_error_survives_stopped_and_stop_keeps_history`, `test_old_session_event_discarded`). |
| Mac UI smoke with playback + meeting side-by-side, no cloud traffic | NOT RUN (partly) | UI smoke ran on the real Mac window with REPLAYED recorded events. NOT RUN: real BlackHole capture, playback, Teams/meeting side by side, 15-minute run. |
| No orphan widgets, no dependency deletion, compile/test/diff check | PASS | No file deleted. Gate commands below, all exit 0. |
| Progress + screenshots, no mock as screenshot | PASS | Screenshots below, each with its source. |

## Review-fix evidence

| Fix | Test (file::name) | Result |
|---|---|---|
| Draft never in confirmed history | `test_phase03_state_history_metrics.py::test_draft_never_in_history_pending_is_separate_flag`. Smoke: all rows `confirmed`/`incomplete` after replayed events. | PASS |
| Invalidated caption cleared, even with empty preview | `test_phase03_state_captions.py::test_empty_revision_preview_clears_invalidated_caption`, `::test_cancel_clears_only_matching_provisional_and_keeps_final` | PASS |
| Incomplete coverage not shown as successful final | `test_phase03_state_captions.py::test_incomplete_is_not_final_nor_confirmed`, `::test_flagged_final_with_incomplete_is_never_confirmed`; `test_phase03_state_incomplete.py::test_incomplete_coverage_emits_event_not_final` | PASS |
| Missing latency is N/A, never 0 | `test_phase03_state_history_metrics.py::test_percentiles_none_when_insufficient_and_na_format`; `test_phase03_window_core.py::test_metrics_missing_shows_na_not_zero`; `test_phase03_widgets_settings_panel.py::test_debug_na_for_missing_and_scope_label` | PASS |
| First VI measured at UI apply | `test_phase03_state_history_metrics.py::test_first_vi_applied_uses_injected_clock_and_missing_is_none`. Debug text says "applied in UI, not paint time". | PASS (paint time not measured) |
| Replay wired to memory | U2: `run_replay.py` calls `build_memory` and passes it to both workers. Real replay `replay_20261130_142136_f9e768ea.jsonl`: pass 2 had 5 `session_exact` hits (U2 report). | PASS |
| Replay detects missing translations | `test_phase03_replay_check.py::test_missing_vi_is_reported`, `::test_empty_vi_is_missing`, `::test_skipped_only_is_missing_and_counted`, `::test_main_exit_code` | PASS |

## Commands and exit codes (single gate run, after all edits)

| Command | Exit | Result |
|---|---|---|
| `uv sync --locked` | 0 | ok |
| `uv run --locked python -m compileall -q mac_live_translator benchmarks tests ui.py main.py` | 0 | The root legacy shims named in AGENTS.md no longer exist, so they are not listed. |
| `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q` | 0 | **312 passed**, 0 failed, 4.0 s |
| `git diff --check` | 0 | clean |
| `.py` files over 200 lines (outside `.venv`) | none | `ui_smoke.py` is exactly 200. |
| `QT_QPA_PLATFORM=offscreen uv run --locked python -m benchmarks.ui_imports_check` | 0 | Forbidden modules (anthropic, fastapi, uvicorn, httpx, requests, copilot, understanding, context_service, knowledge, meeting): none loaded. Socket connects: none. Settings dir has no file. Persistent default OFF. Also `test_phase03_window_core.py::test_new_window_path_imports_no_copilot_or_cloud`. |
| `uv run --locked python -m benchmarks.ui_smoke --events benchmarks/out/replay_20261130_142136_f9e768ea.jsonl --out .../screenshots` | 0 | 25 pass, 0 fail |

## Mac smoke: what ran

- Real `QApplication`, platform `cocoa`, real `MainWindow`, real device list from this Mac. Settings stored in a temp ini file.
- Devices seen: inputs `BlackHole 2ch`, `MacBook Pro Microphone`, `Microsoft Teams Audio`, `Arthur Microphone`. Outputs include `24B1W1`, `BlackHole 2ch`, `MacBook Pro Speakers`, `Microsoft Teams Audio`, `Multi-Output Device`.
- On this Mac `valid()` was False (no usable physical output by name). Start was disabled, with the reason shown: "Chọn BlackHole 2ch (vào) và tai nghe thật (ra) trong Settings". The enabled-when-valid case is covered only by offscreen test `test_start_disabled_with_message_on_invalid_settings` and its stubbed device list.
- Events: pass 1 (first 50 s, 8 sentences) of the recorded artifact, put in the real buffer at recorded pace (1x) and applied by the window's own `drain()`. Clock fields from the recording were shifted by one constant onto this process's clock, so deltas stay real. This is **replayed recorded events, not live capture**.
- NOT started: audio capture, Whisper, Ollama. No sound played. No pipeline thread started (`runner.starts == 0`).
- The Debug numbers (e.g. First VI P50 2.48 s, n=8) come from those paced replayed events and the UI clock. They are not a live latency measurement.

## Screenshots (`context/hybrid-translator/reports/phase03/screenshots/`)

All taken with `QWidget.grab()` of the real cocoa windows.

| File | Source |
|---|---|
| `01_focus_idle_real_devices.png` | Real window, real device list, no events. Start disabled with reason. |
| `02_focus_replayed_events.png` | Replayed recorded events (pass 1). VI caption + EN + 3 previous lines. |
| `03_focus_hide_en.png` | Same, EN hidden. |
| `04_focus_long_text_wrap.png` | Font 40. Last caption is a recorded sentence repeated 6 times (layout test, not a real sentence). Wraps and scrolls. |
| `05_history_search.png` | Replayed events, search "budget". |
| `06_mini.png` | Mini window, opacity 0.60. |
| `07_settings_real_devices.png` | Settings with the real device lists. |
| `08_debug_open.png` | Debug open, metrics from replayed events (see note above). Long text from shot 04 still in the caption. |
| `09_error_state_synthetic.png` | **Synthetic**: an `error` event made by the smoke script to draw the error state. Not a real failure. |

Sizes 12-83 KB each (< 500 KB).

## Known limits

- NOT RUN: real meeting / Teams side-by-side, real BlackHole capture through the UI, 15-minute UI run, paint-time latency, focus steal against another app, Mini over fullscreen/Spaces.
- Screenshot 08: with Debug open at 680x440 the caption area is small and scrolls.
- History rows: no re-wrap on resize (U4). `HistoryRow.ts` shows local wall-clock HH:MM of first apply.
- ASR decode ms is in no event: N/A.
- Mini status line is `● phase` text only.
- Phase 02.1 limits still open: cache quality rules are heuristic; bad stitched fragments get committed to session memory (U2 found ids 12 and 14 replayed as exact hits in pass 2; id 7 "hoàn thành hoàn thành").
- `memory/engine.py` can enable persistence via env `DB_ENV` even when the UI opt-in is off (U3 note).
- Legacy packages not deleted (Phase 08).

## Blockers

None. Verdict for this gate: PASS for the items with evidence above. The real-meeting smoke stays NOT RUN. Next: Phase 04 only after independent review and user approval.
