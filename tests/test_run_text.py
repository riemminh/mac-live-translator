import json

from benchmarks import run_text
from benchmarks.report import render


def fake_translate(text, model, on_token, cancel, on_request_start=None, on_stats=None):
    on_request_start()
    on_token("x")
    return "vi:" + text


def failing_translate(*a, **k):
    raise RuntimeError("down")


def ok_unload(model):
    return True, "unloaded"


def bad_unload(model):
    return False, "still loaded"


def go(translate=fake_translate, unload=ok_unload, cold=2, warm=1):
    return run_text.run_benchmark(["a b", "c d"], "m", cold, warm, translate, unload)


def reqs(rows, phase):
    return [r for r in rows if r.get("type") == "req" and r["phase"] == phase]


def test_cold_runs_count_and_exit_ok(monkeypatch):
    monkeypatch.setattr(run_text, "loaded_model_mem_mb", lambda: {"loaded_model_mem_mb": 0.0})
    rows = go()
    assert len(reqs(rows, "cold")) == 2 and len(reqs(rows, "warm")) == 2
    assert run_text.exit_status(rows) == 0


def test_invalid_cold_run_not_measured_and_nonzero(monkeypatch):
    monkeypatch.setattr(run_text, "loaded_model_mem_mb", lambda: {})
    rows = go(unload=bad_unload)
    assert reqs(rows, "cold") == []
    assert [r["type"] for r in rows].count("cold_invalid") == 2
    assert run_text.exit_status(rows) == 1


def test_failed_request_nonzero(monkeypatch):
    monkeypatch.setattr(run_text, "loaded_model_mem_mb", lambda: {})
    rows = go(translate=failing_translate)
    assert all(not r["ok"] for r in reqs(rows, "warm"))
    assert run_text.exit_status(rows) == 1


def test_report_marks_insufficient_and_invalid(monkeypatch):
    monkeypatch.setattr(run_text, "loaded_model_mem_mb", lambda: {"loaded_model_mem_mb": 5.0})
    meta = {"type": "meta", "model": "m", "fixture_sha256": "a" * 64, "git_head": "x", "ts": "t",
            "run_id": "r1"}
    text = render([meta] + go(unload=bad_unload))
    assert "insufficient n" in text and "cold run 0 INVALID: still loaded" in text
    assert "run `r1`" in text


def test_report_reads_old_rss_key():
    meta = {"type": "meta", "model": "m", "fixture_sha256": "a" * 64, "git_head": "x", "ts": "t"}
    rows = [meta, {"type": "mem_after", "ollama_rss_mb": 900.0}]
    assert "max 900" in render(rows)


def test_main_exit_nonzero_and_unique_file(tmp_path, monkeypatch):
    import sys, types
    monkeypatch.setattr(run_text, "loaded_model_mem_mb", lambda: {})
    monkeypatch.setattr(run_text, "unload_and_verify", bad_unload)
    monkeypatch.setattr(run_text, "system_snapshot", lambda: {"git_head": "x", "ts": "t"})
    ol = types.ModuleType("mac_live_translator.translation.ollama")
    ol.check_ollama = lambda m: None
    ol.translate_stream = fake_translate
    monkeypatch.setitem(sys.modules, "mac_live_translator.translation.ollama", ol)
    out = tmp_path / "o.jsonl"
    assert run_text.main(["--cold-runs", "2", "--warm-runs", "1", "--limit", "2", "--out", str(out)]) == 1
    rows = [json.loads(l) for l in out.read_text().splitlines()]
    assert rows[0]["cold_runs"] == 2 and rows[0]["run_id"]
