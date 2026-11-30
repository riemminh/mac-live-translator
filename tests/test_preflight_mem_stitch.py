"""Stitched multi-fragment finals never enter the full cache (U2 ids 4/6/7)."""

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.translation.models import Fragment
from mac_live_translator.translation.reconcile import maybe_finalize
from tests.test_lifecycle_support import Events, make_scheduler, make_segment, recent

EN = "we ship the release today"
WORDS = EN.split()


def two_frag_seg(vi1="Chúng tôi giao", vi2="hoàn thành hoàn thành"):
    sched = make_scheduler()
    seg, f1 = make_segment(sched, WORDS[:3], final=EN)
    f1.status, f1.vietnamese = "done", vi1
    f2 = Fragment(2, WORDS[3:], "", 0.0)
    f2.status, f2.vietnamese = "done", vi2
    seg.fragments.append(f2)
    return sched, seg


def test_stitched_final_not_committed_nor_served():  # fails pre-fix: stitched final was committed
    sched, seg = two_frag_seg()
    mem = TranslationMemory("m")
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=mem)
    assert ev.of("vietnamese_final")  # still shown to the user
    assert mem.lookup(EN, "", ("full",)) is None
    s2, seg2 = two_frag_seg()  # replay: same sentence again must not hit the cache
    ev2 = Events()
    maybe_finalize(seg2, s2, recent(), ev2, memory=mem)
    assert ev2.of("vietnamese_final")[0]["tier"] == "llm"


def test_single_whole_sentence_final_is_committed():
    sched = make_scheduler()
    seg, f = make_segment(sched, WORDS, final=EN)
    f.status, f.vietnamese = "done", "Hôm nay chúng tôi giao bản phát hành"
    mem = TranslationMemory("m")
    maybe_finalize(seg, sched, recent(), Events(), memory=mem)
    assert mem.lookup(EN, "", ("full",)) is not None


def test_reconciled_whole_pass_is_committed():
    sched, seg = two_frag_seg()
    mem = TranslationMemory("m")
    maybe_finalize(seg, sched, recent(), Events(), reconciled_text="Hôm nay chúng tôi giao bản phát hành", memory=mem)
    assert mem.lookup(EN, "", ("full",)).vi.startswith("Hôm nay")


def test_fragment_entries_still_stored():
    mem = TranslationMemory("m")
    assert mem.commit("we ship the new release", "Chúng tôi giao bản mới", "", "fragment", mem.generation) == "stored"
    assert mem.lookup("we ship the new release", "", ("fragment",)) is not None
