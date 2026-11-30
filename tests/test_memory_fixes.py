"""Regression tests for the Phase 02B review fixes (F1, F3, F4, F5, F6)."""

import threading

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.entry import Entry, Key
from mac_live_translator.memory.normalize import scope_for
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.memory.session import LruMemory
from mac_live_translator.memory.store import Store
from mac_live_translator.memory.writer import QUEUE_MAX, Writer


def _entry(text="a b c d e f", level="model_generated"):
    return Entry(Key("en", "vi", text, "full", "", 1, "m"), "x", level)


def test_f1_numbers_compared_in_order():
    assert check_quality("from 3 to 5", "từ 5 đến 3") == "number mismatch"
    assert check_quality("from 3 to 5", "từ 3 đến 5") is None


def test_f3_reply_openers_and_four_words_need_context():
    for text in ("Yes, I do.", "Sure, we can ship it on Friday.", "Thank you so much"):
        assert scope_for(text, "") is None
        assert scope_for(text, "Do you agree?")
    assert scope_for("We ship the release today.", "") == ""


def test_f4_clear_survives_full_queue(tmp_path):
    w = Writer(str(tmp_path / "m.db"), lambda s: None, lambda: 0, lambda m: None)
    for _ in range(QUEUE_MAX):
        w.put(_entry(), 0)
    cleared = w.submit(Store.clear)
    w.start()
    assert cleared.result(timeout=3) == 1
    w.stop()
    store = Store(str(tmp_path / "m.db"))
    assert store.db.execute("SELECT COUNT(*) FROM entries WHERE deleted=0").fetchone()[0] == 0
    store.close()


class _SlowPersistent:
    generation = 0

    def __init__(self):
        self.entered, self.release = threading.Event(), threading.Event()

    def get(self, key):
        return None

    def put(self, entry, gen):
        self.entered.set()
        self.release.wait(2)

    def clear(self):
        pass


def test_f4_clear_waits_for_commit_in_flight():
    p = _SlowPersistent()
    m = TranslationMemory("m", persistent=p)
    t = threading.Thread(target=m.commit, args=("We ship the release today.", "Hôm nay chúng tôi giao hàng.", "", "full", 0))
    t.start()
    assert p.entered.wait(2)
    c = threading.Thread(target=m.clear_persistent)
    c.start()
    c.join(0.3)
    assert c.is_alive()  # generation bump waits until the commit finished its put
    p.release.set()
    t.join(2)
    c.join(2)
    assert not c.is_alive()


class _BadStore:
    def __init__(self):
        self.fail = True

    def put_many(self, entries):
        if self.fail:
            raise RuntimeError("disk")

    def clear(self):
        pass


def test_f5_db_failure_reported_once_until_recovered():
    errors: list[str] = []
    w = Writer("x", lambda s: None, lambda: 0, errors.append)
    store = _BadStore()
    ops = [("put", _entry(), 0)]
    w._apply(store, ops)
    w._apply(store, ops)
    assert len(errors) == 1
    store.fail = False
    w._apply(store, ops)
    store.fail = True
    w._apply(store, ops)
    assert len(errors) == 2


def test_f6_llm_result_is_model_generated():
    m = TranslationMemory("m")
    assert m.commit("We ship the release today.", "Hôm nay chúng tôi giao hàng.", "", "full", 0) == "stored"
    assert m.lookup("We ship the release today.").level == "model_generated"


def test_f6_lru_keeps_verified_entries():
    lru = LruMemory(2)
    lru.put(_entry("v one two three four five", "user_verified"))
    lru.put(_entry("a one two three four five"))
    lru.put(_entry("b one two three four five"))
    texts = {e.key.text for e in lru.entries()}
    assert "v one two three four five" in texts and len(texts) == 2
