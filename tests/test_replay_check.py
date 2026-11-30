from benchmarks.replay_check import check

EN = {1: "Good morning everyone", 2: "We start now"}


def test_clean_pair_has_no_leak():
    vi = {1: "Chào buổi sáng mọi người", 2: "Chúng ta bắt đầu ngay bây giờ"}
    assert not any(r["leak"] for r in check(EN, vi))


def test_earlier_sentence_inside_later_final_is_a_leak():
    vi = {1: "Chào buổi sáng mọi người", 2: "Chào buổi sáng mọi người. Chúng ta bắt đầu"}
    assert [r["leak"] for r in check(EN, vi)] == [False, True]


def test_huge_ratio_is_a_leak():
    assert check({1: "Hi"}, {1: " ".join(["a"] * 9)})[0]["leak"]
