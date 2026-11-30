"""Mini mode shows errors and warnings as text with a marker; focus is never taken (offscreen Qt)."""

from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.mini_window import MiniWindow
from tests.test_phase03_window_support import feed, make_window, qapp, select_devices, Stub  # noqa: F401


def test_mini_alert_shows_text_hides_when_empty_and_does_not_activate(qapp):
    # proves (fails pre-fix: no MiniWindow.alert/set_alert): text + marker visible at Mini size, no focus change
    m = MiniWindow()
    m.show()
    m.set_alert("⛔ Lỗi: Ollama không chạy")
    assert m.alert.isVisible() and "⛔ Lỗi" in m.alert.text()
    assert m.height() >= m.minimumSizeHint().height() and not m.isActiveWindow()
    m.set_alert("")
    assert not m.alert.isVisible()
    m.set_alert("⚠ " + "x" * 500)
    assert len(m.alert.text()) <= 221 and m.alert.toolTip().endswith("x" * 500)


def test_error_stays_in_mini_after_stopped_and_clears_on_restart(qapp, tmp_path):
    # proves (fails pre-fix): a fatal error is not overwritten by 'stopped' and is visible in Mini
    win, _ = make_window(tmp_path, stub=Stub())
    select_devices(win)
    win.start()
    win.mini.show()
    feed(win, "error", text="Whisper lỗi", fatal=True)
    assert "⛔ Lỗi: Whisper lỗi" in win.mini.alert.text()
    feed(win, "stopped")
    assert "⛔ Lỗi: Whisper lỗi" in win.mini.alert.text() and win.mini.alert.isVisible()
    assert win.ui.snapshot().error == "Whisper lỗi"
    win.runner.stop(); win.runner.join(2.0)
    win.start()  # new session clears the previous error
    QApplication.processEvents()
    assert "Whisper lỗi" not in win.mini.alert.text()
    win.runner.stop(); win.runner.join(2.0)


def test_warnings_reach_mini(qapp, tmp_path):
    # proves (fails pre-fix): skipped / delayed / health / incomplete show in Mini from the UiState banner
    win, _ = make_window(tmp_path)
    select_devices(win)
    win.start()
    feed(win, "translation_skipped", reason="quá tải")
    feed(win, "translation_delayed")
    feed(win, "health", dropped={"audio": 3, "translation": 0}, translation_backlog=5)
    t = win.mini.alert.text()
    assert "⚠ Bỏ qua 1 câu (quá tải)" in t and "⏳ Dịch chậm: 1" in t and "⚠ Rớt audio: 3" in t and "Hàng đợi: 5" in t
    win.runner.stop(); win.runner.join(2.0)
