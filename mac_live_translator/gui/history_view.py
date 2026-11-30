"""History view: bounded list of confirmed EN/VI pairs, updated incrementally from HistoryChange."""

from __future__ import annotations

import time
from bisect import bisect_left

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)

from mac_live_translator.gui.state.history import HistoryChange, HistoryModel, HistoryRow, fold

MODES = ("Both", "EN", "VI")
INCOMPLETE_MARK = "⚠ Chưa đầy đủ"  # text marker, so the state is not shown by colour alone
BOTTOM_SLACK = 4  # px


def row_text(row: HistoryRow, mode: str) -> str:
    """Visible text of a row for one language mode (timestamp is added by RowWidget only; copy text has none)."""
    parts = ([row.en] if mode in ("EN", "Both") else []) + ([row.vi] if mode in ("VI", "Both") else [])
    return "\n".join(p for p in parts if p)


class RowWidget(QWidget):
    def __init__(self, row: HistoryRow, mode: str, on_copy) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.copy_btn = QPushButton("Sao chép")
        self.copy_btn.setFixedWidth(84)
        self.copy_btn.clicked.connect(lambda: on_copy(self.row))
        lay.addWidget(self.text, 1)
        lay.addWidget(self.copy_btn, 0, Qt.AlignTop)
        self.set_row(row, mode)

    def set_row(self, row: HistoryRow, mode: str) -> None:
        self.row = row
        body = row_text(row, mode)
        if row.ts is not None:
            body = time.strftime("%H:%M", time.localtime(row.ts)) + "  " + body
        self.text.setText((INCOMPLETE_MARK + "\n" + body) if row.state == "incomplete" else body)


class HistoryView(QWidget):
    back_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._ui = None
        self._idx: list[int] = []  # model index of each visible list item, ascending
        self.mode = "Both"
        self.query = ""
        top = QHBoxLayout()
        self.back_btn = QPushButton("← Quay lại")
        self.back_btn.clicked.connect(self.back_requested)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm kiếm…")
        self.mode_box = QComboBox()
        self.mode_box.addItems(MODES)
        self.copy_all_btn = QPushButton("Sao chép tất cả")
        for w in (self.back_btn, self.search, self.mode_box, self.copy_all_btn):
            top.addWidget(w, 1 if w is self.search else 0)
        self.note = QLabel("Các dòng cũ nhất đã bị xóa (giới hạn bộ nhớ).")
        self.note.setVisible(False)
        self.list = QListWidget()
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.jump_btn = QPushButton()
        self.jump_btn.setVisible(False)
        lay = QVBoxLayout(self)
        for item in (top, self.note, self.list, self.jump_btn):
            lay.addLayout(item) if isinstance(item, QHBoxLayout) else lay.addWidget(item)
        self.search.textChanged.connect(self._filter_changed)
        self.mode_box.currentTextChanged.connect(self._filter_changed)
        self.copy_all_btn.clicked.connect(self.copy_all)
        self.jump_btn.clicked.connect(self._jump)
        self.list.verticalScrollBar().valueChanged.connect(self._scrolled)

    # --- public API -------------------------------------------------
    def bind(self, ui_state) -> None:
        self._ui = ui_state
        self.refresh_all()

    def refresh_all(self) -> None:
        """Full rebuild: only for search/mode change or session start."""
        self.list.clear()
        self._idx = []
        if self._ui is None:
            return
        for i, row in self._ui.history_view(self.query, self.mode):
            self._insert_item(len(self._idx), i, row)
        self._after_change(scroll=True)

    def apply_change(self, change: HistoryChange) -> None:
        ui = self._ui
        if ui is None:
            return
        if change.removed_front:
            n = bisect_left(self._idx, change.removed_front)
            for _ in range(n):
                self.list.takeItem(0)
            self._idx = [i - change.removed_front for i in self._idx[n:]]
        rows = ui.history.rows
        for i in change.inserted:
            self._idx = [j + 1 if j >= i else j for j in self._idx]
            if self._matches(rows[i]):
                self._insert_item(bisect_left(self._idx, i), i, rows[i])
        for i in change.updated:
            pos = bisect_left(self._idx, i)
            here = pos < len(self._idx) and self._idx[pos] == i
            if here and self._matches(rows[i]):
                self._set_item(pos, rows[i])
            elif here:
                self.list.takeItem(pos)
                del self._idx[pos]
            elif self._matches(rows[i]):
                self._insert_item(pos, i, rows[i])
        self._after_change(scroll=ui.history.follow_bottom)

    def copy_all(self) -> None:
        rows = [r for _, r in self._ui.history_view(self.query, self.mode)] if self._ui else []
        QApplication.clipboard().setText(HistoryModel.copy_text(rows, self.mode))

    def copy_row(self, row: HistoryRow) -> None:
        QApplication.clipboard().setText(HistoryModel.copy_text([row], self.mode))

    # --- internals --------------------------------------------------
    def _matches(self, row: HistoryRow) -> bool:
        q = fold(self.query.strip())
        return not q or q in fold({"EN": row.en, "VI": row.vi}.get(self.mode, row.en + "\n" + row.vi))

    def _insert_item(self, pos: int, model_idx: int, row: HistoryRow) -> None:
        item = QListWidgetItem()
        self.list.insertItem(pos, item)
        self._idx.insert(pos, model_idx)
        self.list.setItemWidget(item, RowWidget(row, self.mode, self.copy_row))
        self._fit(item)

    def _set_item(self, pos: int, row: HistoryRow) -> None:
        item = self.list.item(pos)
        self.list.itemWidget(item).set_row(row, self.mode)
        self._fit(item)

    def _fit(self, item: QListWidgetItem) -> None:
        w = self.list.itemWidget(item)
        width = max(self.list.viewport().width(), 200)
        w.setFixedWidth(width)
        item.setSizeHint(QSize(width, max(w.sizeHint().height(), w.layout().heightForWidth(width), 36)))

    def _after_change(self, scroll: bool) -> None:
        h = self._ui.history
        self.note.setVisible(h.oldest_removed > 0)
        self.jump_btn.setVisible(h.new_below > 0)
        self.jump_btn.setText(f"{h.new_below} mới bên dưới · Nhảy tới mới nhất")
        if scroll:
            self.list.scrollToBottom()

    def _filter_changed(self, _text: str = "") -> None:
        self.query, self.mode = self.search.text(), self.mode_box.currentText()
        self.refresh_all()

    def _scrolled(self, value: int) -> None:
        if self._ui is not None:
            bar = self.list.verticalScrollBar()
            self._ui.history.set_at_bottom(value >= bar.maximum() - BOTTOM_SLACK)
            self._after_change(scroll=False)

    def _jump(self) -> None:
        if self._ui is not None:
            self._ui.history.jump_to_latest()
            self._after_change(scroll=True)
