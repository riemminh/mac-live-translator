"""session_end guarantees and caption_applied logging."""

from __future__ import annotations

import json
import time
from pathlib import Path

from mac_live_translator.config import Config
from mac_live_translator.gui.session_runner import SessionRunner
from mac_live_translator.pipeline.session_logger import SessionLogger


def _cfg() -> Config:
    return Config(0, "BlackHole 2ch", 1, "Multi-Output Device")


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _stub_run(cfg, emit, stop, sid):
    emit("english_final", {"id": 1, "text": "secret en", "session": sid})
    emit("vietnamese_final", {"id": 1, "text": "bí mật vi", "revision": 0, "job_id": "j1", "session": sid})
    stop.wait(5)


def test_session_end_is_last_line_on_stop_and_restart_new_file(tmp_path):
    runner = SessionRunner(run_fn=_stub_run, log_dir=tmp_path)
    paths = []
    for _ in range(2):
        runner.start(_cfg, True, False)
        paths.append(runner.logger.path)
        time.sleep(0.2)
        runner.stop()
        runner.join(3.0)
        rows = _read_jsonl(paths[-1])
        assert rows[-1]["event"] == "session_end" and rows[-1]["data"]["reason"] == "stop"
        assert [r["event"] for r in rows].count("session_end") == 1
        assert rows[-2]["event"] == "stopped"
        assert "secret en" not in paths[-1].read_text() and "bí mật" not in paths[-1].read_text()
    assert paths[0] != paths[1] and {r["session"] for r in _read_jsonl(paths[1])} == {2}


def test_session_end_reason_error_quit_and_idempotent(tmp_path):
    a = SessionLogger(1, tmp_path)
    a.log_event("error", {"text": "x", "fatal": True})
    a.close(); a.close(reason="quit")
    b = SessionLogger(2, tmp_path)
    for i in range(500):
        b.log_event("trace", {"id": i, "job_id": f"j{i}"})
    b.close(reason="quit")
    ra, rb = _read_jsonl(a.path), _read_jsonl(b.path)
    assert [r["event"] for r in ra].count("session_end") == 1 and ra[-1]["data"]["reason"] == "error"
    assert rb[-1]["data"]["reason"] == "quit" and len(rb) == 502 and rb[5]["job_id"] == "j4"


def test_caption_applied_only_on_visible_change_with_privacy(tmp_path):
    from mac_live_translator.gui.state.captions import CaptionView
    runner = SessionRunner(run_fn=_stub_run, log_dir=tmp_path)
    for flag in (False, True):
        runner.start(_cfg, True, flag)
        sid = runner.session_id
        view = CaptionView(1, "hello", "xin chào", "draft", "llm", None, "")
        d = {"id": 1, "revision": 0, "session": sid, "job_id": "j1"}
        runner.log_applied("vietnamese_partial", d, view)
        runner.log_applied("vietnamese_partial", d, view)  # same pixels: not logged again
        runner.log_applied("vietnamese_final", {**d, "revision": 1}, CaptionView(1, "hello", "xin chào", "final", "llm", None, ""))
        runner.stop(); runner.join(3.0)
        rows = [r for r in _read_jsonl(runner.logger.path) if r["event"] == "caption_applied"]
        assert [r["data"]["caption_kind"] for r in rows] == ["draft", "final"]
        assert rows[0]["job_id"] == "j1" and rows[0]["data"]["text_hash"]
        assert ("text" in rows[0]["data"]) is flag
