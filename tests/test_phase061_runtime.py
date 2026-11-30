"""Phase 06.1 runtime: one warm engine across Start/Stop/Start, Stop cancels, stale results never shown.

Stubs only the engine, Whisper and audio. No model, no Ollama, no hardware.
"""

from __future__ import annotations

import threading

import pytest

from mac_live_translator.gui.session_runner import SessionRunner
from mac_live_translator.pipeline import live
from mac_live_translator.translation import envit5
from tests.test_phase03_window_support import GOOD, make_window, qapp, select_devices  # noqa: F401


class StubEngine(envit5.Envit5Engine):
    """Counts loads like the real engine (idempotent); translate blocks until released."""

    def __init__(self) -> None:
        super().__init__()
        self.entered, self.release = threading.Event(), threading.Event()

    def load(self) -> None:
        if self._translator is None:
            self._translator, self.loads = object(), self.loads + 1

    def translate(self, text: str) -> tuple[str, int, int]:
        self.entered.set()
        assert self.release.wait(5)
        return "Xin chào", 3, 3


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> StubEngine:
    eng = StubEngine()
    monkeypatch.setattr(envit5, "_engine", eng)
    return eng


def kinds(runner: SessionRunner) -> list[str]:
    return [k for k, _ in runner.buffer.drain()]


def test_start_stop_start_loads_engine_once_and_second_run_works(engine, monkeypatch):
    for name in ("check_route", "prepare_whisper", "transcribe", "build_memory"):
        monkeypatch.setattr(live, name, lambda *a, **k: None)
    seen = []

    def run(cfg, emit, stop, sid):
        stop.set()  # _run returns right after warm-up, like a Stop during loading
        live._run(cfg, emit, stop)
        seen.append(sid)

    runner = SessionRunner(run)
    cfg = type("C", (), {"whisper_model": "w", "translation_model": "x"})()
    assert runner.start(lambda: cfg) == 1
    runner.join()
    assert runner.start(lambda: cfg) == 2
    runner.join()
    assert engine.loads == 1 and seen == [1, 2]  # warm engine reused, second Start ran normally


def test_stop_cancels_in_flight_and_stale_result_is_not_displayed(engine):
    def run(cfg, emit, stop, sid):
        envit5.check_ready()
        try:
            vi = envit5.translate_stream("Hello there", "m", lambda t: emit("vietnamese_final", {"text": t}), stop)
            emit("vietnamese_final", {"text": vi})
        except envit5.TranslationCancelled:
            emit("trace", {"stage": "stale_discarded"})

    runner = SessionRunner(run)
    runner.start(lambda: None)
    assert engine.entered.wait(5)
    runner.stop()  # Stop while the engine is mid-call
    engine.release.set()
    runner.join()
    got = kinds(runner)
    assert "vietnamese_final" not in got and "trace" in got and got[-1] == "stopped"
    engine.release.set()
    assert runner.start(lambda: None) == 2 and engine.loads == 1  # restart reuses the warm engine
    runner.join()
    assert kinds(runner).count("vietnamese_final") >= 1  # second run is not poisoned by the first Stop


def test_start_is_blocked_with_setup_command_when_model_missing(monkeypatch, tmp_path):
    from mac_live_translator.gui import engine_status
    from mac_live_translator.translation import model_files

    monkeypatch.undo()  # drop the conftest stub: use the real check on an empty directory
    monkeypatch.setattr(engine_status, "check_model_dir", lambda: model_files.check_model_dir(tmp_path))
    msg = engine_status.model_problem()
    assert model_files.SETUP_COMMAND in msg and "ollama" not in msg.lower()
    assert "revision" in engine_status.engine_line() and "ollama" not in engine_status.engine_line().lower()


def test_window_start_disabled_when_model_missing_and_shows_engine(tmp_path, monkeypatch, qapp):
    cmd = "uv run --locked --group setup python -m mac_live_translator.setup_model"
    win, stub = make_window(tmp_path, GOOD)
    select_devices(win)
    assert win.settings.block_reason() == ""
    monkeypatch.setattr("mac_live_translator.gui.engine_status.model_problem", lambda: f"Model not set up. Run: {cmd}")
    assert cmd in win.settings.block_reason() and not win.settings.valid()
    win.start()
    assert stub.calls == 0 and win.phase == "idle"  # Start refused, nothing downloaded or loaded
    assert "envit5-ct2-int8" in win.settings.engine_label.text()
