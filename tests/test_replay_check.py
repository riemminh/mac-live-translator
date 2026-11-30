from benchmarks.replay_check import analyze, ok


def ev(name, t, **data):
    return {"t": t, "event": name, "data": data}


def pair(i, t=1.0, vi="Chào buổi sáng mọi người", en="Good morning everyone"):
    return [ev("english_final", t, id=i, text=en), ev("vietnamese_final", t + 1, id=i, text=vi, revision=2)]


def ended(t=10.0, **data):
    return ev("end", t, errors=[], dropped=0, worker_drops={"audio": 0, "translation": 0}, **data)


def test_clean_pair_ok():
    rows = pair(1) + pair(2, 5, "Chúng ta bắt đầu ngay", "We start now") + [ended()]
    assert ok(analyze(rows))


def test_earlier_sentence_inside_later_final_is_a_leak():
    rows = pair(1) + pair(2, 5, "Chào buổi sáng mọi người. Chúng ta bắt đầu", "We start now") + [ended()]
    assert analyze(rows)["leaks"] == [(0, 2)]


def test_huge_ratio_is_a_leak():
    assert analyze(pair(1, en="Hi", vi=" ".join(["a"] * 9)) + [ended()])["leaks"]


def test_unfinished_artifact_fails():
    assert not ok(analyze(pair(1)))


def test_end_errors_and_drops_fail():
    assert not ok(analyze(pair(1) + [ev("end", 10, errors=["boom"], dropped=0, worker_drops={})]))
    assert not ok(analyze(pair(1) + [ev("end", 10, errors=[], dropped=1, worker_drops={})]))


def test_incomplete_or_skipped_event_fails_even_with_vi_final():
    rows = pair(1) + [ev("translation_incomplete", 2.5, id=1), ended()]
    assert not ok(analyze(rows))
    rows2 = pair(1) + [ev("translation_skipped", 2.5, id=1), ended()]
    assert not ok(analyze(rows2))


def test_pass_count_mismatch_and_expected_per_pass_fail():
    meta = {"t": 0, "event": "meta", "data": {"passes": 2, "pass_starts": [0.0, 50.0]}}
    bad_rows = [meta] + pair(1, 1) + pair(2, 3, "Chúng ta bắt đầu", "We start") + pair(3, 51) + [ended(60)]
    rep = analyze(bad_rows)
    assert rep["pass_errors"] and not ok(rep)
    missing_pass = [meta] + pair(1, 1) + [ended(60)]
    assert analyze(missing_pass)["pass_errors"] and not ok(analyze(missing_pass))
    assert not ok(analyze(pair(1) + [ended()], expected_per_pass=2))
