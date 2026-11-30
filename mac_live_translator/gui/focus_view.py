"""Focus mode view: header, caption, previous lines and the bottom bar. Draws what UiState says; owns no pipeline."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from mac_live_translator.gui.caption_widget import CaptionWidget
from mac_live_translator.gui.state.captions import CaptionView
from mac_live_translator.gui.top_bar import HeaderBar

PREVIOUS_LINES = 3


def separator() -> QFrame:
    line = QFrame()
    line.setObjectName("sep")
    line.setFixedHeight(1)
    return line


class FocusView(QWidget):
    def __init__(self, vi_px: int = 26) -> None:
        super().__init__()
        self.header = HeaderBar()
        self.alert = QLabel("")
        self.alert.setObjectName("alert")
        self.alert.setWordWrap(True)
        self.alert.setVisible(False)
        self.preflight = QLabel("")  # why Start is disabled (real device data). Vertical policy Ignored keeps the 420x250 minimum
        self.preflight.setObjectName("alert")
        self.preflight.setWordWrap(True)
        self.preflight.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        self.preflight.setMaximumHeight(48)
        self.preflight.setVisible(False)
        self.caption = CaptionWidget(vi_px)
        heading = QLabel("CÂU TRƯỚC · PREVIOUS")
        heading.setObjectName("sectionLabel")
        self.previous = QLabel("")
        self.previous.setObjectName("prevLine")
        self.previous.setWordWrap(True)
        self.freeze_btn, self.hide_en_btn = QPushButton("Freeze"), QPushButton("Ẩn EN")
        self.history_btn, self.debug_btn = QPushButton("History"), QPushButton("Debug ▸")
        for b in (self.freeze_btn, self.hide_en_btn, self.debug_btn):
            b.setCheckable(True)
        bottom = QHBoxLayout()
        bottom.addWidget(self.freeze_btn)
        bottom.addWidget(self.hide_en_btn)
        bottom.addWidget(self.history_btn)
        bottom.addStretch(1)
        bottom.addWidget(self.debug_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(6)
        lay.addWidget(self.header)
        lay.addWidget(self.alert)
        lay.addWidget(self.preflight)
        lay.addWidget(separator())
        lay.addWidget(self.caption, 1)
        lay.addWidget(separator())
        lay.addWidget(heading)
        lay.addWidget(self.previous)
        lay.addWidget(separator())
        lay.addLayout(bottom)

    def set_caption(self, view: CaptionView) -> None:
        self.caption.set_view(view)

    def set_previous(self, lines: list[str]) -> None:
        text = "\n".join(lines[-PREVIOUS_LINES:])
        if self.previous.text() != text:
            self.previous.setText(text)

    def set_banner(self, text: str) -> None:
        if self.alert.text() != text:
            self.alert.setText(text)
        self.alert.setVisible(bool(text))

    def set_preflight(self, text: str, details: str = "") -> None:
        self.preflight.setText(text)
        self.preflight.setToolTip(details)  # full checklist: Settings > diagnosis
        self.preflight.setVisible(bool(text))

    def set_frozen(self, frozen: bool) -> None:
        self.freeze_btn.setChecked(frozen)
        self.freeze_btn.setText("Resume" if frozen else "Freeze")

    def set_show_en(self, show: bool) -> None:
        self.hide_en_btn.setChecked(not show)
        self.hide_en_btn.setText("Hiện EN" if not show else "Ẩn EN")
        self.caption.set_show_en(show)
