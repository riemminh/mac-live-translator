from benchmarks.replay_check import analyze, ok


def ev(name, t, **data):
    return {"t": t, "event": name, "data": data}


def pair(i, t=1.0, vi="Chào buổi sáng mọi người", en="Good morning everyone"):
    return [ev("english_final", t, id=i, text=en), ev("vietnamese_final", t + 1, id=i, text=vi, revision=2)]


def test_clean_pair_ok():
    assert ok(analyze(pair(1) + pair(2, 5, "Chúng ta bắt đầu ngay", "We start now")))


def test_earlier_sentence_inside_later_final_is_a_leak():
    rows = pair(1) + pair(2, 5, "Chào buổi sáng mọi người. Chúng ta bắt đầu", "We start now")
    assert analyze(rows)["leaks"] == [(0, 2)]


def test_huge_ratio_is_a_leak():
    assert analyze(pair(1, en="Hi", vi=" ".join(["a"] * 9)))["leaks"]
