"""Main window: Focus / History / Settings views over ONE UiState and ONE pipeline owner (SessionRunner)."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from mac_live_translator.gui.debug_drawer import DebugDrawer
from mac_live_translator.gui.focus_view import FocusView
from mac_live_translator.gui.history_view import HistoryView
from mac_live_translator.gui.mini_window import MiniWindow
from mac_live_translator.config import Config
from mac_live_translator.gui.memory_view import MemoryView
from mac_live_translator.gui.run_config import config_from_values, memory_options
from mac_live_translator.gui.session_runner import SessionRunner
from mac_live_translator.gui.settings_page import SettingsPage
from mac_live_translator.gui.settings_panel import SettingsPanel
from mac_live_translator.gui.state import UiState
from mac_live_translator.gui.theme import DARK_THEME_QSS

DRAIN_MS = 50
METRICS_MS = 250  # <= 4 Hz


class MainWindow(QMainWindow):
    def __init__(self, runner: SessionRunner | None = None, settings: QSettings | None = None,
                 devices_fn: Callable[[], list[dict]] | None = None,
                 config_factory: Callable[[dict[str, Any]], Any] = config_from_values) -> None:
        super().__init__()
        self.setWindowTitle("Mac Live Translator")
        self.resize(680, 440)
        self.setMinimumSize(420, 250)
        self.setStyleSheet(DARK_THEME_QSS)
        self.ui = UiState()
        self.runner = runner or SessionRunner()
        self._config_factory = config_factory
        self.phase = "idle"
        self.focus = FocusView()
        self.history = HistoryView()
        self.history.bind(self.ui)
        kwargs = {"devices_fn": devices_fn} if devices_fn else {}
        self.settings = SettingsPanel(settings=settings, **kwargs)
        self.settings_page = SettingsPage(self.settings)
        self.settings.memory_workspace = self.runner.memory
        self.drawer = DebugDrawer()
        self.drawer.toggle.setVisible(False)  # opened from the Focus bottom bar
        self.mini = MiniWindow()
        self.stack = QStackedWidget()
        for page in (self.focus, self.history, self.settings_page):
            self.stack.addWidget(page)
        root = QWidget()
        root.setObjectName("rootWidget")
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack, 1)
        lay.addWidget(self.drawer)
        self.setCentralWidget(root)
        self._connect()
        self._apply_settings(self.settings.values())
        self._render_all()
        self._drain_timer, self._metrics_timer = QTimer(self), QTimer(self)
        self._drain_timer.timeout.connect(self.drain)
        self._metrics_timer.timeout.connect(self._push_metrics)
        self._drain_timer.start(DRAIN_MS)
        self._metrics_timer.start(METRICS_MS)
    def _connect(self) -> None:
        h = self.focus.header
        h.start_clicked.connect(self.start)
        h.stop_clicked.connect(self.stop)
        h.mini_clicked.connect(self.show_mini)
        h.pin_toggled.connect(self.settings.on_top.setChecked)  # one pin state, applied via settings_changed
        h.settings_clicked.connect(lambda: self.stack.setCurrentWidget(self.settings_page))
        self.focus.freeze_btn.toggled.connect(self._freeze)
        self.focus.hide_en_btn.toggled.connect(lambda hidden: self.settings.show_en.setChecked(not hidden))
        self.focus.history_btn.clicked.connect(lambda: self.stack.setCurrentWidget(self.history))
        self.focus.debug_btn.toggled.connect(self.settings.debug.setChecked)
        self.history.back_requested.connect(self.show_focus)
        self.settings_page.back_btn.clicked.connect(self.show_focus)
        self.settings_page.memory_btn.clicked.connect(self.show_memory)
        self.settings.settings_changed.connect(self._apply_settings)
        self.mini.back_requested.connect(self.show_focus)
        self.mini.pin_toggled.connect(self.settings.on_top.setChecked)

    # --- views (never touch the pipeline) ---------------------------------
    def show_focus(self) -> None:
        self.mini.hide()
        self.stack.setCurrentWidget(self.focus)
        self.show(); self.raise_()
    def show_memory(self) -> None:
        cfg = Config(-1, "", -1, "", **memory_options(self.settings.values()))
        dialog = MemoryView(self, self.runner.memory, cfg)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
    def show_mini(self) -> None:
        self.mini.set_caption(self.ui.snapshot().caption)
        self.mini.show(); self.hide()  # WA_ShowWithoutActivating: no focus change
    def _freeze(self, on: bool) -> None:
        (self.ui.freeze if on else self.ui.resume)()
        self._render_all()
    def _apply_settings(self, v: dict[str, Any]) -> None:
        px = int(v["font_size"])
        self.focus.caption.set_font_px(px)
        self.mini.set_font_px(max(14, round(px * 0.75)))
        self.mini.set_show_en(v["show_en"])
        pin = bool(v["always_on_top"])
        if bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) != pin:
            was_visible = self.isVisible()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pin)
            if was_visible:
                self.show()
        self.mini.set_pinned(pin)
        self.focus.header.pin_btn.setChecked(pin)
        self.mini.set_opacity(v["mini_opacity"])
        self.drawer.toggle.setChecked(v["debug"])
        self.focus.debug_btn.setChecked(v["debug"])
        self.focus.set_show_en(v["show_en"])
        reason = self.settings.block_reason()
        self.focus.header.set_start_blocked(bool(reason), reason)
        self.focus.set_preflight("✖ " + reason if reason else "", "\n".join(self.settings.report().lines()))

    # --- session ----------------------------------------------------------
    def start(self) -> None:
        if self.phase in ("loading", "listening", "stopping") or not self.settings.valid():
            return
        values = self.settings.values()  # snapshot: edits made during the run apply to the next Start
        sid = self.runner.start(lambda: self._config_factory(values),
                                bool(values.get("session_logging")), bool(values.get("session_logging_transcripts")))
        if sid is None:
            return
        self.ui.start_session(sid)
        self.history.refresh_all()
        self.settings.set_running(True)
        self._set_phase("loading")
        self._render_all()
    def stop(self) -> None:
        if self.phase in ("loading", "listening"):
            self.runner.stop()
            self._set_phase("stopping")
    def drain(self) -> None:
        """Apply buffered pipeline events on the GUI thread, then redraw once."""
        events = self.runner.buffer.drain()
        if not events:
            return
        caption = banner = hist = False; applied = None
        for kind, data in events:
            change = self.ui.apply_event(kind, data)
            if change.discarded:
                continue
            if change.caption:
                applied = (kind, data)
            elif change.banner or change.status or change.history.inserted or change.history.updated:
                self.runner.log_applied(kind, data)
            caption, banner = caption or change.caption, banner or change.banner or change.status
            if change.history.inserted or change.history.updated or change.history.removed_front:
                self.history.apply_change(change.history)
                hist = True
            if kind == "status" and str(data.get("text", "")).startswith("Listening") and self.phase == "loading":
                self._set_phase("listening")
            elif kind == "stopped":
                self.settings.set_running(False)
                self._set_phase("error" if self.ui.snapshot().error else "stopped")
        if caption:
            self._render_caption()
            if applied:
                self.runner.log_applied(*applied, self.ui.snapshot().caption)  # after render: the time it became visible
        if hist:
            self._render_previous()
        if banner:
            self._set_banner(self.ui.snapshot().banner)
    def _set_phase(self, phase: str) -> None:
        self.phase = phase
        err = self.ui.snapshot().error
        self.focus.header.set_phase(phase, err[:80] if phase == "error" and err else "")
        self.mini.set_status("● " + phase)

    def _render_caption(self) -> None:
        view = self.ui.snapshot().caption
        self.focus.set_caption(view); self.mini.set_caption(view)
    def _set_banner(self, text: str) -> None:
        self.focus.set_banner(text); self.mini.set_alert(text)  # errors/warnings stay visible in Mini until restart or acknowledged
    def _render_previous(self) -> None:
        cur = self.ui.snapshot().caption.pair_id
        self.focus.set_previous([r.vi for _, r in self.ui.history_view() if r.vi and r.seg_id != cur])
    def _render_all(self) -> None:
        snap = self.ui.snapshot()
        self._render_caption(); self._render_previous(); self._set_banner(snap.banner); self.focus.set_frozen(snap.frozen)

    def _push_metrics(self) -> None:
        if self.drawer.toggle.isChecked():
            self.drawer.update_from({**self.ui.metrics_snapshot(), "buffer": self.runner.buffer.counters(),
                                     "source": self.ui.snapshot().caption.tier})

    def closeEvent(self, event) -> None:
        self.runner.stop()
        self.runner.close_logger("quit")
        self.runner.close_memory_when_stopped()
        self.mini.close()
        super().closeEvent(event)
