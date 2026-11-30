"""match_template: strict anchored behaviour and every documented rejection."""

import pytest

from mac_live_translator.templates import match_template


def vi(text, **kw):
    m = match_template(text, **kw)
    return m.vi if m else None


def test_basic_match_and_metadata():
    m = match_template("The meeting starts at 3 PM UTC.")
    assert m.vi == "Cuộc họp bắt đầu lúc 3 PM UTC." and m.template_id == "meeting_start"
    assert m.template_set_version == "1.0.0" and m.domain == "workplace" and m.polarity == "affirmative"
    s = m.slots["time"]
    assert (s.start, s.end) == (22, 30) and "The meeting starts at 3 PM UTC."[s.start:s.end] == "3 PM UTC"


def test_whitespace_normalized_but_case_and_punctuation_kept():
    assert vi("  The meeting   starts at 3 PM.  ") == "Cuộc họp bắt đầu lúc 3 PM."
    assert vi("the meeting starts at 3 PM.") is None
    assert vi("The meeting starts at 3 PM!") is None
    assert vi("The meeting starts at 3 PM") is None
    assert vi("Does the meeting start at 3 PM.") is None
    assert vi("The meeting starts at 3 PM?") is None  # statement template must not match a question


def test_question_template_and_curly_apostrophe():
    assert vi("Does the meeting start at 3 PM?") == "Cuộc họp có bắt đầu lúc 3 PM không?"
    assert vi("We don\u2019t need 15 days.") == "Chúng ta không cần 15 ngày."


def test_decimals_and_ambiguous_numbers():
    assert vi("We are 3.5 percent done.") == "Chúng ta đã hoàn thành 3.5 phần trăm."
    assert vi("We are 3,5 percent done.") is None
    assert vi("We need 1,000 days.") is None
    assert vi("We need 1.000 days.") is None


def test_15_vs_50_distinct():
    assert vi("We need 15 days.") != vi("We need 50 days.")
    assert vi("We need 15 days.") == "Chúng ta cần 15 ngày."


def test_ampm_and_timezone():
    assert vi("It is 3 PM.") != vi("It is 3 AM.")
    assert vi("It is 3 PM.") == "Bây giờ là 3 PM." and vi("It is 3 AM.") == "Bây giờ là 3 AM."
    assert vi("It is 9:00 PST.") is None  # no AM/PM, not 24h-unambiguous
    assert vi("It is 15:00 PST.") == "Bây giờ là 15:00 PST."
    assert vi("It is 3 PM XYZ.") is None


@pytest.mark.parametrize("text", ["The deadline is 03/04.", "The deadline is 3/4.", "The deadline is March 32.",
                                  "The deadline is next Friday.", "The deadline is March."])
def test_ambiguous_dates_rejected(text):
    assert vi(text) is None


def test_dates_ok():
    assert vi("The deadline is March 5th.") == "Hạn chót là March 5th."
    assert vi("Is the deadline Sunday?") == "Hạn chót là Sunday phải không?"


def test_negation_matches_only_negative_template():
    assert vi("We need 15 days.") == "Chúng ta cần 15 ngày."
    m = match_template("We don't need 15 days.")
    assert m.template_id == "need_neg" and m.polarity == "negative"
    assert vi("We do not need 15 days.") is None  # no such curated form: falls back
    assert vi("We never need 15 days.") is None
    assert vi("The meeting doesn't start at 3 PM.") == "Cuộc họp không bắt đầu lúc 3 PM."
    assert vi("The deadline is no March 5th.") is None


def test_subject_modality_tense_extra_tokens():
    assert vi("You need 15 days.") is None and vi("They need 15 days.") is None
    assert vi("We must need 15 days.") is None and vi("We can need 15 days.") is None
    assert vi("We really need 15 days.") is None and vi("We need 15 days now.") is None
    assert vi("It will take 5 days.") == "Sẽ mất 5 ngày."
    assert vi("It took 5 days.") is None and vi("It takes 5 days.") is None
    assert vi("I am available on March 5.") == "Tôi rảnh vào March 5."
    assert vi("You are available on March 5.") is None and vi("He is available on March 5.") is None


def test_units_and_plural_agreement():
    assert vi("It will take 1 day.") == "Sẽ mất 1 ngày."
    # gate cannot verify "one" (only two..ten are read as numbers), so the word form falls back
    assert vi("It will take one day.") is None and vi("It will take five days.") == "Sẽ mất 5 ngày."
    assert vi("It will take 1 days.") is None and vi("It will take 2 day.") is None
    assert vi("It will take 1.5 hours.") == "Sẽ mất 1.5 giờ."
    assert vi("We need 5 parsecs.") is None and vi("The file is 5 bytes.") is None
    assert vi("The file is 5 MB.") == "Tệp có dung lượng 5 MB." and vi("The file is 5 mb.") is None
    assert vi("The build takes 5 minutes.") == "Bản build mất 5 phút."
    assert vi("The build takes 5 MB.") is None


def test_ranges():
    assert vi("We are 100 percent done.") is not None
    assert vi("We are 101 percent done.") is None and vi("We are 150% done.") is None
    assert vi("We need 100001 days.") is None


def test_quality_gate_failure_falls_back():
    # "năm" (year) is read as the number 5 by the memory quality gate, so every year template is unsafe.
    assert vi("It will take 3 years.") is None
    assert vi("It will take 3 months.") == "Sẽ mất 3 tháng."


def test_domain_filter():
    assert vi("The meeting starts at 3 PM.", domains=frozenset({"software"})) is None
    assert vi("The meeting starts at 3 PM.", domains=frozenset({"workplace"})) is not None
    assert vi("The meeting starts at 3 PM.", domains=frozenset()) is None
    assert vi("The meeting starts at 3 PM.", domains=None) is not None


def test_context_is_ignored_and_junk_is_none():
    assert vi("It is 3 PM.", context="anything") == "Bây giờ là 3 PM."
    assert vi("") is None and vi("   ") is None and vi("x" * 500) is None and vi("Hello there.") is None


def test_word_number_with_percent_falls_back_via_gate():
    assert vi("We are five percent done.") is None  # "trăm" makes the gate compare digits only
    assert vi("We are 5 percent done.") == "Chúng ta đã hoàn thành 5 phần trăm."
