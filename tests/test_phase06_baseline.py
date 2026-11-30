from benchmarks.phase06_baseline import analyze


def _row(t, event, **data):
    return {"t": t, "event": event, "data": data}


def test_analyze_counts_spec_streams_and_latency():
    rows = [
        _row(1.0, "english_partial", id=1, text="a b c d", stable="", latency=0.5),
        _row(1.5, "vietnamese_partial", id=1, is_speculative=True),
        _row(1.6, "vietnamese_partial", id=1, is_speculative=True),
        _row(2.5, "vietnamese_partial", id=1, is_speculative=True),  # gap > 0.25 s: second draft stream
        _row(3.0, "trace", id=1, stage="final_en"),
        _row(3.0, "trace", id=1, stage="dequeued", wait=0.0),
        _row(3.6, "trace", id=1, stage="final_vi"),
    ]
    out = analyze(rows)
    assert out["spec_streams_observed"] == 2
    assert out["final_en_to_final_vi_s"]["max"] == 0.6
    assert out["fragment_queue_wait_s"]["n"] == 1
