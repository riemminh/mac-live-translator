"""Focus header: title, status dot + text, Start/Stop, Mini, Pin, Settings."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from mac_live_translator.gui.theme import PHASE_COLORS

PHASE_TEXT = {
    "idle": "Chưa chạy · Idle", "loading": "Đang tải mô hình · Loading", "listening": "Đang nghe · Listening",
    "stopping": "Đang dừng · Stopping", "stopped": "Đã dừng · Stopped", "error": "Lỗi · Error",
}


class HeaderBar(QWidget):
    start_clicked = Signal()
    stop_clicked = Signal()
    mini_clicked = Signal()
    pin_toggled = Signal(bool)
    settings_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.phase = "idle"
        title = QLabel("Mac Live Translator")
        title.setObjectName("title")
        self.mini_btn, self.pin_btn, self.settings_btn = QPushButton("Mini"), QPushButton("Pin"), QPushButton("⚙")
        self.pin_btn.setCheckable(True)
        self.settings_btn.setAccessibleName("Settings")
        self.mini_btn.clicked.connect(self.mini_clicked)
        self.pin_btn.toggled.connect(self.pin_toggled)
        self.settings_btn.clicked.connect(self.settings_clicked)
        top = QHBoxLayout()
        top.addWidget(title, 1)
        for b in (self.mini_btn, self.pin_btn, self.settings_btn):
            top.addWidget(b)
        self.dot, self.status = QLabel("●"), QLabel()
        self.status.setWordWrap(True)
        self.start_btn, self.stop_btn = QPushButton("▶ Start"), QPushButton("■ Stop")
        self.start_btn.setObjectName("startBtn")
        self.stop_btn.setObjectName("stopBtn")
        self.start_btn.clicked.connect(self.start_clicked)
        self.stop_btn.clicked.connect(self.stop_clicked)
        row = QHBoxLayout()
        row.addWidget(self.dot)
        row.addWidget(self.status, 1)
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(top)
        lay.addLayout(row)
        self.set_phase("idle")

    def set_phase(self, phase: str, detail: str = "") -> None:
        """Show the phase as colour dot and text. Start is enabled only when idle, stopped or error."""
        self.phase = phase
        if not detail and self._blocked and phase in ("idle", "stopped"):
            detail = self._reason
        text = PHASE_TEXT[phase] + (f" — {detail}" if detail else "")
        self.status.setText(text)
        self.status.setToolTip(text)
        self.dot.setStyleSheet(f"color: {PHASE_COLORS[phase]}; font-size: 14px;")
        self.stop_btn.setEnabled(phase in ("loading", "listening"))
        self.start_btn.setEnabled(phase in ("idle", "stopped", "error") and not self._blocked)

    _blocked, _reason = False, ""

    def set_start_blocked(self, blocked: bool, reason: str = "") -> None:
        """Disable Start while settings are invalid; the reason is shown as tooltip and in the status line."""
        self._blocked, self._reason = blocked, reason
        self.start_btn.setToolTip(reason if blocked else "")
        self.set_phase(self.phase)
