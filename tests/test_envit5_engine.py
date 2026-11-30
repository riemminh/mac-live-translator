"""EnViT5 engine: rejection rules, cancellation, missing model, offline imports, warm reuse. CT2 is stubbed."""

import json
import subprocess
import sys
import threading

import pytest

from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION
from mac_live_translator.translation import envit5
from mac_live_translator.translation.model_files import ModelNotSetUp, check_model_dir


class Stub:
    """Stands in for Envit5Engine.translate: returns (vi, out_tokens, in_tokens)."""

    def __init__(self, vi="Xin chào.", out=4, inp=4, on_call=None):
        self.args = (vi, out, inp)
        self.on_call, self.calls = on_call, 0

    def translate(self, text):
        self.calls += 1
        if self.on_call:
            self.on_call()
        return self.args


def run(monkeypatch, stub, stop=None):
    monkeypatch.setattr(envit5, "_engine", stub)
    got = []
    out = envit5.translate_stream("Hello there.", "x", got.append, stop or threading.Event())
    return out, got


def test_good_result_is_emitted_once(monkeypatch):
    out, got = run(monkeypatch, Stub())
    assert out == "Xin chào." and got == ["Xin chào."]


@pytest.mark.parametrize("vi,out,inp", [("", 3, 4), ("Xin chào.", envit5.MAX_DECODING_LENGTH, 100), ("a " * 200, 90, 4)])
def test_empty_truncated_absurd_are_failures_and_never_emitted(monkeypatch, vi, out, inp):
    got = []
    monkeypatch.setattr(envit5, "_engine", Stub(vi, out, inp))
    with pytest.raises(envit5.IncompleteTranslation):
        envit5.translate_stream("Hello there.", "x", got.append, threading.Event())
    assert got == []


def test_whitespace_input_rejected(monkeypatch):
    stub = Stub()
    monkeypatch.setattr(envit5, "_engine", stub)
    with pytest.raises(envit5.IncompleteTranslation):
        envit5.translate_stream("   ", "x", lambda t: None, threading.Event())
    assert stub.calls == 0


def test_cancel_before_start_never_calls_engine(monkeypatch):
    stop, stub = threading.Event(), Stub()
    stop.set()
    monkeypatch.setattr(envit5, "_engine", stub)
    with pytest.raises(envit5.TranslationCancelled):
        envit5.translate_stream("Hello.", "x", lambda t: None, stop)
    assert stub.calls == 0


def test_cancel_after_return_discards_result(monkeypatch):
    stop, got = threading.Event(), []
    monkeypatch.setattr(envit5, "_engine", Stub(on_call=stop.set))
    with pytest.raises(envit5.StaleResult):
        envit5.translate_stream("Hello.", "x", got.append, stop)
    assert got == []


def test_clean_strips_echoed_tag():
    assert envit5.clean("vi:  Xin   chào ") == "Xin chào"


def test_missing_model_error_names_command(tmp_path):
    with pytest.raises(ModelNotSetUp, match="setup_model"):
        check_model_dir(tmp_path / "absent")
    with pytest.raises(ModelNotSetUp, match="setup_model"):
        envit5.Envit5Engine(tmp_path / "absent").load()


def test_manifest_must_match_pinned_revision(tmp_path):
    for name in ("model.bin", "spiece.model", "shared_vocabulary.json", "config.json"):
        (tmp_path / name).write_text("x")
    (tmp_path / "manifest.json").write_text(json.dumps({"engine_id": ENGINE_ID, "revision": "other"}))
    with pytest.raises(ModelNotSetUp):
        check_model_dir(tmp_path)
    (tmp_path / "manifest.json").write_text(json.dumps({"engine_id": ENGINE_ID, "revision": ENVIT5_REVISION}))
    assert check_model_dir(tmp_path) == tmp_path


def test_runtime_import_is_offline():
    code = ("import sys, mac_live_translator.translation.envit5, mac_live_translator.translation.worker_jobs;"
            "print([m for m in ('transformers','huggingface_hub','requests','torch') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"


def test_engine_loads_once_and_is_reused(monkeypatch, tmp_path):
    import types
    made, checks = [], []

    class Tr:
        def __init__(self, *a, **k):
            made.append(k)

        def translate_batch(self, batch, **k):
            return [types.SimpleNamespace(hypotheses=[["▁Xin", "▁chào"]])]

    class Sp:
        def __init__(self, **k): ...
        def encode(self, t, out_type=str): return ["▁en", ":"]
        def decode(self, p): return " ".join(p)

    monkeypatch.setitem(sys.modules, "ctranslate2", types.SimpleNamespace(Translator=Tr))
    monkeypatch.setitem(sys.modules, "sentencepiece", types.SimpleNamespace(SentencePieceProcessor=Sp))
    monkeypatch.setattr(envit5, "check_model_dir", lambda d: checks.append(d) or tmp_path)
    eng = envit5.Envit5Engine(tmp_path)
    eng.load(); eng.load(); eng.translate("Hi.")
    assert eng.loads == 1 and len(made) == 1 and checks == [tmp_path]
    assert (made[0]["compute_type"], made[0]["intra_threads"], made[0]["inter_threads"]) == ("int8", 2, 1)


def test_startup_rejects_modified_model_bin(tmp_path):
    from mac_live_translator.translation.model_files import sha256_of

    for name in ("model.bin", "spiece.model", "shared_vocabulary.json", "config.json"):
        (tmp_path / name).write_bytes(b"original")
    model_file = tmp_path / "model.bin"
    manifest = {"engine_id": ENGINE_ID, "revision": ENVIT5_REVISION, "model_bin_sha256": sha256_of(model_file)}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    model_file.write_bytes(b"corrupt")
    with pytest.raises(ModelNotSetUp, match="SHA-256 mismatch"):
        envit5.Envit5Engine(tmp_path).load()
