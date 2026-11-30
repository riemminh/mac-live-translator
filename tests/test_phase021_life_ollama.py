"""2d: truncated or broken Ollama replies are rejected, never returned as success."""

import json
import threading

import pytest

from mac_live_translator.translation import ollama
from tests.test_lifecycle_ollama import install, tok

DONE = {"message": {"content": ""}, "done": True}


def run():
    return ollama.translate_stream("Hello", "m", lambda t: None, threading.Event())


def test_done_reason_length_is_rejected(monkeypatch):
    install(monkeypatch, [tok("Xin chào"), {**DONE, "done_reason": "length"}])
    with pytest.raises(RuntimeError, match="truncated"):
        run()


def test_eval_count_at_num_predict_is_rejected(monkeypatch):
    install(monkeypatch, [tok("Xin chào"), {**DONE, "done_reason": "stop", "eval_count": ollama.NUM_PREDICT}])
    with pytest.raises(RuntimeError, match="truncated"):
        run()


def test_normal_stop_is_accepted(monkeypatch):
    install(monkeypatch, [tok("Xin chào"), {**DONE, "done_reason": "stop", "eval_count": 5}])
    assert run() == "Xin chào"


def test_stream_error_line_is_rejected(monkeypatch):
    install(monkeypatch, [tok("Xin"), {"error": "model crashed"}])
    with pytest.raises(RuntimeError, match="stream error"):
        run()


def test_truncated_json_line_is_rejected(monkeypatch):
    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def raise_for_status(self): pass
        def close(self): pass
        def iter_lines(self):
            yield json.dumps(tok("Xin")).encode()
            yield b'{"message": {"content": "ch'

    class Session:
        trust_env = True
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, *a, **k): return Resp()

    monkeypatch.setattr(ollama.requests, "Session", Session)
    with pytest.raises(RuntimeError, match="not valid JSON"):
        run()


def test_non_stream_translate_rejects_length(monkeypatch):
    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"message": {"content": "Xin chào"}, "done_reason": "length"}

    class Session:
        trust_env = True
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, *a, **k): return Resp()

    monkeypatch.setattr(ollama.requests, "Session", Session)
    with pytest.raises(RuntimeError, match="truncated"):
        ollama.translate("Hello", "m")
