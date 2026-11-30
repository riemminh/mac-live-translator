"""Phase 04 UI side: domain settings, run_config mapping, tier metrics, debug drawer. Offscreen Qt, stub events."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from mac_live_translator.gui.debug_drawer import format_metrics
from mac_live_translator.gui.run_config import build_config
from mac_live_translator.gui.settings_panel import SettingsPanel
from mac_live_translator.gui.state import UiState
from tests.test_phase03_widgets_settings_panel import DEVS


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def panel(tmp_path):
    qs = QSettings(str(tmp_path / "ui.ini"), QSettings.IniFormat)
    return SettingsPanel(lambda: DEVS, qs, lambda: "Multi-Output Device", db_path=None), qs


def test_defaults_all_on_and_persist_as_ui_prefs(app, tmp_path):
    p, qs = panel(tmp_path)
    v = p.values()
    assert v["memory_domains"] == ["daily", "interview", "workplace", "software"] and v["memory_templates"] and v["memory_preloaded"]
    assert v["persistent_memory"] is False
    p.prefs.domains["daily"].setChecked(False)
    p.prefs.preloaded.setChecked(False)
    qs.sync()
    q = panel(tmp_path)[0].values()
    assert q["memory_domains"] == ["interview", "workplace", "software"] and q["memory_preloaded"] is False


def test_staged_while_running(app, tmp_path):
    p, _ = panel(tmp_path)
    p.set_running(True)
    assert not any(b.isEnabled() for b in p.prefs.widgets())
    p.set_running(False)
    assert all(b.isEnabled() for b in p.prefs.widgets())


def test_run_config_maps_domains():
    devs = [{"name": "I", "max_input_channels": 2, "max_output_channels": 0}, {"name": "O", "max_input_channels": 0, "max_output_channels": 2}]
    base = {"input": "I", "output": "O", "mode": "hybrid"}
    c = build_config({**base, "memory_domains": ["daily", "bogus"], "memory_templates": False, "memory_preloaded": True}, devs, lambda i: "x", "w")
    assert c.memory_domains == ("daily",) and c.memory_templates is False and c.memory_preloaded is True and not c.memory_persistent
    d = build_config(base, devs, lambda i: "x", "w")
    assert len(d.memory_domains) == 4 and d.memory_templates and d.memory_preloaded


def final(ui, i, tier, **kw):
    ui.apply_event("english_final", {"id": i, "text": "Hello", "latency": 0.1, "session": 1})
    ui.apply_event("vietnamese_final", {"id": i, "text": "Xin chào", "revision": 1, "latency": 1.0, "session": 1, "tier": tier, **kw})


def test_tier_counts_and_hit_rate():
    ui = UiState()
    ui.start_session(1)
    assert ui.metrics_snapshot()["tiers"]["hit_rate"] is None
    for i, t in enumerate(["llm", "template", "preloaded_exact", "session_exact", "persistent_exact", "llm"], 1):
        final(ui, i, t, template_id="x")
    t = ui.metrics_snapshot()["tiers"]
    assert (t["engine"], t["template"], t["preloaded_exact"], t["session_exact"], t["persistent_exact"]) == (2, 1, 1, 1, 1)
    assert t["total"] == 6 and t["hit_rate"] == pytest.approx(4 / 6)


def test_drawer_text_na_and_values():
    assert "Nguồn dịch: N/A" in format_metrics({})
    ui = UiState()
    ui.start_session(1)
    for job in ("fragment", "speculative", "speculative", "reconcile", "reconcile"):
        ui.apply_event("engine_inference", {"job": job, "seconds": 0.12})
    ui.apply_event("engine_request_outcome", {"outcome": "stale"})
    ui.apply_event("memory_lookup", {"tier": "template"})
    ui.apply_event("memory_lookup", {"tier": None})
    ui.apply_event("asr_latency", {"ms": 185})
    ui.apply_event("memory_commit", {"stored": False})
    text = format_metrics(ui.metrics_snapshot())
    assert "fragment=1 · speculative=2 · reconcile=2" in text
    assert "P50 0.12s · P95 0.12s · n=5" in text
    assert "Template 50.0%" in text and "stale: 1" in text and "185.0 ms" in text
    assert "Cache từ chối: 1 / 1" in text


def test_asr_percentiles_use_every_decode_in_buffer_and_reset():
    from mac_live_translator.gui.event_drain import EventBuffer

    buf = EventBuffer()
    ui = UiState()
    ui.start_session(1)
    for ms in (130, 150, 160, 180, 250):
        buf.put("asr_latency", {"ms": ms})
    for kind, data in buf.drain():
        ui.apply_event(kind, data)
    assert ui.metrics_snapshot()["asr"] == {"n": 5, "p50": 160, "p95": 236}
    assert "P50 160.0 ms · P95 236.0 ms · n=5" in format_metrics(ui.metrics_snapshot())
    ui.start_session(2)
    assert ui.metrics_snapshot()["asr"] == {"n": 0, "p50": None, "p95": None}
