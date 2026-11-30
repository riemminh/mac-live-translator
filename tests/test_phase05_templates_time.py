"""Phase 05: deterministic Vietnamese localization of clock times, dates and weekdays."""

import pytest

from mac_live_translator.memory.numtokens import en_values, vi_values
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.memory.versioning import namespace_policy
from mac_live_translator.templates import load_templates, match_template
from mac_live_translator.templates import slots_time

HOUR_PERIOD = ([(12, "AM", "đêm")] + [(h, "AM", "sáng") for h in range(1, 12)] + [(12, "PM", "trưa")]
               + [(h, "PM", "chiều") for h in range(1, 6)] + [(h, "PM", "tối") for h in range(6, 12)])


def vi(text):
    m = match_template(text)
    return m.vi if m else None


@pytest.mark.parametrize("hour,ap,word", HOUR_PERIOD)
def test_period_by_hour_table(hour, ap, word):
    assert vi(f"It is {hour} {ap}.") == f"Bây giờ là {hour} giờ {word}."
    assert vi(f"It is {hour}:30 {ap.lower()}.") == f"Bây giờ là {hour} giờ 30 {word}."


@pytest.mark.parametrize("text,out", [
    ("It is 9 AM EST.", "Bây giờ là 9 giờ sáng EST."), ("It is 7 PM UTC+7.", "Bây giờ là 7 giờ tối UTC+7."),
    ("It is 4:30 PM.", "Bây giờ là 4 giờ 30 chiều."), ("It is 4:00 PM.", "Bây giờ là 4 giờ 00 chiều."),
    ("It is 15:00.", "Bây giờ là 15:00."), ("It is 15:00 GMT+7.", "Bây giờ là 15:00 GMT+7."),
    ("The deadline is March 5.", "Hạn chót là ngày 5 tháng 3."),
    ("The deadline is March 5th.", "Hạn chót là ngày 5 tháng 3."),
    ("The deadline is December 31st.", "Hạn chót là ngày 31 tháng 12."),
    ("The deadline is Monday.", "Hạn chót là thứ Hai."), ("The deadline is Tuesday.", "Hạn chót là thứ Ba."),
    ("The deadline is Wednesday.", "Hạn chót là thứ Tư."), ("The deadline is Thursday.", "Hạn chót là thứ Năm."),
    ("The deadline is Friday.", "Hạn chót là thứ Sáu."), ("The deadline is Saturday.", "Hạn chót là thứ Bảy."),
    ("The deadline is Sunday.", "Hạn chót là Chủ nhật."),
    ("The deadline is Friday, March 5.", "Hạn chót là thứ Sáu, ngày 5 tháng 3."),
    ("The deadline is Friday, March 5th.", "Hạn chót là thứ Sáu, ngày 5 tháng 3."),
    ("It will take 5 years.", "Sẽ mất 5 năm."),
])
def test_exact_localization(text, out):
    assert vi(text) == out
    assert check_quality(text, out) is None


def test_values_and_order_preserved_and_am_pm_distinct():
    assert vi("It is 3 AM.") != vi("It is 3 PM.")
    en = "The deadline is Friday, March 5th."
    assert en_values(en) == vi_values(vi(en)) == ["5", "3"]
    assert en_values("It is 4:30 PM.") == vi_values(vi("It is 4:30 PM.")) == ["4", "30"]


@pytest.mark.parametrize("text", ["It is 3 PM XYZ.", "The deadline is Friday March 5.", "The deadline is Funday, March 5.",
                                  "The deadline is 3/5.", "The deadline is March 5, 2025.", "It is noon.",
                                  "The deadline is Friday, March 32."])
def test_unsupported_forms_fall_back(text):
    assert vi(text) is None


@pytest.mark.parametrize("en,bad", [
    ("It is 3 AM.", "Bây giờ là 3 giờ chiều."), ("It is 3 PM.", "Bây giờ là 3 giờ sáng."),
    ("It is 7 PM.", "Bây giờ là 7 giờ chiều."), ("It is 12 PM.", "Bây giờ là 12 giờ đêm."),
    ("It is 3 PM.", "Bây giờ là 3 giờ."), ("It is 4:30 PM.", "Bây giờ là 30 giờ 4 chiều."),
    ("The deadline is March 5.", "Hạn chót là ngày 3 tháng 5."), ("The deadline is Monday.", "Hạn chót là thứ Ba."),
    ("The deadline is Sunday.", "Hạn chót là thứ Bảy."), ("The deadline is Monday.", "Hạn chót là."),
    ("The deadline is Friday, March 5.", "Hạn chót là thứ Hai, ngày 5 tháng 3."),
])
def test_guard_rejects_wrong_localization(en, bad):
    assert check_quality(en, bad) is not None


def test_template_self_check_rejects_wrong_localization(monkeypatch):
    """The matcher gate is the self-check: a wrong renderer yields None (LLM fallback), never a wrong template."""
    real = slots_time.render_time
    monkeypatch.setattr(slots_time, "render_time", lambda g: real(g).replace("chiều", "sáng"))
    assert vi("It is 3 PM.") is None
    monkeypatch.undo()
    real_date = slots_time.render_date
    monkeypatch.setattr(slots_time, "render_date", lambda mo, d, wd: real_date(mo, 3, wd) if mo else real_date(mo, d, wd))
    assert vi("The deadline is March 5.") is None
    monkeypatch.undo()
    assert vi("It is 3 PM.") == "Bây giờ là 3 giờ chiều."


def test_template_set_version_change_moves_cache_namespace():
    version, _ = load_templates()
    assert version == "1.1.0" and match_template("It is 3 PM.").template_set_version == "1.1.0"
    assert namespace_policy("1.0.0", None) != namespace_policy(version, None)
