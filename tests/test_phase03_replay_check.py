"""Synthetic JSONL cases for the missing-translation checker (they pass the old checker)."""

import json

from benchmarks.replay_check import analyze, load, main, ok
from tests.test_replay_check import ev, pair


def test_missing_vi_is_reported():
    rep = analyze(pair(1) + [ev("english_final", 5, id=2, text="We start now")])
    assert [m["id"] for m in rep["missing"]] == [2] and rep["missing"][0]["reason"] == "no vi final"
    assert not ok(rep)


def test_empty_vi_is_missing():
    rep = analyze(pair(1, vi="  "))
    assert rep["missing"][0]["reason"] == "empty vi"


def test_skipped_only_is_missing_and_counted():
    rows = [ev("english_final", 1, id=3, text="Hello there"), ev("translation_skipped", 2, id=3, reason="x"),
            ev("translation_incomplete", 2, id=3), ev("brand_new_event", 2, id=3)]
    rep = analyze(rows)
    assert rep["missing"][0]["reason"] == "skipped/incomplete only" and rep["incomplete_events"] == 2


def test_duplicate_final_fails():
    rep = analyze(pair(1) + [ev("vietnamese_final", 4, id=1, text="Chào lại", revision=3)])
    assert rep["duplicate"] and not ok(rep)


def test_vi_before_en_is_out_of_order():
    rows = [ev("vietnamese_final", 1, id=1, text="Chào mọi người", revision=1),
            ev("english_final", 2, id=1, text="Hello all")]
    assert analyze(rows)["out_of_order"] and not ok(analyze(rows))


def test_same_id_in_other_session_is_not_a_match():
    rows = [ev("english_final", 1, id=1, session=1, text="Hi all"),
            ev("vietnamese_final", 2, id=1, session=2, text="Chào", revision=1)]
    assert analyze(rows)["missing"][0]["session"] == 1


def test_second_pass_same_text_is_not_a_leak():
    meta = {"t": 0, "event": "meta", "data": {"pass_starts": [0.0, 50.0]}}
    rows = [meta] + pair(1, 1) + pair(2, 51) + [ev("end", 60, errors=[], dropped=0, worker_drops={})]
    assert not analyze(rows)["leaks"] and ok(analyze(rows))


def test_main_exit_code(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in [ev("english_final", 1, id=1, text="Hi")]))
    assert load(str(p)) and main([str(p)]) == 1
    p.write_text("\n".join(json.dumps(r) for r in pair(1)))
    assert main([str(p)]) == 1  # unfinished artifact (no end event)
    p.write_text("\n".join(json.dumps(r) for r in pair(1) + [ev("end", 10, errors=[], dropped=0, worker_drops={})]))
    assert main([str(p)]) == 0


def test_summary_counts_hits_and_llm_calls():
    from benchmarks.replay_summary import summarize
    rows = [{"t": 0, "event": "meta", "data": {"pass_starts": [0.0, 50.0]}},
            ev("ollama_stats", 2, id=1), ev("vietnamese_final", 3, id=1, text="a", tier="llm"),
            ev("vietnamese_final", 53, id=2, text="a", tier="session_exact")]
    s = summarize(rows)
    assert s["llm_calls"] == 1 and s["hits"] == 1 and s["per_pass"][1]["exact_hits"] == 1
