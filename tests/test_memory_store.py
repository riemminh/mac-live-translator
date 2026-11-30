"""Persistent SQLite memory: opt-in, restart, opt-out, clear, async failure. Temp files only."""

import sqlite3
import time

from mac_live_translator.memory.engine import TranslationMemory, build_memory
from mac_live_translator.memory.persistent import PersistentMemory
from mac_live_translator.memory.store import Store
from tests.test_lifecycle_support import Events, wait_for

EN, VI = "We ship the release today.", "Hôm nay chúng tôi giao hàng."


def open_mem(path, errors=None, **kw):
    pm = PersistentMemory(str(path), "m", (errors.append if errors is not None else lambda s: None), **kw)
    return TranslationMemory("m", persistent=pm)


def commit_full(m, en=EN, vi=VI):
    return m.commit(en, vi, "", "full", m.generation)


def test_default_config_creates_no_file(tmp_path, monkeypatch):
    monkeypatch.delenv("MAC_LIVE_TRANSLATOR_MEMORY_DB", raising=False)
    monkeypatch.chdir(tmp_path)
    cfg = type("C", (), {"memory_enabled": True, "translation_model": "m"})()
    m = build_memory(cfg, Events())
    assert m.persistent is None
    commit_full(m)
    m.close()
    assert list(tmp_path.iterdir()) == []


def test_baseline_flag_disables_memory():
    cfg = type("C", (), {"memory_enabled": False, "translation_model": "m"})()
    assert build_memory(cfg, Events()) is None


def test_restart_reloads_verified_full_but_not_fragments(tmp_path):
    db = tmp_path / "app" / "memory.db"
    m = open_mem(db)
    m.verify(EN, VI)  # phase 02.1: only user_verified persists by default
    assert m.commit("We ship the build today", "Chúng tôi giao bản dựng", "", "fragment", m.generation) == "stored"
    m.close()
    m2 = open_mem(db)
    assert wait_for(lambda: m2.lookup(EN, kinds=("full",)) is not None)
    assert m2.lookup(EN).tier == "persistent_exact"
    assert m2.lookup("We ship the build today") is None  # fragments are session-only
    m2.close()
    assert oct(db.stat().st_mode & 0o777) == "0o600"


def test_opt_out_purges_index_and_stops_writes(tmp_path):
    db = tmp_path / "memory.db"
    m = open_mem(db)
    m.verify(EN, VI)
    m.close()
    m2 = open_mem(db)
    assert wait_for(lambda: m2.lookup(EN) is not None)
    m2.session.clear()
    m2.disable_persistent()
    assert m2.lookup(EN) is None
    assert not m2.persistent.put(_entry(m2), m2.persistent.generation)
    m2.close()
    rows = sqlite3.connect(db).execute("SELECT COUNT(*) FROM entries WHERE deleted=0").fetchone()[0]
    assert rows == 1  # disk data stays until clear (documented)


def _entry(m):
    from mac_live_translator.memory.entry import Entry
    return Entry(m._key("x y z", "full", ""), "a")


def test_clear_is_logical_delete_and_fences_old_writes(tmp_path):
    db = tmp_path / "memory.db"
    m = open_mem(db)
    m.verify(EN, VI)
    assert wait_for(lambda: m.persistent._writer._queue.empty())
    time.sleep(0.1)
    m.clear_persistent()
    assert m.commit("We ship late.", "Giao muộn.", "", "full", 0) == "stale generation"
    m.close()
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM entries WHERE deleted=0").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 1  # still on disk: logical delete
    m2 = open_mem(db)
    time.sleep(0.2)
    assert m2.lookup(EN) is None
    m2.close()


def test_ram_index_is_bounded(tmp_path):
    db = tmp_path / "memory.db"
    s = Store(str(db))
    from mac_live_translator.memory.entry import Entry, Key
    s.put_many([Entry(Key("en", "vi", f"sentence number {i} here", "full", "", 1, "m"), f"câu {i}", "user_verified") for i in range(30)])
    s.close()
    m = open_mem(db, index_cap=5)
    assert wait_for(lambda: len(m.persistent._index) == 5)
    m.close()


