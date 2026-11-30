"""Offscreen check: the new window path loads no cloud/legacy modules, opens no socket, creates no db file.

    QT_QPA_PLATFORM=offscreen uv run --locked python -m benchmarks.ui_imports_check
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile

conns: list[object] = []
_orig = socket.socket.connect


def _spy(self, addr, *a, **k):  # records every connect attempt, then lets it proceed
    conns.append(addr)
    return _orig(self, addr, *a, **k)


socket.socket.connect = _spy  # type: ignore[method-assign]

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from mac_live_translator.gui.main_window import MainWindow  # noqa: E402

d = tempfile.mkdtemp()
w = MainWindow(settings=QSettings(d + "/s.ini", QSettings.IniFormat))
w.show()
app.processEvents()
BAD_ROOTS = ("anthropic", "fastapi", "uvicorn", "httpx", "requests")
BAD_PARTS = ("copilot", "understanding", "context_service", "mac_live_translator.knowledge", "mac_live_translator.meeting")
bad = [m for m in sys.modules if m.split(".")[0] in BAD_ROOTS or any(p in m for p in BAD_PARTS)]
print("forbidden modules loaded:", bad)
print("socket connects:", conns)
print("files in settings dir:", sorted(os.listdir(d)), "| persistent default:", w.settings.persistent.isChecked())
sys.exit(1 if bad or conns or w.settings.persistent.isChecked() else 0)
