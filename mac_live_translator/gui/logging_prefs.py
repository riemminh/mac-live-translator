"""Settings group for opt-in Live Session Logging (both switches default OFF)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from mac_live_translator.pipeline.session_logger import DEFAULT_LOG_DIR

OpenFn = Callable[[Path], Any]
SaveFn = Callable[[QWidget, str], str]


def default_open_folder(path: Path) -> bool:
    path.mkdir(parents=True, exist_ok=True)
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def default_save_file(parent: QWidget, suggested: str) -> str:
    dest, _ = QFileDialog.getSaveFileName(parent, "Export Latest Session Log", suggested, "JSONL (*.jsonl)")
    return dest


def latest_log_file(log_dir: Path) -> Path | None:
    if not log_dir.is_dir():
        return None
    files = [p for p in log_dir.glob("session_*.jsonl") if p.is_file()]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


class LoggingPrefs(QWidget):
    """Opt-in session logging controls; defaults OFF on every launch."""

    def __init__(self, log_dir: Path = DEFAULT_LOG_DIR, open_fn: OpenFn = default_open_folder,
                 save_fn: SaveFn = default_save_file) -> None:
        super().__init__()
        self._log_dir, self._open_fn, self._save_fn = Path(log_dir), open_fn, save_fn
        self.enable_logging = QCheckBox("Enable Session Logging (mặc định tắt)")
        self.enable_logging.setChecked(False)
        self.include_transcripts = QCheckBox("Include EN/VI Transcripts (mặc định tắt)")
        self.include_transcripts.setChecked(False)
        self.include_transcripts.setEnabled(False)
        self.open_folder_btn = QPushButton("Open Logs Folder")
        self.export_btn = QPushButton("Export Latest Log")
        self.note = QLabel()
        self.note.setWordWrap(True)
        btns = QHBoxLayout()
        btns.setContentsMargins(0, 0, 0, 0)
        btns.addWidget(self.open_folder_btn)
        btns.addWidget(self.export_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.enable_logging)
        lay.addWidget(self.include_transcripts)
        lay.addLayout(btns)
        lay.addWidget(self.note)
        self.enable_logging.toggled.connect(self._sync_transcript_enabled)
        self.open_folder_btn.clicked.connect(self.open_logs_folder)
        self.export_btn.clicked.connect(self.export_latest_log)

    def _sync_transcript_enabled(self, on: bool) -> None:
        self.include_transcripts.setEnabled(on and self.enable_logging.isEnabled())
        if not on:
            self.include_transcripts.setChecked(False)

    def signals(self) -> list:
        return [self.enable_logging.toggled, self.include_transcripts.toggled]

    def values(self) -> dict[str, Any]:
        on = self.enable_logging.isChecked()
        return {"session_logging": on, "session_logging_transcripts": on and self.include_transcripts.isChecked()}

    def set_running(self, running: bool) -> None:
        self.enable_logging.setEnabled(not running)
        self.include_transcripts.setEnabled((not running) and self.enable_logging.isChecked())

    def open_logs_folder(self) -> None:
        self._open_fn(self._log_dir)

    def export_latest_log(self) -> None:
        latest = latest_log_file(self._log_dir)
        if latest is None:
            self.note.setText("Chưa có file log.")
            return
        dest = self._save_fn(self, str(self._log_dir / latest.name))
        if not dest:
            return
        shutil.copy2(latest, dest)
        self.note.setText(f"Đã xuất: {Path(dest).name}")
