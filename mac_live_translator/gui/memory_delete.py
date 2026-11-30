"""Delete-saved-memory logic for the Settings panel. Calls memory.admin.clear_persistent_db; never fakes a delete."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import QMessageBox, QWidget

OFF_NOTE = "Bộ nhớ lưu bền đang tắt, không có dữ liệu để xóa"
RUNNING_NOTE = "Đang chạy: dừng phiên trước khi xóa dữ liệu đã lưu."
NO_HELPER_NOTE = "Chức năng xóa chưa có trong bản này, không có gì bị xóa."
ClearFn = Callable[[str], object]
ConfirmFn = Callable[[QWidget, str], bool]


def default_clear_fn() -> ClearFn | None:
    try:
        from mac_live_translator.memory.admin import clear_persistent_db
    except ImportError:
        return None
    return clear_persistent_db


def delete_state(path: Path | None, running: bool, clear_fn: ClearFn | None) -> tuple[bool, str]:
    """(button enabled, explanation). Enabled only when a saved memory file exists and no session is running."""
    if clear_fn is None:
        return False, NO_HELPER_NOTE
    if path is None or not path.is_file():
        return False, OFF_NOTE
    if running:
        return False, RUNNING_NOTE
    return True, f"Dữ liệu đã lưu: {path}"


def confirm_text(path: Path) -> str:
    return (f"Xóa toàn bộ bộ nhớ dịch đã lưu?\n\nFile: {path}\n\nXóa VĨNH VIỄN (vật lý): mọi cặp câu EN→VI trong file, "
            "sau đó xóa luôn file và file phụ -wal/-shm. Không hoàn tác được. Không đụng tới dữ liệu khác.")


def ask_yes_no(parent: QWidget, text: str) -> bool:
    box = QMessageBox.question(parent, "Xóa dữ liệu đã lưu", text, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                               QMessageBox.StandardButton.Cancel)
    return box == QMessageBox.StandardButton.Yes


def run_delete(parent: QWidget, path: Path, clear_fn: ClearFn, confirm: ConfirmFn = ask_yes_no) -> str:
    """Confirm, then clear. Returns the message to show. Cancel deletes nothing."""
    if not confirm(parent, confirm_text(path)):
        return "Đã hủy, không xóa gì."
    return delete_message(clear_fn(str(path)))


def delete_async(workspace, path: Path, clear_fn: ClearFn):
    def delete() -> str:
        workspace.close_saved_store()
        return delete_message(clear_fn(str(path)))

    return workspace.tasks.submit(delete)


def delete_message(result: object) -> str:
    if getattr(result, "ok", False):
        return f"Đã xóa: {getattr(result, 'rows_deleted', 0)} mục, {getattr(result, 'files_removed', 0)} file."
    return f"Xóa thất bại: {getattr(result, 'error', 'lỗi không rõ')}"
