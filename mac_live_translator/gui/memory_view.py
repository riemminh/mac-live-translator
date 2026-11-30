"""Memory manager. SQLite, search and JSON work run off the Qt thread."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTabBar, QVBoxLayout, QWidget,
)

from mac_live_translator.config import Config
from mac_live_translator.gui.memory_workspace import MemoryWorkspace
from mac_live_translator.gui.state.history import fold
from mac_live_translator.memory import manage
from mac_live_translator.memory.entry import RANK, Entry

TABS = ("Session", "Persistent", "Preloaded")
PAGE = 100


class MemoryView(QDialog):
    def __init__(self, parent: QWidget, workspace: MemoryWorkspace, cfg: Config) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bộ nhớ dịch")
        self.resize(900, 500)
        self.workspace, self.cfg = workspace, cfg
        self.rows: list[Entry] = []
        self.page = 0
        self.future = None
        self.notice = ""
        self.tabs = QTabBar()
        for name in TABS:
            self.tabs.addTab(name)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Tìm tiếng Anh hoặc tiếng Việt")
        self.level = QComboBox()
        self.level.addItems(["Mọi mức xác minh", *RANK])
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["EN", "VI", "Nguồn", "Xác minh", "Phạm vi", "Loại", "Lượt dùng"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.status = QLabel()
        self.edit = QPushButton("Sửa / xác minh")
        self.delete = QPushButton("Xóa mục")
        self.clear = QPushButton("Xóa tất cả…")
        self.import_btn = QPushButton("Nhập JSON…")
        self.export_btn = QPushButton("Xuất JSON…")
        self.prev, self.next = QPushButton("‹"), QPushButton("›")
        self.page_label = QLabel()
        top, bottom = QHBoxLayout(), QHBoxLayout()
        top.addWidget(self.query, 1)
        top.addWidget(self.level)
        for widget in (self.edit, self.delete, self.clear, self.import_btn, self.export_btn, self.prev, self.page_label, self.next):
            bottom.addWidget(widget)
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addLayout(top)
        layout.addWidget(self.table, 1)
        layout.addLayout(bottom)
        layout.addWidget(self.status)
        self.search = QTimer(self, singleShot=True, interval=160)
        self.search.timeout.connect(self.refresh)
        self.poll = QTimer(self, interval=40)
        self.poll.timeout.connect(self._complete)
        self.tabs.currentChanged.connect(self.refresh)
        self.query.textChanged.connect(lambda: self.search.start())
        self.level.currentIndexChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self._buttons)
        self.prev.clicked.connect(lambda: self._render(self.page - 1))
        self.next.clicked.connect(lambda: self._render(self.page + 1))
        self.edit.clicked.connect(lambda: self._change(False))
        self.delete.clicked.connect(lambda: self._change(True))
        self.clear.clicked.connect(self._clear)
        self.import_btn.clicked.connect(self._import)
        self.export_btn.clicked.connect(self._export)
        self.refresh()
    @property
    def tab(self) -> str:
        return TABS[self.tabs.currentIndex()]
    def _submit(self, work: Callable, done: Callable) -> None:
        self._on_result = done
        self.future = self.workspace.tasks.submit(work)
        self.status.setText("Đang xử lý…")
        self.tabs.setEnabled(False)
        self._buttons()
        self.poll.start()
    def _complete(self) -> None:
        if not self.future.done():
            return
        self.poll.stop()
        future, self.future = self.future, None
        self.tabs.setEnabled(True)
        try:
            self._on_result(future.result())
        except Exception as exc:
            self.status.setText(str(exc))
        self._buttons()
    def refresh(self, *_: object) -> None:
        if self.future is not None:
            self.search.start()
            return
        tab, query, level = self.tab, fold(self.query.text().strip()), self.level.currentText()
        self.rows = []
        self._render(0)

        def load() -> tuple[list[Entry], int]:
            memory = self.workspace.for_config(self.cfg)
            rows = manage.entries(memory, tab) if memory else []
            return ([e for e in rows if (level not in RANK or e.level == level)
                     and (not query or query in fold(e.key.text) or query in fold(e.vi))], len(rows))

        def display(result: tuple[list[Entry], int]) -> None:
            self.rows, total = result
            note = "Bật lưu lâu dài trong Settings." if tab == "Persistent" and not self.cfg.memory_persistent else ""
            self.status.setText(" · ".join(filter(None, (f"{len(self.rows)} / {total} mục", note, self.notice, self.workspace.error))))
            self.notice = ""
            self._render(0)

        self._submit(load, display)
    def _render(self, page: int) -> None:
        self.page = page
        self.table.clearContents()
        shown = self.rows[page * PAGE:(page + 1) * PAGE]
        self.table.setRowCount(len(shown))
        for i, e in enumerate(shown):
            for j, value in enumerate((e.key.text, e.vi, e.origin, e.level, e.key.scope or "Chung", e.key.kind, str(e.hits))):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(i, j, item)
        self.page_label.setText(str(page + 1))
        self._buttons()
    def _buttons(self) -> None:
        ready = self.future is None
        selected = self.table.currentRow() >= 0 and bool(self.table.selectedItems())
        writable = self.tab != "Preloaded" and (self.tab != "Persistent" or self.cfg.memory_persistent)
        self.edit.setText("Tạo bản ghi đè" if self.tab == "Preloaded" else "Sửa / xác minh")
        self.edit.setEnabled(ready and selected)
        self.delete.setEnabled(ready and writable and selected)
        self.clear.setEnabled(ready and writable and self.cfg.memory_enabled)
        self.import_btn.setEnabled(ready and writable and self.cfg.memory_enabled)
        self.export_btn.setEnabled(ready and self.cfg.memory_enabled and (writable or self.tab == "Preloaded"))
        self.prev.setEnabled(ready and self.page > 0)
        self.next.setEnabled(ready and (self.page + 1) * PAGE < len(self.rows))
    def _mutate(self, operation: Callable, message: str) -> None:
        def done(result: object) -> None:
            self.notice = message.format(result)
            self.refresh()
        self._submit(operation, done)
    def _confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "Bộ nhớ dịch", text, defaultButton=QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
    def _change(self, delete: bool) -> None:
        tab, row = self.tab, self.rows[self.page * PAGE + self.table.currentRow()]
        vi, message = None, "Đã cập nhật."
        if delete:
            if not self._confirm("Xóa mục đã chọn?"):
                return
        else:
            vi, ok = QInputDialog.getMultiLineText(self, "Xác minh bản dịch", row.key.text, row.vi)
            if not ok or not self._confirm("Xác nhận bản dịch đã được bạn kiểm tra?"):
                return
            if (tab != "Persistent" and row.key.kind == "full" and self.cfg.memory_persistent
                    and self._confirm("Lưu bản đã xác minh vào Persistent Memory?")):
                tab, message = "Persistent", "Đã lưu vào Persistent Memory."
        self._mutate(lambda: manage.modify(self.workspace.memory, tab, row, vi), message)

    def _clear(self) -> None:
        tab = self.tab
        if self._confirm(f"Xóa toàn bộ {tab} Memory, kể cả các mục ngoài bộ lọc hiện tại?"):
            self._mutate(lambda: manage.clear(self.workspace.memory, tab), "Đã xóa.")

    def _export(self) -> None:
        tab = self.tab
        path, _ = QFileDialog.getSaveFileName(self, "Xuất toàn bộ tab dưới dạng JSON", "", "JSON (*.json)")
        if path:
            self._mutate(lambda: manage.export_file(self.workspace.memory, tab, path), "Đã xuất {} mục.")

    def _import(self) -> None:
        tab = self.tab
        path, _ = QFileDialog.getOpenFileName(self, "Nhập bộ nhớ", "", "JSON (*.json)")
        if not path:
            return

        def confirm(preview) -> None:
            if not preview.ok:
                self.status.setText(preview.errors[0])
                return
            info = f"{len(preview.entries)} hợp lệ, {len(preview.rejected)} bị từ chối, {preview.duplicates} trùng."
            if tab == "Session" and not self._confirm(info + " Nhập vào phiên?"):
                return
            verified = bool(preview.verified_requested) and self._confirm(
                info + " Bạn xác nhận đã kiểm tra mọi bản dịch được đánh dấu xác minh trong tệp?")
            if tab == "Persistent" and not verified:
                return
            self._mutate(lambda: manage.import_rows(self.workspace.memory, tab, preview, verified), "Đã nhập {} mục.")

        self._submit(lambda: manage.import_preview(self.workspace.memory, path), confirm)
