"""Phase 05: the template number parser and the quality guard share ONE number-token definition."""

import json

import pytest

from mac_live_translator.memory.numtokens import en_values, vi_values
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.memory.quality_num import check_numbers
from mac_live_translator.templates import match_template
from mac_live_translator.templates.loader import DATA_DIR
from mac_live_translator.templates.slots import parse_number

EXAMPLES = json.loads((DATA_DIR / "examples_v1.json").read_text(encoding="utf-8"))["templates"]
ACCEPTED = ["0", "5", "12", "3.5", "0.25", "2024", "99999", "two", "twelve", "twenty", "twenty-five", "ninety-nine"]
# text -> (tokens the guard reads, why the parser returns None)
REJECTED = {
    "1,000": (["1,000"], "comma: thousands separator or decimal comma"), "1.000": (["1.000"], "3 fraction digits"),
    "3,5": (["3,5"], "decimal comma"), "3rd": (["3"], "ordinal suffix"), "50%": (["50"], "sign is template text"),
    "3-5": (["3", "5"], "range"), "one": ([], "pronoun, not a number word"), "zero": ([], "not a number word"),
    "Twenty": (["20"], "parser accepts lowercase only"), "twenty five": (["20", "5"], "compound needs a hyphen"),
    "007": (["007"], "leading zero"), "3.555": (["3.555"], "3 fraction digits"),
}


@pytest.mark.parametrize("text", ACCEPTED)
def test_parser_accepted_means_guard_accepts_own_output(text):
    en = f"We need {text} MB."
    slot = parse_number(text)
    assert slot is not None
    assert en_values(text) == [slot.vi] == vi_values(slot.vi)  # same tokens, same value, same text
    m = match_template(en)
    assert m is not None and m.vi == f"Chúng ta cần {slot.vi} MB." and check_quality(en, m.vi) is None


@pytest.mark.parametrize("text", sorted(REJECTED))
def test_parser_rejected_has_documented_reason(text):
    tokens, _reason = REJECTED[text]
    assert parse_number(text) is None
    assert en_values(text) == tokens
    assert match_template(f"We need {text} MB.") is None


def test_guard_rejects_changed_or_reordered_numbers():
    assert check_numbers("We need 15 MB.", "Cần 51 MB.") == "number mismatch"
    assert check_numbers("We need 15 MB.", "Cần 150 MB.") == "number mismatch"
    assert check_numbers("From 3 to 5 days.", "Từ 5 đến 3 ngày.") == "number mismatch"
    assert check_numbers("We need 3.5 MB.", "Cần 3,5 MB.") == "number mismatch"
    assert check_numbers("We need twenty-five MB.", "Cần 52 MB.") == "number mismatch"
    assert check_numbers("We need twenty-five MB.", "Cần 25 MB.") is None


def test_year_duration_and_percent_words_are_consistent():
    assert check_numbers("It will take 5 years.", "Sẽ mất 5 năm.") is None  # "năm" after a number = year
    assert check_numbers("We are five percent done.", "Đã xong 5 phần trăm.") is None
    assert check_numbers("We are 5 percent done.", "Đã xong 6 phần trăm.") == "number mismatch"


@pytest.mark.parametrize("tid", sorted(EXAMPLES))
def test_every_template_example_parser_and_guard_agree(tid):
    for pair in EXAMPLES[tid]["examples"]:
        m = match_template(pair["en"])
        assert m is not None and m.vi == pair["vi"]
        assert check_quality(pair["en"], m.vi) is None
        assert en_values(pair["en"]) == vi_values(m.vi), pair
        for slot in m.slots.values():
            if slot.kind == "number":
                assert en_values(slot.text) == [slot.vi]
