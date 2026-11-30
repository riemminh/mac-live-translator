"""Mini mode: a small frameless floating window. Observes the same UiState; never starts audio."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizeGrip, QVBoxLayout, QWidget

from mac_live_translator.gui.caption_widget import CaptionWidget
from mac_live_translator.gui.state.captions import CaptionView

MIN_OPACITY = 0.4  # below this the text is hard to read
FLAGS = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint


class MiniWindow(QWidget):
    back_requested = Signal()
    pin_toggled = Signal(bool)

    def __init__(self, vi_px: int = 20) -> None:
        super().__init__(None, FLAGS)
        self.setObjectName("miniRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)  # showing/updating never takes focus
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)  # stays visible when the app is inactive
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowTitle("Mac Live Translator Mini")
        self.resize(420, 130)
        self.setMinimumSize(260, 90)
        self._drag: QPoint | None = None
        self.status = QLabel("● Local")
        self.pin_btn, self.back_btn = QPushButton("Pin"), QPushButton("↗ Focus")
        self.pin_btn.setCheckable(True)
        for b in (self.pin_btn, self.back_btn):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pin_btn.toggled.connect(self.set_pinned)
        self.back_btn.clicked.connect(self.back_requested)
        top = QHBoxLayout()
        top.addWidget(self.status, 1)
        top.addWidget(self.pin_btn)
        top.addWidget(self.back_btn)
        self.caption = CaptionWidget(vi_px)
        self.caption.state.setVisible(False)
        self.grip = QSizeGrip(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 4)
        lay.setSpacing(4)
        lay.addLayout(top)
        lay.addWidget(self.caption, 1)
        lay.addWidget(self.grip, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)

    @property
    def pinned(self) -> bool:
        return bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)

    def set_pinned(self, on: bool) -> None:
        if on == self.pinned:
            return
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)  # hides the window on Qt: show again without activating
        if was_visible:
            self.show()
        if self.pin_btn.isChecked() != on:
            self.pin_btn.setChecked(on)
        self.pin_toggled.emit(on)

    def set_opacity(self, value: float) -> None:
        self.setWindowOpacity(max(MIN_OPACITY, min(1.0, value)))

    def set_font_px(self, px: int) -> None:
        self.caption.set_font_px(px)

    def set_show_en(self, show: bool) -> None:
        self.caption.set_show_en(show)

    def set_caption(self, view: CaptionView) -> None:
        self.caption.set_view(view)

    def set_status(self, text: str) -> None:
        if self.status.text() != text:
            self.status.setText(text)

    def mousePressEvent(self, e) -> None:  # drag the frameless window by its background
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e) -> None:
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e) -> None:
        self._drag = None
