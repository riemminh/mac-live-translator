"""Phase 05 benchmark helpers: rules, incremental JSONL, percentiles, progress. No models."""

import json

import pytest

from benchmarks.fastmodel_core import JsonlAppender, evaluate, fmt, pct, progress, verdict
from benchmarks.fastmodel_gemma import run_pass
from benchmarks.fastmodel_whisper import decode_all

OK = dict(g_crit={"time": 1}, c_crit={"time": 1}, g_adeq=1.5, c_adeq=1.4, g_p50=600.0, c_p50=50.0,
          w_alone=200.0, w_cand=210.0, w_gemma=340.0, rss_mb=175.0)


def run(**kw):
    return evaluate(**{**OK, **kw})


def test_all_pass_is_go():
    assert verdict(run()) == "GO"


@pytest.mark.parametrize("kw", [
    {"c_crit": {"time": 1, "date": 1}},            # new critical kind where Gemma has zero
    {"c_crit": {"time": 2}},                       # more errors than Gemma
    {"c_adeq": 1.2},                               # adequacy worse by > 0.2
    {"c_p50": 400.0},                              # not <= 50% of Gemma
    {"w_cand": 250.0},                             # Whisper slowdown 25%
    {"w_gemma": 205.0, "w_cand": 215.0},           # slower than under Gemma
    {"rss_mb": None},
    {"c_p50": None},                               # missing data never passes
])
def test_each_rule_can_fail(kw):
    assert verdict(run(**kw)) == "NO-GO"


def test_percentile_insufficient_n():
    assert pct([1.0, 2.0], 50) is None and fmt(None) == "insufficient n"
    assert pct(list(map(float, range(19))), 95) is None
    assert pct(list(map(float, range(20))), 95) is not None


def test_jsonl_flushes_each_row_and_never_overwrites(tmp_path):
    p = tmp_path / "a.jsonl"
    sink = JsonlAppender(p)
    sink.write({"x": 1})
    assert json.loads(p.read_text()) == {"x": 1}  # visible before close
    sink.close()
    with pytest.raises(FileExistsError):
        JsonlAppender(p)


def test_progress_line():
    lines: list[str] = []
    assert progress("g", 0, 25, 12.34, lines.append) == "[g] 1/25 12.3 ms" and lines


def test_stub_runs_write_rows_incrementally(tmp_path, capsys):
    sents = [{"id": 0, "en": "Hi."}, {"id": 1, "en": "Bye."}]
    sink = JsonlAppender(tmp_path / "g.jsonl")
    tr = lambda text, model, on_token, stop, **kw: (on_token("x"), "vi " + text)[1]  # noqa: E731
    rows = run_pass(sents, "m", sink, "g", translate=tr)
    assert [r["idx"] for r in rows] == [0, 1] and all(r["total_ms"] is not None for r in rows)
    assert len((tmp_path / "g.jsonl").read_text().splitlines()) == 2
    sink2 = JsonlAppender(tmp_path / "w.jsonl")
    ms = decode_all([b"a", b"b"], "m", sink2, "alone", transcribe=lambda a, m: "t")
    assert len(ms) == 2 and "[whisper alone] 2/2" in capsys.readouterr().out
