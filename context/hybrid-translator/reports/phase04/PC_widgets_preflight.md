# PC: widgets preflight (Mini alerts, routing diagnosis, delete-memory, debug counters)

Branch `refactor/hybrid-translator`, base 9e24713 (after PA d91a62e, PB 9e24713). Not pushed.

## Status per item
| # | Item | Status |
|---|------|--------|
| 1 | Errors/warnings in Mini | DONE |
| 2 | Routing diagnosis before Start | DONE |
| 3 | Delete-memory button | DONE (uses PA `clear_persistent_db`) |
| 4 | Debug drawer EventBuffer counters | DONE |

## 1. Mini
- `MiniWindow.alert` (QLabel, wrap, marker text from the banner: ⛔ error, ⚠ skipped/dropped/incomplete, ⏳ delayed/backlog) and `set_alert(text)`. Long text cut at 220 chars, full text in tooltip. Window grows to fit; no activation.
- `MainWindow._set_banner` feeds Focus and Mini from the same `UiState.snapshot().banner`. The error lives in `SafetyState.error`, so `stopped` does not overwrite it; `start_session` clears it.

## 2. Routing diagnosis
`audio/diagnose.py`: `diagnose_routing(devices: list[dict], selection: dict[str, str], default_output: str | None) -> RoutingReport`.
`RoutingReport.checks: tuple[Check(key, status, text)]`, `.first_failure()`, `.lines()`. Status: ok | warn | fail | unknown.
Check order (key, fail/warn/unknown rule):
1. `blackhole` fail if no BlackHole 2ch input.
2. `multi_output` fail if no Multi-Output Device output.
3. `input` fail if empty, vanished, or not BlackHole 2ch.
4. `output` fail if empty, vanished, BlackHole itself, or any virtual device.
5. `default_output` warn if macOS output is not Multi-Output (call audio will not reach BlackHole); unknown if unreadable. Does not block Start.
6. `members` always unknown: sounddevice cannot list Multi-Output members.
7. `format` warn if BlackHole has < 2 input channels; shows channels and default sample rate if given.
`audio/devices.default_output_name()` reads the macOS default output (None on error). `SettingsPanel.report()/block_reason()/valid()`; the Settings diag label lists all checks plus "Không kiểm tra được: ...". Start is disabled with the first failing text (Vietnamese); Focus shows it in `FocusView.preflight` (tooltip = full checklist). `INVALID_REASON` removed.
NOT verifiable: Multi-Output members, volume/mute, that call audio really reaches BlackHole.

## 3. Delete memory
`gui/memory_delete.py`. Button enabled only if the db file exists (default `PERSISTENT_DB`), the helper imports, and no session runs. Otherwise disabled with note: "Bộ nhớ lưu bền đang tắt, không có dữ liệu để xóa" (or running / helper missing). Click opens a confirm (file path, permanent physical delete of rows, file, -wal, -shm, cannot undo); Cancel deletes nothing. Result or failure is shown in `delete_note`. `PERSIST_TEXT` now says physical delete. `run_config` sets `memory_persistent=True` with the db path (PA field).

## 4. Debug drawer
`format_metrics` adds `Buffer: dropped_drafts=… · coalesced=… · overflow_critical=…` (N/A when absent; reads top level or `"buffer"`). `MainWindow._push_metrics` passes `runner.buffer.counters()` (PB API) as `"buffer"`.

## Files
New: `audio/diagnose.py` (96), `gui/memory_delete.py` (58), tests `test_preflight_ui_{routing,mini,delete_debug}.py`.
Edited: `gui/{mini_window 108, settings_panel 179, main_window 200, focus_view 90, debug_drawer, run_config}.py`, `audio/devices.py`, `tests/test_phase03_widgets_settings_panel.py` (new constructor args, diag text; old delete-callback test replaced), `tests/test_phase03_window_support.py` (GOOD now includes a Multi-Output Device, since it is a required check). Focus margins 8→6 px so the 420x250 minimum still holds with the preflight label.

## Commands
- `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_phase03_widgets_*.py tests/test_phase03_window_*.py tests/test_preflight_ui_*.py` → 52 passed, exit 0.
- compileall (AGENTS.md path list) exit 0. `git diff --check` exit 0.
- Pre-fix check (clean worktree of 9e24713 + new tests): routing and delete/debug test files fail at import (modules absent); `test_preflight_ui_mini.py` 3 failed (no `alert`). The Focus-reason and counters tests also depend on new code.
- No full suite, no benchmark, no audio, no Ollama.

## Limits
- Delete is enabled by file existence, even if the persistent checkbox is off (old data stays deletable). The env path `MAC_LIVE_TRANSLATOR_MEMORY_DB` is not considered.
- Error in Mini is cleared only by a new Start (no acknowledge button).
- Default-output check relies on PortAudio default; may lag a change in System Settings until restart.
- Not tested on a real Mac screen (Mini size/readability, focus stealing).
- `main_window.py` is exactly 200 lines; next change needs a split.
