import pytest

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


@pytest.mark.parametrize("cli,args", [
    ("run_text", []), ("run_memory", []), ("run_phase04", []),
    ("run_fastmodel", ["gemma"]), ("run_fastmodel", ["whisper"]),
])
def test_legacy_cli_refuses_to_write_mislabeled_results(tmp_path, monkeypatch, capsys, cli, args):
    import importlib
    import sys

    cli_module = importlib.import_module("benchmarks." + cli)
    out = tmp_path / "o.jsonl"
    if cli != "run_fastmodel":
        args = ["--out", str(out), *args]
    if hasattr(cli_module, "out_path"):
        monkeypatch.setattr(cli_module, "out_path", lambda *a: pytest.fail("created output path"))
    monkeypatch.setattr(sys, "argv", [cli, *args])
    with pytest.raises(SystemExit) as error:
        cli_module.main()
    assert error.value.code == 2
    assert "Legacy Gemma" in capsys.readouterr().err
    assert not out.exists()
