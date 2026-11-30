import json
import threading

import pytest

from mac_live_translator.translation import ollama


class FakeResponse:
    def __init__(self, lines: list[dict]) -> None:
        self.lines = lines
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True

    def iter_lines(self):
        for line in self.lines:
            yield json.dumps(line).encode()


def install(monkeypatch, lines: list[dict], sent: list[dict] | None = None) -> None:
    class FakeSession:
        trust_env = True

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, **kw):
            if sent is not None:
                sent.append(json)
            return FakeResponse(lines)

    monkeypatch.setattr(ollama.requests, "Session", FakeSession)


def tok(text: str) -> dict:
    return {"message": {"content": text}, "done": False}


def test_eof_without_done_is_rejected(monkeypatch):
    install(monkeypatch, [tok("Xin "), tok("chào")])  # stream ends, no done chunk
    with pytest.raises(RuntimeError, match="without a done event"):
        ollama.translate_stream("Hello", "m", lambda t: None, threading.Event())


def test_stream_with_done_is_accepted(monkeypatch):
    install(monkeypatch, [tok("Xin "), tok("chào"), {"message": {"content": ""}, "done": True}])
    assert ollama.translate_stream("Hello", "m", lambda t: None, threading.Event()) == "Xin chào"


def test_stream_error_line_is_rejected(monkeypatch):
    install(monkeypatch, [tok("Xin"), {"error": "model crashed"}])
    with pytest.raises(RuntimeError, match="model crashed"):
        ollama.translate_stream("Hello", "m", lambda t: None, threading.Event())


def test_prior_context_is_not_sent_to_model(monkeypatch):
    sent: list[dict] = []
    install(monkeypatch, [tok("Chào"), {"done": True}], sent)
    ollama.translate_stream("Hello", "m", lambda t: None, threading.Event(), context="OLD SENTENCE ONE")
    assert sent[0]["messages"][1]["content"] == "Hello"
