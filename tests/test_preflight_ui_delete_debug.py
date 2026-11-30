"""Delete-memory button, start-blocked reason in Focus, debug drawer buffer counters."""

from PySide6.QtCore import QSettings

from mac_live_translator.gui.debug_drawer import format_metrics
from mac_live_translator.gui.memory_delete import OFF_NOTE
from mac_live_translator.gui.settings_panel import SettingsPanel
from tests.test_phase03_window_support import BAD, GOOD, make_window, qapp  # noqa: F401


def panel(tmp_path, db, clear=None, confirm=lambda w, t: True, devs=GOOD):
    qs = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
    return SettingsPanel(lambda: devs, qs, lambda: "Multi-Output Device", db_path=db, clear_fn=clear, confirm_fn=confirm)


def test_delete_disabled_without_file_or_helper(qapp, tmp_path):
    # proves (fails pre-fix: no db_path/clear_fn args): disabled with a visible explanation, nothing is called
    calls = []
    p = panel(tmp_path, tmp_path / "none.db", clear=calls.append)
    assert not p.delete_btn.isEnabled() and p.delete_note.text() == OFF_NOTE
    p.delete_btn.click()
    assert calls == []
    p = panel(tmp_path, None, clear=None)
    assert not p.delete_btn.isEnabled() and "không có gì bị xóa" in p.delete_note.text()


def test_delete_confirm_and_cancel(qapp, tmp_path):
    # proves: enabled when the file exists; the dialog names the file and says physical delete; cancel deletes nothing
    db = tmp_path / "m.db"
    db.write_bytes(b"x")
    calls, texts = [], []

    class R:
        ok, rows_deleted, files_removed = True, 4, 1

    ok = False
    def confirm(w, t):
        texts.append(t)
        return ok

    p = panel(tmp_path, db, clear=lambda path: calls.append(path) or R(), confirm=confirm)
    assert p.delete_btn.isEnabled()
    p.delete_btn.click()
    assert calls == [] and "hủy" in p.delete_note.text()
    ok = True
    p.delete_btn.click()
    assert calls == [str(db)] and "4 mục" in p.delete_note.text()
    assert str(db) in texts[0] and "VĨNH VIỄN" in texts[0] and "-wal" in texts[0]
    p.set_running(True)
    assert not p.delete_btn.isEnabled()


def test_delete_failure_is_shown(qapp, tmp_path):
    db = tmp_path / "m.db"
    db.write_bytes(b"x")

    class R:
        ok, error = False, "busy"

    p = panel(tmp_path, db, clear=lambda path: R())
    p.delete_btn.click()
    assert "thất bại: busy" in p.delete_note.text()


def test_blocked_start_shows_first_reason_in_focus(qapp, tmp_path):
    # proves (fails pre-fix: generic reason): Start is disabled and Focus shows the specific first failing check
    win, _ = make_window(tmp_path, devices=BAD)
    assert not win.focus.header.start_btn.isEnabled()
    assert "Không thấy BlackHole 2ch" in win.focus.preflight.text() and win.focus.preflight.toolTip().count("\n") >= 3
    assert "Không thấy BlackHole 2ch" in win.focus.header.start_btn.toolTip()


def test_debug_drawer_buffer_counters_or_na():
    # proves (fails pre-fix): counters shown when present (top level or "buffer"), N/A when absent, never 0
    assert "dropped_drafts=N/A · coalesced=N/A · overflow_critical=N/A" in format_metrics({})
    text = format_metrics({"buffer": {"dropped_drafts": 7, "coalesced": 40, "overflow_critical": 0}})
    assert "dropped_drafts=7 · coalesced=40 · overflow_critical=0" in text


def test_main_window_feeds_buffer_counters_to_drawer(qapp, tmp_path):
    # proves (fails pre-fix): the drawer receives the real EventBuffer counters from the runner
    win, _ = make_window(tmp_path)
    win.drawer.toggle.setChecked(True)
    win.runner.buffer.put("english_partial", {"id": 1, "text": "a", "session": 0})
    win.runner.buffer.put("english_partial", {"id": 1, "text": "b", "session": 0})
    win._push_metrics()
    win.drawer._flush()
    assert "coalesced=1" in win.drawer.body.text() and "dropped_drafts=0" in win.drawer.body.text()


def test_run_config_memory_persistent_only_when_ticked():
    # proves: memory_persistent follows the Settings opt-in (and hybrid + session memory), default False
    from mac_live_translator.gui.run_config import build_config

    devs = [{"name": "BlackHole 2ch", "max_input_channels": 2, "max_output_channels": 2},
            {"name": "Headphones", "max_input_channels": 0, "max_output_channels": 2}]
    base = {"input": "BlackHole 2ch", "output": "Headphones", "mode": "hybrid", "session_memory": True}
    mk = lambda **kw: build_config({**base, **kw}, devs, lambda i: ("x",), "w")  # noqa: E731
    off, on = mk(), mk(persistent_memory=True)
    assert off.memory_persistent is False and off.memory_db_path == ""
    assert on.memory_persistent is True and on.memory_db_path.endswith("memory.db")
    assert mk(persistent_memory=True, mode="llm_only").memory_persistent is False


def test_memory_dialog_loads_preloaded_and_closes_after_async_result(qapp, tmp_path):
    from mac_live_translator.gui.memory_view import MemoryView
    from tests.test_phase03_window_support import pump

    win, _ = make_window(tmp_path)
    win.settings_page.memory_btn.click()
    view = win.findChild(MemoryView)
    pump(win, lambda: view.future is None)
    assert view.future is None
    view.tabs.setCurrentIndex(2)
    pump(win, lambda: view.future is None)
    assert view.rows and view.future is None
    view.close()
    assert not view.isVisible()
    win.close()


def test_physical_delete_closes_writer_without_forgetting_session(tmp_path):
    from mac_live_translator.config import Config
    from mac_live_translator.gui.memory_delete import delete_async
    from mac_live_translator.gui.memory_workspace import MemoryWorkspace
    from mac_live_translator.memory.admin import clear_persistent_db

    db = tmp_path / "memory.db"
    cfg = Config(-1, "", -1, "", memory_persistent=True, memory_db_path=str(db))
    workspace = MemoryWorkspace()
    try:
        memory = workspace.tasks.submit(workspace.for_config, cfg).result(timeout=2)
        en, vi = "We will review the build tomorrow.", "Ngày mai chúng tôi sẽ xem xét bản dựng."
        assert memory.verify(en, vi)
        assert memory.persistent.entries().result(timeout=2)
        assert "Đã xóa" in delete_async(workspace, db, clear_persistent_db).result(timeout=2)
        assert not db.exists() and not memory.persistent.enabled and memory.lookup(en).vi == vi
        cfg.memory_persistent = False
        reopened = workspace.tasks.submit(workspace.for_config, cfg).result(timeout=2)
        assert reopened.lookup(en).vi == vi and reopened.persistent is None
    finally:
        workspace.tasks.submit(workspace.release).result(timeout=2)
        workspace.tasks.shutdown()
