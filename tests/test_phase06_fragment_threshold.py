"""L3: a mid-sentence fragment needs MIN_FRAGMENT_WORDS stable words (was 4; 3 of 4 stitched sentences were wrong)."""

from mac_live_translator.asr.segmentation import MIN_FRAGMENT_WORDS, fragment_candidate


def words(n: int) -> list[str]:
    return [f"word{i}x" if i % 2 else f"item{i}y" for i in range(n)]


def test_short_pending_text_waits_for_more_words():
    assert MIN_FRAGMENT_WORDS == 8
    assert fragment_candidate(words(5)) is None and fragment_candidate(words(7)) is None  # old code: 5 words queued 4


def test_long_pending_text_is_cut_and_holds_back_the_last_unstable_word():
    assert fragment_candidate(words(8)) is None  # the last word may still change
    assert fragment_candidate(words(9)) == words(9)[:8]


def test_sentence_end_after_enough_words_is_taken_whole():
    w = words(7) + ["done."]
    assert fragment_candidate(w) == w
