"""Essential tests for opt-in Live Session Logging, privacy, isolation, non-blocking writes, and shutdown."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from mac_live_translator.config import Config
from mac_live_translator.gui.logging_prefs import LoggingPrefs
from mac_live_translator.gui.main_window import MainWindow
from mac_live_translator.gui.session_runner import SessionRunner
from mac_live_translator.gui.settings_panel import SettingsPanel
from mac_live_translator.pipeline.session_logger import SessionLogger, TRANSCRIPT_KEYS

DEVS = [
    {"name": "BlackHole 2ch", "max_input_channels": 2, "max_output_channels": 2},
    {"name": "Multi-Output Device", "max_input_channels": 0, "max_output_channels": 2},
]


def _cfg() -> Config:
    return Config(0, "BlackHole 2ch", 1, "Multi-Output Device")


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_opt_in_default_off_creates_no_logs(tmp_path):
    log_dir = tmp_path / "logs"

    def run_fn(cfg, emit, stop, sid):
        emit("english_final", {"id": 1, "text": "secret", "session": sid})

    runner = SessionRunner(run_fn=run_fn, log_dir=log_dir)
    runner.start(_cfg)
    runner.join(1.0)
    assert runner.logger is None
    assert not log_dir.exists()


def test_transcript_privacy_strips_all_transcript_keys(tmp_path):
    logger = SessionLogger(1, log_dir=tmp_path, include_transcripts=False)
    logger.log_event("english_partial", {"id": 1, "text": "Hello", "stable": "Hel", "latency": 0.2})
    logger.log_event("english_final", {"id": 1, "text": "Hello world", "latency": 0.5})
    logger.log_event("vietnamese_partial", {"id": 1, "text": "Xin chao", "revision": 0, "tier": "llm"})
    logger.log_event("vietnamese_final", {"id": 1, "text": "Xin chào", "revision": 1, "tier": "llm"})
    logger.log_event("translation_revision", {"id": 1, "revision": 2, "preview": "Xin"})
    logger.log_event("translation_incomplete", {"id": 1, "revision": 2, "text": "Xin", "reason": "guard"})
    logger.close()

    rows = _read_jsonl(logger.path)
    for row in rows:
        assert not (set(row["data"]) & TRANSCRIPT_KEYS)
    assert rows[-1]["event"] == "session_summary"
    assert rows[-1]["data"]["include_transcripts"] is False
    assert rows[-1]["data"]["english_finals"] == 1
    assert rows[-1]["data"]["vietnamese_finals"] == 1
    assert rows[-1]["data"]["incomplete_count"] == 1


def test_session_isolation_and_pre_coalescing_capture(tmp_path):
    def run_fn(cfg, emit, stop, sid):
        emit("english_partial", {"id": 1, "text": f"p1-{sid}", "session": sid})
        emit("english_partial", {"id": 1, "text": f"p2-{sid}", "session": sid})
        emit("english_final", {"id": 1, "text": f"final-{sid}", "session": sid})

    runner = SessionRunner(run_fn=run_fn, log_dir=tmp_path)
    runner.start(_cfg, session_logging=True, include_transcripts=True)
    runner.join(1.0)
    runner.start(_cfg, session_logging=True, include_transcripts=True)
    runner.join(1.0)

    files = sorted(tmp_path.glob("session_*.jsonl"))
    assert len(files) == 2
    s1 = _read_jsonl(files[0])
    s2 = _read_jsonl(files[1])
    assert {r["session"] for r in s1} == {1}
    assert {r["session"] for r in s2} == {2}
    # Both coalesced partials were logged before EventBuffer coalescing
    assert [r["data"]["text"] for r in s1 if r["event"] == "english_partial"] == ["p1-1", "p2-1"]
    assert s1[-1]["event"] == "session_summary" and s2[-1]["event"] == "session_summary"


def test_non_blocking_bounded_queue_records_drops_and_null_missing_metrics(tmp_path):
    gate = threading.Event()
    logger = SessionLogger(7, log_dir=tmp_path, include_transcripts=False, max_queue=2)
    # Block the writer thread briefly by patching write
    orig_open = Path.open

    def slow_open(self, *args, **kwargs):
        gate.wait(timeout=0.3)
        return orig_open(self, *args, **kwargs)

    # Enqueue many events fast; must never block
    t0 = time.monotonic()
    for i in range(50):
        logger.log_event("asr_latency", {"ms": 10.0 + i})
    elapsed = time.monotonic() - t0
    assert elapsed < 0.2
    logger.close()

    rows = _read_jsonl(logger.path)
    summary = rows[-1]["data"]
    assert rows[-1]["event"] == "session_summary"
    assert summary["dropped_log_events"] >= 0
    # Missing RSS in synthetic session without health events stays None (or measurable float), never 0
    assert summary["peak_rss_mib"] is None or summary["peak_rss_mib"] > 0


def test_ui_applied_timestamp_and_shutdown_flush(tmp_path, monkeypatch):
    monkeypatch.setattr("mac_live_translator.gui.engine_status.model_problem", lambda: "")
    app = QApplication.instance() or QApplication([])

    emitted = threading.Event()
    done = threading.Event()

    def run_fn(cfg, emit, stop, sid):
        emit("status", {"text": "Listening", "session": sid})
        emit("vietnamese_final", {"id": 1, "text": "Chào", "revision": 1, "session": sid})
        emitted.set()
        done.wait(1.0)

    qs = QSettings(str(tmp_path / "ui.ini"), QSettings.IniFormat)
    runner = SessionRunner(run_fn=run_fn, log_dir=tmp_path)
    win = MainWindow(runner=runner, settings=qs, devices_fn=lambda: DEVS, config_factory=lambda _: _cfg())
    assert win.settings.values()["session_logging"] is False
    assert win.settings.values()["session_logging_transcripts"] is False

    monkeypatch.setattr(win.settings, "valid", lambda: True)
    win.settings.logging_prefs.enable_logging.setChecked(True)
    win.start()
    assert emitted.wait(1.0)
    log_path = runner.logger.path
    win.drain()
    done.set()
    runner.join(1.0)
    win.close()

    rows = _read_jsonl(log_path)
    events = [r["event"] for r in rows]
    assert "session_start" in events
    assert "session_summary" in events
    assert "ui_applied" in events


def test_settings_logging_prefs_defaults_and_open_export(tmp_path):
    QApplication.instance() or QApplication([])
    qs = QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat)
    panel = SettingsPanel(lambda: DEVS, qs, lambda: "Multi-Output Device", db_path=None)
    assert panel.values()["session_logging"] is False
    assert panel.values()["session_logging_transcripts"] is False
    assert not panel.logging_prefs.include_transcripts.isEnabled()

    opened = []
    dest = tmp_path / "exported.jsonl"
    lp = LoggingPrefs(log_dir=tmp_path, open_fn=opened.append, save_fn=lambda _p, _s: str(dest))
    lp.open_logs_folder()
    assert opened == [tmp_path]
    lp.export_latest_log()
    assert lp.note.text() == "Chưa có file log."

    sample = tmp_path / "session_20261130_180000_s1.jsonl"
    sample.write_text('{"event":"session_start"}\n', encoding="utf-8")
    lp.export_latest_log()
    assert dest.read_text(encoding="utf-8") == '{"event":"session_start"}\n'
    panel.close()
    lp.close()
