"""maybe_finalize emits translation_incomplete and flags the final when source coverage is incomplete."""

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.translation.reconcile import maybe_finalize
from tests.test_lifecycle_support import Events, make_scheduler, make_segment, recent


def test_incomplete_coverage_emits_event_not_final():
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship", "the"], final="we ship the release")
    frag.status, frag.vietnamese = "done", "chúng tôi giao"
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev, memory=TranslationMemory("m"))
    inc = ev.of("translation_incomplete")
    assert len(inc) == 1 and ev.of("vietnamese_final")[0]["incomplete"] is True
    assert (inc[0]["id"], inc[0]["covered"], inc[0]["total"]) == (seg.id, 3, 4)
    assert inc[0]["text"] == "chúng tôi giao" and "revision" in inc[0]


def test_complete_coverage_has_no_incomplete_event():
    sched = make_scheduler()
    seg, frag = make_segment(sched, ["we", "ship"], final="we ship")
    frag.status, frag.vietnamese = "done", "giao"
    ev = Events()
    maybe_finalize(seg, sched, recent(), ev)
    assert ev.of("vietnamese_final") and not ev.of("translation_incomplete") and not ev.of("vietnamese_final")[0]["incomplete"]
