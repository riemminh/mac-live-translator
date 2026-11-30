"""Phase 06 quality guards: adversarial pairs, short answers, invalid finals, stitching."""

import pytest

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.translation.models import Fragment
from mac_live_translator.translation.reconcile import maybe_finalize
from mac_live_translator.translation.reconcile_stitch import stitch
from tests.test_lifecycle_support import Events, make_scheduler, make_segment, recent

BAD = [  # (en, vi, why): each is a real or adversarial model failure
    ("Please ask John to send the file.", "Vui lòng yêu cầu gửi tệp.", "name dropped"),
    ("Please ask John to send the file.", "Vui lòng nhờ Jack gửi tệp.", "name changed"),
    ("The meeting starts at 3:30.", "Cuộc họp bắt đầu lúc 3:30 chiều.", "invented period"),
    ("The meeting starts at 3:30.", "Cuộc họp bắt đầu lúc 15:30.", "invented 24h"),
    ("The meeting starts at 25 PM.", "Cuộc họp bắt đầu lúc 14:00.", "impossible time"),
    ("The call is at 9 AM PST.", "Cuộc gọi lúc 9 giờ sáng.", "timezone lost"),
    ("We cannot ship it today.", "Chúng tôi giao nó hôm nay.", "negation lost"),
    ("Can you explain why it is cleared?", 'Bạn giải thích tại sao nó bị xóa không?" --> "Bạn giải thích lý do nó bị xóa?', "arrow"),
    ("We finished the report today.", "Chúng tôi hoàn thành hoàn thành báo cáo hôm nay.", "repeated"),
    ("Let me summarize what we agreed so far.", "Hãy để tôi tóm tắt let me summarize what we agreed.", "english leak"),
    ("We shipped the release. Please update the docs now.", "Chúng tôi đã phát hành bản này.", "sentence dropped"),
]


@pytest.mark.parametrize("en,vi,why", BAD, ids=[b[2] for b in BAD])
def test_guard_rejects(en, vi, why):
    assert check_quality(en, vi) is not None


GOOD = [
    ("Please ask John to send the file.", "Vui lòng nhờ John gửi tệp."),
    ("The meeting starts at 3:30.", "Cuộc họp bắt đầu lúc 3:30."),
    ("The call is at 9 AM PST.", "Cuộc gọi lúc 9 giờ sáng PST."),
    ("We shipped the release. Please update the docs now.", "Chúng tôi đã phát hành bản này. Vui lòng cập nhật tài liệu ngay."),
    ("Go slowly.", "Đi từ từ."),
]


@pytest.mark.parametrize("en,vi", GOOD)
def test_guard_accepts_faithful(en, vi):
    assert check_quality(en, vi) is None


@pytest.mark.parametrize("en,vi", [("Yes.", "Vâng."), ("No.", "Không."), ("Okay.", "Được rồi."), ("Sure.", "Chắc chắn rồi."),
                                   ("Yes. Thanks.", "Vâng. Cảm ơn."), ("Okay, sure.", "Được, chắc chắn.")])
def test_short_answers_are_not_rejected(en, vi):  # regression: yes/no/okay/sure must survive every guard
    assert check_quality(en, vi) is None


def final_of(vi_parts, en, words_split=None):
    sched = make_scheduler()
    words = en.split()
    cut = words_split or len(words)
    seg, f1 = make_segment(sched, words[:cut], final=en)
    f1.status, f1.vietnamese = "done", vi_parts[0]
    if len(vi_parts) > 1:
        f2 = Fragment(2, words[cut:], "", 0.0)
        f2.status, f2.vietnamese = "done", vi_parts[1]
        seg.fragments.append(f2)
    return sched, seg


def test_invalid_translation_is_incomplete_and_never_cached():
    en = "The meeting starts at 3:30."
    sched, seg = final_of(["Cuộc họp bắt đầu lúc 15:30."], en)
    mem, ev = TranslationMemory("m"), Events()
    maybe_finalize(seg, sched, recent(), ev, memory=mem)
    final = ev.of("vietnamese_final")[0]
    assert final["incomplete"] is True and ev.of("translation_incomplete")[0]["reason"]
    assert mem.lookup(en, "", ("full",)) is None


def test_valid_translation_is_final_and_cached():
    en = "The meeting starts at 3:30."
    sched, seg = final_of(["Cuộc họp bắt đầu lúc 3:30."], en)
    mem, ev = TranslationMemory("m"), Events()
    maybe_finalize(seg, sched, recent(), ev, memory=mem)
    assert ev.of("vietnamese_final")[0]["incomplete"] is False and not ev.of("translation_incomplete")
    assert mem.lookup(en, "", ("full",)) is not None


def test_short_answer_final_is_complete():
    sched, seg = final_of(["Vâng."], "Yes.")
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=TranslationMemory("m"))
    assert ev.of("vietnamese_final")[0]["incomplete"] is False


def test_stitch_fixes_doubled_boundary_and_capital():
    assert stitch(["Chúng tôi đã cập nhật", "Vui lòng cung cấp tài liệu"]) == "Chúng tôi đã cập nhật vui lòng cung cấp tài liệu"
    assert stitch(["Chúng tôi giao hàng", "giao hàng hôm nay"]) == "Chúng tôi giao hàng hôm nay"
    assert stitch(["Xong rồi.", "Cảm ơn"]) == "Xong rồi. Cảm ơn"  # a finished sentence keeps its capital


def test_stitched_doubled_final_is_flagged_incomplete():  # real replay shape: id 7 doubled
    en = "we ship the release today"
    sched, seg = final_of(["Chúng tôi giao", "hoàn thành hoàn thành"], en, 3)
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=TranslationMemory("m"))
    assert ev.of("vietnamese_final")[0]["incomplete"] is True
