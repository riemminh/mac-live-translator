# P03-U3: Focus + Mini + window composition

Branch `refactor/hybrid-translator`, base 6a1acab. Not pushed.

## Items

| # | Status | Notes |
|---|--------|-------|
| 1 Focus default window | DONE | `main_window.py` (198), `focus_view.py`, `caption_widget.py`, `top_bar.py` (HeaderBar). 680x440 default, min 420x250 (content hint 390x248). Status dot + text idle/loading/listening/stopping/stopped/error. Error stays until restart. VI 24-28px (setting 12-72), EN 14-15px, previous 3 lines, state label as text, wrap + scroll, `N/A` for missing metrics. |
| 2 Mini | DONE | `mini_window.py`: Tool + Frameless, WA_ShowWithoutActivating, NoFocus buttons, Pin (flag toggled, default off), opacity clamp 0.4, EN toggle, font, drag (header area), QSizeGrip resize, back button. 420x130. Same UiState, no new pipeline. |
| 3 Freeze/Resume | DONE | `ui.freeze()/resume()`; events keep applying (test). |
| 4 Composition | DONE (U4 by contract) | QStackedWidget Focus / HistoryView / SettingsPage(SettingsPanel) + DebugDrawer. `event_drain.EventBuffer` (coalesces partial/trace/health per id, cap 256 drafts; final/status/error/stopped never dropped) -> `UiState.apply_event` on GUI thread (50 ms timer). Metrics to drawer at 4 Hz, only when open. `session_runner.SessionRunner` = single pipeline owner. `run_config.py` builds Config from settings (devices by NAME). Hybrid/LLM-only -> `memory_enabled`; persistent opt-in -> `memory_db_path` (off by default). Start disabled with visible reason if settings invalid. |
| 5 No Copilot/cloud | DONE | Legacy `Window.__init__` cloud stack removed. `window.py` now re-exports `MainWindow`. Subprocess test: no anthropic/fastapi/copilot/context_service/understanding/knowledge modules loaded. `ui.py` -> `gui.app.main` -> `MainWindow`. |
| 6 ASR/translation untouched | DONE | Only `gui/` + `ui.py` + tests changed. |

## Files

New: `gui/{event_drain 62, session_runner 66, run_config 44, caption_widget 83, focus_view 76, mini_window 90, main_window 198, settings_page 19}.py`.
Rewritten: `gui/{window, app, top_bar, theme}.py`, `ui.py`. Untouched legacy (not imported by the new path): `workers.py`, `translation_panel.py`, `vietsub_view.py`, `copilot_*`, `understanding_*`, `memory_dialog.py`, `translation_events.py`.
Tests: `tests/test_phase03_window_{support,core,events}.py`, `tests/test_phase03_widgets_focus_{caption,mini}.py` (14 + 5 tests; each states what it proves).

## Commands

- `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_phase03_widgets_focus_*.py tests/test_phase03_window_*.py tests/test_phase021_final_gui.py tests/test_phase03_state_*.py tests/test_lifecycle_*.py` -> 77 passed, exit 0 (includes U4 test files present in the tree).
- compileall (AGENTS.md list, no root legacy files that no longer exist) -> exit 0. `git diff --check` -> exit 0.
- Not run: full suite, real app, Whisper/Ollama/BlackHole, benchmarks.

## Launch

`uv run --locked python ui.py`

## Known limits

- U4 files (`history_view.py`, `settings_panel.py`, `debug_drawer.py`) were uncommitted when I finished; I coded against their working-tree API (`HistoryView.bind/apply_change/refresh_all/back_requested`, `SettingsPanel.settings_changed(dict)/values()/valid()/set_running`, `DebugDrawer.update_from/toggle`). My commit does not include them; MainWindow imports fail until they are committed.
- Not verified on a real Mac display: Pin/Tool behaviour, Mini over fullscreen/Spaces, real focus stealing (offscreen only checks flags/attributes). Mini drags by its header/background only (caption text is selectable).
- `memory/engine.py` also reads env `DB_ENV` when `memory_db_path` is empty: persistence can be enabled by env even with UI opt-in off (not my scope).
- `loading -> listening` relies on the status text starting with "Listening" (from `pipeline/live.py`).
- Legacy files still contain Copilot code (kept until Phase 08); `gui/__init__` still exports `Window` (now the new window).
- Previous-lines area rebuilt from `history_view()` per history change (<=2000 rows, finals are rare).
