"""SettingsPanel and DebugDrawer (offscreen Qt). Devices come from an injected list of the same shape as sounddevice."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.debug_drawer import DebugDrawer, format_metrics
from mac_live_translator.gui.settings_panel import MIN_OPACITY, SettingsPanel

DEVS = [
    {"name": "MacBook Microphone", "max_input_channels": 1, "max_output_channels": 0},
    {"name": "BlackHole 2ch", "max_input_channels": 2, "max_output_channels": 2},
    {"name": "Multi-Output Device", "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Headphones", "max_input_channels": 0, "max_output_channels": 2},
]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make(tmp_path, devs=DEVS, cb=None):
    qs = QSettings(str(tmp_path / "ui.ini"), QSettings.IniFormat)
    return SettingsPanel(lambda: devs, qs, cb), qs


def test_defaults_persistent_off_no_file_created(app, tmp_path):
    """Proves: persistent memory is off by default and the panel creates no memory/data file."""
    p, _ = make(tmp_path)
    v = p.values()
    assert v["persistent_memory"] is False and v["session_memory"] is True and v["mode"] == "hybrid"
    assert [f for f in tmp_path.iterdir() if f.suffix in (".db", ".sqlite")] == []


def test_devices_from_real_list_and_valid(app, tmp_path):
    """Proves: combos hold the listed names; valid() needs BlackHole 2ch in and a physical output."""
    p, _ = make(tmp_path)
    assert [p.input_box.itemText(i) for i in range(p.input_box.count())] == ["MacBook Microphone", "BlackHole 2ch"]
    assert not p.valid()  # nothing selected
    p.input_box.setCurrentText("BlackHole 2ch")
    p.output_box.setCurrentText("Multi-Output Device")
    assert not p.valid()
    p.output_box.setCurrentText("Headphones")
    assert p.valid()
    assert "BlackHole 2ch: có" in p.diag.text() and "Multi-Output Device: có" in p.diag.text()


def test_selection_kept_by_name_after_device_reorder(app, tmp_path):
    """Proves: refresh keeps the chosen device by name even when indices change; a vanished one is unselected."""
    devs = list(DEVS)
    p = SettingsPanel(lambda: devs, QSettings(str(tmp_path / "a.ini"), QSettings.IniFormat))
    p.output_box.setCurrentText("Headphones")
    devs.insert(0, {"name": "USB DAC", "max_input_channels": 0, "max_output_channels": 2})
    p.refresh_devices()
    assert p.output_box.currentText() == "Headphones"
    devs[:] = [d for d in devs if d["name"] != "Headphones"]
    p.refresh_devices()
    assert p.output_box.currentIndex() == -1 and "KHÔNG" not in p.diag.text().split("Multi")[0]


def test_missing_blackhole_reported(app, tmp_path):
    """Proves: the diagnostics line comes from the real list and flags a missing BlackHole."""
    p, _ = make(tmp_path, devs=DEVS[:1])
    assert "BlackHole 2ch: KHÔNG thấy" in p.diag.text()


def test_change_emits_dict_and_persists_ui_prefs_only(app, tmp_path):
    """Proves: edits emit the full settings dict; QSettings keeps UI prefs but not persistent opt-in."""
    p, qs = make(tmp_path)
    got = []
    p.settings_changed.connect(got.append)
    p.font.setValue(40)
    p.persistent.setChecked(True)
    assert got[0]["font_size"] == 40 and got[-1]["persistent_memory"] is True
    assert qs.contains("font_size") and not qs.contains("persistent_memory")
    q2, _ = make(tmp_path)
    assert q2.font.value() == 40 and q2.persistent.isChecked() is False


def test_set_running_locks_engine_edits_only(app, tmp_path):
    """Proves: devices/mode/memory are locked during a run; display options stay editable."""
    p, _ = make(tmp_path)
    p.set_running(True)
    assert not any(w.isEnabled() for w in (p.input_box, p.output_box, p.mode_box, p.session_memory, p.persistent))
    assert p.font.isEnabled() and p.show_en.isEnabled() and not p.locked_note.isHidden()
    p.set_running(False)
    assert p.input_box.isEnabled() and p.locked_note.isHidden()


def test_opacity_floor(app, tmp_path):
    """Proves: Mini opacity cannot go below the readable minimum."""
    p, _ = make(tmp_path)
    p.opacity.setValue(0)
    assert p.values()["mini_opacity"] >= MIN_OPACITY and p.opacity.minimum() == int(MIN_OPACITY * 100)


def test_delete_button_calls_callback(app, tmp_path):
    """Proves: 'delete data' only calls the supplied callback."""
    calls = []
    p, _ = make(tmp_path, cb=lambda: calls.append(1))
    p.delete_btn.click()
    assert calls == [1]


def test_debug_na_for_missing_and_scope_label(app):
    """Proves: None shows N/A (never 0) and the metric scope is stated."""
    text = format_metrics({"backlog": None, "counts": {}, "first_vi_applied": {"n": 2, "p50": None, "p95": None}})
    assert "P50 N/A · P95 N/A" in text and "0.00" not in text and "applied in UI" in text
    assert "Tier/đếm: N/A" in text


def test_debug_collapsed_and_coalesced(app):
    """Proves: collapsed by default; many updates render once per flush, only when expanded."""
    d = DebugDrawer()
    assert d.body.isHidden()
    snap = {"backlog": 3, "counts": {"tier:llm": 2}, "final": {"n": 5, "p50": 1.5, "p95": 2.0}}
    for _ in range(100):
        d.update_from(snap)
    d._flush()
    assert d.body.text() == "N/A"  # collapsed: not rendered
    d.toggle.setChecked(True)
    d._flush()
    assert "P50 1.50s" in d.body.text() and "tier:llm=2" in d.body.text() and "Hàng đợi: 3" in d.body.text()
    assert d._timer.interval() >= 250
