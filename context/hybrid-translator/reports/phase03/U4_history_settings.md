# P03-U4: History view, Settings panel, Debug drawer

Branch `refactor/hybrid-translator`, base 6a1acab. Code commit: 0ca3a45 (report added after). Not pushed.

## Status

| Item | Status |
|------|--------|
| 1 HistoryView | DONE (timestamps: none, see limits) |
| 2 SettingsPanel | DONE |
| 3 DebugDrawer | DONE |
| Tests | DONE, 16 new, pass (verified in a clean worktree, see Commands) |

## API (all in `mac_live_translator/gui/`, GUI thread, use `UiState` read-only)

```python
# history_view.py (173 lines)
class HistoryView(QWidget):
    back_requested = Signal()
    def bind(self, ui_state) -> None
    def apply_change(self, change: HistoryChange) -> None   # incremental by model index
    def refresh_all(self) -> None                            # only search/mode change or session start
    def copy_all(self) -> None;  def copy_row(self, row: HistoryRow) -> None
    # widgets: search, mode_box (Both|EN|VI), list, jump_btn, note, back_btn, copy_all_btn

# settings_panel.py (154 lines)
class SettingsPanel(QWidget):
    settings_changed = Signal(dict)
    def __init__(self, devices_fn=default_devices, settings: QSettings | None = None, delete_cb=None)
    def values(self) -> dict    # input, output (device NAMES), mode hybrid|llm_only, session_memory,
                                # persistent_memory, font_size, show_en, always_on_top, mini_opacity, debug
    def valid(self) -> bool     # BlackHole 2ch in + physical out; window uses it to enable Start
    def set_running(self, running: bool) -> None
    def refresh_devices(self) -> None   # keeps choice by name
MIN_OPACITY = 0.35

# debug_drawer.py (60 lines)
class DebugDrawer(QWidget):
    def update_from(self, metrics_snapshot: dict) -> None   # coalesced, flush every 250 ms
def format_metrics(m: dict) -> str
```

Wiring for U3: `ui_change = ui.apply_event(...)`, then `history_view.apply_change(ui_change.history)`; call `refresh_all()` after `ui.start_session`. Call `debug.update_from(ui.metrics_snapshot())` on any event.

## Behaviour

- History: one `QListWidgetItem` plus row widget per row. `apply_change` handles `removed_front`, `inserted`, `updated` by model index (kept in a list of ints, so a late old final lands in place). With a search filter, only matching rows are inserted. Scroll position feeds `ui.history.set_at_bottom`; follow only when at bottom, else the "N mới bên dưới · Nhảy tới mới nhất" button. Incomplete rows start with the text marker `⚠ Chưa đầy đủ`. Pending/draft rows are never listed (`include_pending` is not used).
- Settings: devices from `audio.devices.devices()` (lazy import); stored by name. Persistent memory is off at launch and is not saved to QSettings (asked again each launch). It has a plain explanation and a delete button that only calls `delete_cb` (text says deletion is logical). Fast-only is not offered. `set_running(True)` disables input, output, mode, session and persistent memory, and shows a note that changes apply at the next Start; display options stay live. Prefs in QSettings: UI only.
- Debug: collapsed by default, text states the scope "applied in UI". None renders `N/A` through `fmt_seconds`.

## Files

New: `gui/history_view.py` 173, `gui/settings_panel.py` 154, `gui/debug_drawer.py` 60, `tests/test_phase03_widgets_history_view.py` 121, `tests/test_phase03_widgets_settings_panel.py` 129. No other file touched.

## Tests (each docstring says what it proves)

History: incremental append keeps row identity and emits no modelReset; late final in place and front trim with note; search (accent-insensitive) and mode, incremental insert under filter; copy row/all by mode; follow-bottom vs scrolled-away counter and jump; incomplete marker, draft absent.
Settings/Debug: persistent default OFF and no db file; device list and `valid()`; selection kept by name; missing BlackHole reported; emitted dict and QSettings contents; `set_running` lock; opacity floor; delete callback; N/A and scope label; collapsed and coalesced.

## Commands

- `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_phase03_widgets_history_*.py tests/test_phase03_widgets_settings_*.py tests/test_phase03_state_*.py` in the shared tree: exit 2, collection error. Cause: U3's uncommitted `window.py` imports `create_top_bar`, which U3's in-progress `top_bar.py` does not export yet. Not my files.
- Same command in a clean `git worktree` of 6a1acab plus my 5 files (repo `.venv` python, offscreen): 35 passed (16 mine, 19 state). Worktree removed.
- compileall on my 5 files: exit 0. `git diff --check`: exit 0.
- Not run: full suite, real app, real audio device list on hardware, real Mac visuals.

## Limits

- No timestamps: `HistoryRow` has no time field, so none are shown (no fake times). Add a time to `HistoryRow` in state to enable it.
- Row heights are set at insert/update and at width of that moment; no re-wrap on window resize (shortcut: refit in `resizeEvent` if needed).
- `_scrolled` also fires on programmatic scroll and on `refresh_all`, so a search change resets follow-bottom to true when the list is short.
- `valid()` is name-based (like `audio.devices` checks); it does not call `sd.check_*_settings`.
- Offscreen Qt only; no visual check on macOS.

## Blockers

None for my files. U3 must finish `top_bar.py` before the shared-tree test command can import `mac_live_translator.gui`.
