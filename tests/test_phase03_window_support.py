"""Shared helpers for Phase 03 window tests (offscreen Qt). Contains no tests."""

from __future__ import annotations

import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.main_window import MainWindow
from mac_live_translator.gui.session_runner import SessionRunner

GOOD = [
    {"name": "BlackHole 2ch", "max_input_channels": 2, "max_output_channels": 2},
    {"name": "Headphones", "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Multi-Output Device", "max_input_channels": 0, "max_output_channels": 2},
]
BAD = [{"name": "Built-in Mic", "max_input_channels": 1, "max_output_channels": 0}]


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


class Stub:
    """Stands in for the pipeline: counts runs, emits scripted events, waits for stop."""

    def __init__(self, script=None) -> None:
        self.calls = 0
        self.script = script or []
        self.release = threading.Event()

    def __call__(self, cfg, emit, stop, sid) -> None:
        self.calls += 1
        emit("status", {"text": "Listening — test", "session": sid})
        for kind, data in self.script:
            emit(kind, {**data, "session": sid})
        if self.script and self.script[-1][0] == "raise":
            raise RuntimeError("boom")
        stop.wait(5)


def make_window(tmp_path, devices=GOOD, stub: Stub | None = None) -> tuple[MainWindow, Stub]:
    stub = stub or Stub()
    qs = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    win = MainWindow(runner=SessionRunner(stub), settings=qs, devices_fn=lambda: devices,
                     config_factory=lambda values: object())
    return win, stub


def pump(win: MainWindow, until, tries: int = 200) -> None:
    """Drain events until `until()` is true (events come from the pipeline thread)."""
    import time

    for _ in range(tries):
        win.drain()
        QApplication.processEvents()
        if until():
            return
        time.sleep(0.01)
    raise AssertionError("condition not reached")


def select_devices(win: MainWindow) -> None:
    win.settings.input_box.setCurrentIndex(win.settings.input_box.findText("BlackHole 2ch"))
    win.settings.output_box.setCurrentIndex(win.settings.output_box.findText("Headphones"))


def feed(win: MainWindow, kind: str, **data) -> None:
    win.runner.buffer.put(kind, {"session": win.ui.session, **data})
    win.drain()
