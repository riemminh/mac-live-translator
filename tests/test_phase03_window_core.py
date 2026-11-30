"""MainWindow: default view, size, start gating, single pipeline, freeze, error retention, settings."""

import subprocess
import sys

from tests.test_phase03_window_support import BAD, make_window, pump, select_devices, feed, qapp  # noqa: F401


def test_opens_in_focus_with_default_and_min_size(qapp, tmp_path):
    # proves: Focus is the default page, 680x440 default, window honours the 420x250 minimum and its content fits it
    win, _ = make_window(tmp_path)
    assert win.stack.currentWidget() is win.focus
    assert (win.width(), win.height()) == (680, 440)
    assert (win.minimumWidth(), win.minimumHeight()) == (420, 250)
    hint = win.minimumSizeHint()
    assert hint.width() <= 420 and hint.height() <= 250
    assert not win.drawer.body.isVisibleTo(win)  # debug closed by default


def test_start_disabled_with_message_on_invalid_settings(qapp, tmp_path):
    # proves: no BlackHole -> Start disabled, reason visible, start() never reaches the pipeline
    win, stub = make_window(tmp_path, devices=BAD)
    h = win.focus.header
    assert not h.start_btn.isEnabled()
    assert "BlackHole" in h.status.text()
    win.start()
    assert win.runner.starts == 0 and stub.calls == 0


def test_view_switches_never_start_second_pipeline(qapp, tmp_path):
    # proves: Focus -> Mini -> History -> Settings -> Focus keep ONE pipeline thread and one session
    win, stub = make_window(tmp_path)
    select_devices(win)
    win.start()
    pump(win, lambda: win.phase == "listening")
    win.show_mini()
    assert win.mini.isVisible() and not win.isVisible()
    win.show_focus()
    win.focus.history_btn.click()
    assert win.stack.currentWidget() is win.history
    win.history.back_requested.emit()
    win.focus.header.settings_btn.click()
    win.settings_page.back_btn.click()
    assert win.stack.currentWidget() is win.focus
    assert win.runner.starts == 1 and stub.calls == 1 and win.ui.session == 1
    win.stop()
    pump(win, lambda: win.phase == "stopped")


def test_freeze_holds_caption_but_events_keep_applying(qapp, tmp_path):
    # proves: Freeze holds the visible pair only; history keeps growing; Resume shows the newest pair
    win, _ = make_window(tmp_path)
    select_devices(win)
    win.start()
    pump(win, lambda: win.phase == "listening")
    feed(win, "english_final", id=1, text="Hello", latency=0.1)
    feed(win, "vietnamese_final", id=1, text="Xin chào", latency=0.2, revision=1)
    win.focus.freeze_btn.click()
    assert win.focus.freeze_btn.text() == "Resume"
    feed(win, "english_final", id=2, text="Bye", latency=0.1)
    feed(win, "vietnamese_final", id=2, text="Tạm biệt", latency=0.2, revision=1)
    assert win.focus.caption.vi.text() == "Xin chào"
    assert win.ui.snapshot().history_len == 2 and win.history.list.count() == 2
    win.focus.freeze_btn.click()
    assert win.focus.caption.vi.text() == "Tạm biệt"
    assert "Xin chào" in win.focus.previous.text()
    win.stop()
    pump(win, lambda: win.phase == "stopped")
    assert win.ui.snapshot().history_len == 2  # Stop keeps history until the next Start


def test_error_survives_stopped_until_restart(qapp, tmp_path):
    # proves: a fatal error is not overwritten by 'stopped'; banner stays; a new Start clears it
    from tests.test_phase03_window_support import Stub

    win, _ = make_window(tmp_path, stub=Stub([("raise", {})]))
    select_devices(win)
    win.start()
    pump(win, lambda: win.phase == "error")
    assert "Lỗi" in win.focus.header.status.text() and "boom" in win.focus.alert.text()
    win.drain()
    assert win.phase == "error" and win.focus.header.start_btn.isEnabled()
    win.runner._run_fn = lambda cfg, emit, stop, sid: stop.wait(5)
    win.start()
    assert win.phase == "loading" and not win.focus.alert.isVisibleTo(win) and win.ui.snapshot().error is None
    win.stop()
    pump(win, lambda: win.phase == "stopped")


def test_hide_en_font_and_pin_follow_settings(qapp, tmp_path):
    # proves: Hide EN, font size and Pin are applied through the settings panel to Focus and Mini
    from PySide6.QtCore import Qt

    win, _ = make_window(tmp_path)
    win.show()
    win.ui.start_session(1)
    win.ui.apply_event("english_final", {"id": 1, "text": "Hi", "session": 1, "latency": 0.1})
    win.ui.apply_event("vietnamese_final", {"id": 1, "text": "Chào", "session": 1, "latency": 0.1, "revision": 1})
    win._render_all()
    assert win.focus.caption.en.isVisibleTo(win.focus)
    win.focus.hide_en_btn.click()
    assert not win.focus.caption.en.isVisibleTo(win.focus) and not win.settings.show_en.isChecked()
    win.settings.font.setValue(24)
    assert win.focus.caption.vi_px == 24 and "24px" in win.focus.caption.vi.styleSheet()
    win.focus.header.pin_btn.click()
    assert win.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert win.mini.pinned
    win.close()


def test_metrics_missing_shows_na_not_zero(qapp, tmp_path):
    # proves: with no measurements the debug drawer shows N/A and never 0.00s
    win, _ = make_window(tmp_path)
    win.focus.debug_btn.click()
    win._push_metrics()
    win.drawer._flush()
    text = win.drawer.body.text()
    assert "N/A" in text and "0.00" not in text


def test_new_window_path_imports_no_copilot_or_cloud():
    # proves: importing and constructing the main window pulls in no anthropic/fastapi/copilot modules
    code = (
        "import os,sys;os.environ['QT_QPA_PLATFORM']='offscreen';"
        "from PySide6.QtWidgets import QApplication;a=QApplication([]);"
        "import ui;from mac_live_translator.gui.main_window import MainWindow;"
        "from PySide6.QtCore import QSettings;"
        "w=MainWindow(settings=QSettings('/tmp/p03u3.ini',QSettings.Format.IniFormat),devices_fn=lambda:[]);"
        "bad=[m for m in sys.modules if m.split('.')[0] in('anthropic','fastapi') or "
        "'copilot' in m or 'context_service' in m or 'understanding' in m or 'knowledge' in m];"
        "print('BAD',bad)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert "BAD []" in out.stdout, out.stdout + out.stderr
