"""Caption region: large Vietnamese, smaller English, a text label for the caption state."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from mac_live_translator.gui.state.captions import CaptionView
from mac_live_translator.gui.theme import EN_COLOR, VI_COLOR, caption_style

STATE_TEXT = {"draft": "Provisional", "stable": "Stable", "final": "Final", "incomplete": "Incomplete"}
STATE_EXPLAIN = {"draft": "Tạm thời", "stable": "Ổn định", "final": "Hoàn tất", "incomplete": "Chưa đủ ý"}
EN_RATIO = 0.55  # English size relative to Vietnamese; clamped to 14-15px at default sizes


def state_text(vi_status: str) -> str:
    return f"{STATE_TEXT[vi_status]} · {STATE_EXPLAIN[vi_status]}" if vi_status in STATE_TEXT else ""


class CaptionWidget(QScrollArea):
    """Word-wrapped caption that scrolls when long. Text is only set when it changed (no flicker)."""

    def __init__(self, vi_px: int = 26) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(8)
        self.vi = QLabel("")
        self.en = QLabel("")
        self.pending = QLabel("")
        self.state = QLabel("")
        self.state.setObjectName("stateLabel")
        self.state.setAlignment(Qt.AlignmentFlag.AlignRight)
        for w in (self.vi, self.en, self.pending):
            w.setWordWrap(True)
            w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            w.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            lay.addWidget(w)
        lay.addWidget(self.state)
        lay.addStretch(1)
        self.setWidget(body)
        self.show_en = True
        self.vi_px = 0
        self.set_font_px(vi_px)

    def set_font_px(self, vi_px: int) -> None:
        if vi_px == self.vi_px:
            return
        self.vi_px = vi_px
        en_px = max(14, min(15, round(vi_px * EN_RATIO)))
        self.vi.setStyleSheet(caption_style(vi_px, VI_COLOR, True))
        self.en.setStyleSheet(caption_style(en_px, EN_COLOR, False))
        self.pending.setStyleSheet(caption_style(en_px - 1, "#7d889a", False))

    def set_show_en(self, show: bool) -> None:
        self.show_en = show
        self.en.setVisible(show and bool(self.en.text()))
        self.pending.setVisible(show and bool(self.pending.text()))

    def set_view(self, view: CaptionView) -> None:
        self._set(self.vi, view.pair_vi)
        self._set(self.en, view.pair_en)
        self._set(self.pending, f"Đang nghe tiếp: {view.pending_en}" if view.pending_en else "")
        self._set(self.state, state_text(view.vi_status))
        self.en.setVisible(self.show_en and bool(view.pair_en))
        self.pending.setVisible(self.show_en and bool(view.pending_en))
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum()) if bar.maximum() else None  # long text: keep the newest words visible

    @staticmethod
    def _set(label: QLabel, text: str) -> None:
        if label.text() != text:
            label.setText(text)