def test_user_verified_not_overwritten_in_db(tmp_path):
    db = tmp_path / "memory.db"
    m = open_mem(db)
    m.verify(EN, "Bản đã duyệt.")
    m.close()
    s = Store(str(db))
    from mac_live_translator.memory.entry import Entry
    key = open_mem(tmp_path / "x.db")._key(EN, "full", "")
    s.put_many([Entry(key, "bản máy ghi đè")])
    assert s.load("en", "vi", 1, "m", 10)[0].vi == "Bản đã duyệt."
    s.close()


def test_db_failure_is_reported_and_never_blocks(tmp_path):
    bad = tmp_path / "is_a_dir"
    bad.mkdir()
    errors: list[str] = []
    m = open_mem(bad, errors)  # cannot open a directory as a database
    t = time.monotonic()
    commit_full(m)
    assert time.monotonic() - t < 0.5
    assert wait_for(lambda: any("unavailable" in e for e in errors))
    assert m.lookup(EN).tier == "session_exact"  # the session cache still works
    m.close()


def test_write_failure_surfaces_through_events(tmp_path, monkeypatch):
    ev = Events()
    cfg = type("C", (), {"memory_enabled": True, "translation_model": "m", "memory_db_path": str(tmp_path / "m.db"), "memory_persistent": True})()
    m = build_memory(cfg, ev)

    def boom(self, entries):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(Store, "put_many", boom)
    m.verify(EN, VI)
    m.close()
    assert any("write failed" in d["text"] and d["fatal"] is False for d in ev.of("error"))


def test_full_queue_drops_without_blocking(monkeypatch):
    from mac_live_translator.memory import writer
    monkeypatch.setattr(writer, "QUEUE_MAX", 1)
    errors: list[str] = []
    w = writer.Writer("unused", lambda s: None, lambda: 0, errors.append)  # never started: nothing drains
    assert w.put(_entry_for("a b c"), 0) is True
    assert w.put(_entry_for("d e f"), 0) is False
    assert errors and "queue is full" in errors[0]


def _entry_for(text):
    from mac_live_translator.memory.entry import Entry, Key
    return Entry(Key("en", "vi", text, "full", "", 1, "m"), "x")


def test_writer_drops_puts_from_an_older_generation(tmp_path):
    from mac_live_translator.memory.writer import Writer
    gen = [1]
    w = Writer(str(tmp_path / "m.db"), lambda s: None, lambda: gen[0], lambda s: None)
    w.start()
    w.put(_entry_for("old one here"), 0)  # queued before a reset/clear
    w.put(_entry_for("new one here"), 1)
    w.stop()
    texts = [e.key.text for e in Store(str(tmp_path / "m.db")).load("en", "vi", 1, "m", 10)]
    assert texts == ["new one here"]


def test_get_is_dead_after_opt_out_even_if_index_refilled(tmp_path):
    m = open_mem(tmp_path / "m.db")
    m.disable_persistent()
    m.persistent._index.put(_entry(m))
    assert m.persistent.get(_entry(m).key) is None
    m.close()


def test_manage_persisted_edit_delete_reloads_without_old_verified_duplicate(tmp_path):
    from mac_live_translator.memory.entry import Entry, Key
    from mac_live_translator.memory.manage import entries, modify

    path = tmp_path / "memory.db"
    key = Key("en", "vi", EN, "full", "", 1, "translategemma:4b")
    store = Store(str(path))
    store.put_many([Entry(key, "Bản cũ.", "user_verified")])
    store.close()
    memory = open_mem(path)
    old, = entries(memory, "Persistent")
    modify(memory, "Persistent", old, "Bản mới đã xác minh.")
    assert memory.lookup(EN).vi == "Bản mới đã xác minh."
    memory.close()
    memory = open_mem(path)
    edited, = entries(memory, "Persistent")
    assert edited.vi == "Bản mới đã xác minh."
    modify(memory, "Persistent", edited, None)
    assert memory.lookup(EN) is None and entries(memory, "Persistent") == []
    memory.close()
