"""Persistence policy: only user_verified (or explicitly approved) entries persist and are reused from SQLite."""

import sqlite3

from mac_live_translator.memory.engine import TranslationMemory, build_memory
from mac_live_translator.memory.entry import Entry, Key
from mac_live_translator.memory.persistent import PersistentMemory
from mac_live_translator.memory.store import Store
from tests.test_lifecycle_support import Events, wait_for

EN, VI = "We ship the release today.", "Hôm nay chúng tôi giao hàng."


def open_mem(path, **kw):
    pm = PersistentMemory(str(path), "m", lambda s: None, **kw)
    return TranslationMemory("m", persistent=pm)


def rows(db):
    return sqlite3.connect(db).execute("SELECT level FROM entries WHERE deleted=0").fetchall()


def test_unverified_commit_is_session_only_and_never_written(tmp_path):
    db = tmp_path / "m.db"
    m = open_mem(db)
    assert m.commit(EN, VI, "", "full", m.generation) == "stored"
    assert m.lookup(EN).tier == "session_exact"
    m.close()
    assert rows(db) == []
    m2 = open_mem(db)
    assert m2.lookup(EN) is None
    m2.close()


def test_approve_persists_and_survives_restart(tmp_path):
    db = tmp_path / "m.db"
    m = open_mem(db)
    assert not m.approve(EN)  # nothing cached yet
    m.commit(EN, VI, "", "full", m.generation)
    assert m.approve(EN)
    assert m.lookup(EN).level == "user_verified"
    m.close()
    assert rows(db) == [("user_verified",)]
    m2 = open_mem(db)
    assert wait_for(lambda: m2.lookup(EN) is not None)
    assert m2.lookup(EN).tier == "persistent_exact"
    m2.close()


def test_nothing_approves_automatically(tmp_path):
    m = open_mem(tmp_path / "m.db")
    for _ in range(5):
        m.commit(EN, VI, "", "full", m.generation)
        m.lookup(EN)
    assert m.lookup(EN).level == "model_generated"
    m.close()


def test_legacy_unverified_rows_are_kept_on_disk_but_not_reused(tmp_path):
    db = tmp_path / "m.db"
    s = Store(str(db))
    key = Key("en", "vi", EN, "full", "", 1, "m")
    s.put_many([Entry(key, VI, "guard_checked"), Entry(Key("en", "vi", "Please ship it to the team now.", "full", "", 1, "m"), "x", "user_verified")])
    s.close()
    m = open_mem(db)
    assert wait_for(lambda: m.lookup("Please ship it to the team now.") is not None)
    assert m.lookup(EN) is None  # old unverified row is not reused
    m.close()
    assert len(rows(db)) == 2  # and not deleted
    m2 = open_mem(db, allow_unverified=True)  # even with opt-in, a row of another engine namespace stays unused
    assert wait_for(lambda: m2.lookup("Please ship it to the team now.") is not None)
    assert m2.lookup(EN) is None
    m2.close()


def test_unverified_rows_do_not_crowd_out_verified_in_the_capped_index(tmp_path):
    db = tmp_path / "m.db"
    s = Store(str(db))
    mk = lambda i, lvl: Entry(Key("en", "vi", f"the sentence number {i} is here", "full", "", 1, "m"), "v", lvl)  # noqa: E731
    s.put_many([mk(i, "guard_checked") for i in range(20)] + [mk(99, "user_verified")])
    s.close()
    m = open_mem(db, index_cap=3)
    assert wait_for(lambda: m.lookup("the sentence number 99 is here") is not None)
    m.close()


def test_persist_unverified_flag_restores_old_behaviour(tmp_path):
    db = tmp_path / "m.db"
    cfg = type("C", (), {"memory_enabled": True, "translation_model": "m", "memory_db_path": str(db), "memory_persistent": True,
                         "memory_persist_unverified": True})()
    m = build_memory(cfg, Events())
    m.commit(EN, VI, "", "full", m.generation)
    m.close()
    assert rows(db) == [("model_generated",)]
    cfg.memory_persist_unverified = False
    m2 = build_memory(cfg, Events())
    assert m2.persistent.allow_unverified is False
    m2.close()


def test_approve_never_overwrites_user_verified_and_ambiguous_needs_context(tmp_path):
    m = open_mem(tmp_path / "m.db")
    m.verify(EN, "Bản đã duyệt.")
    m.commit(EN, VI, "", "full", m.generation)
    assert m.approve(EN)
    assert m.lookup(EN).vi == "Bản đã duyệt."
    m.commit("Yes.", "Vâng.", "Do you agree?", "full", m.generation)
    assert not m.approve("Yes.")  # different (empty) context: nothing cached there
    assert m.approve("Yes.", "Do you agree?")
    m.close()


def test_sqlite_write_lock_does_not_block_lookup_or_publish_uncommitted_edit(tmp_path):
    from dataclasses import replace

    path = tmp_path / "memory.db"
    memory = open_mem(path)
    memory.verify(EN, VI)
    old, = memory.persistent.entries().result(timeout=2)
    memory.reset_session()
    lock = sqlite3.connect(path)
    lock.execute("BEGIN IMMEDIATE")
    try:
        change = memory.persistent.change(old.key, replace(old, vi="Bản mới."))
        assert not change.done()
        assert memory.lookup(EN).vi == VI
    finally:
        lock.rollback()
        lock.close()
    change.result(timeout=2)
    assert memory.lookup(EN).vi == "Bản mới."
    memory.close()


def test_manager_delete_fences_commits_during_sqlite_wait_and_keeps_unrelated_write(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from mac_live_translator.memory.manage import entries, modify

    path = tmp_path / "memory.db"
    memory = open_mem(path, allow_unverified=True)
    memory.verify(EN, VI)
    old, = entries(memory, "Persistent")
    generation = memory.generation
    other = "We will review the build tomorrow."
    lock = sqlite3.connect(path)
    lock.execute("BEGIN IMMEDIATE")
    with ThreadPoolExecutor() as pool:
        try:
            assert memory.verify(other, "Ngày mai chúng tôi sẽ xem xét bản dựng.")
            deletion = pool.submit(modify, memory, "Persistent", old, None)
            assert wait_for(lambda: memory.generation != generation)
            during = memory.generation
            assert not deletion.done()
            assert memory.commit(EN, VI, "", "full", generation) == "stale generation"
            assert memory.commit(EN, VI, "", "full", during) == "stale generation"
        finally:
            lock.rollback()
            lock.close()
        deletion.result(timeout=2)
    assert memory.commit(EN, VI, "", "full", during) == "stale generation"
    assert memory.lookup(EN) is None
    assert [e.key.text for e in entries(memory, "Persistent")] == [other]
    memory.close()
    reloaded = open_mem(path, allow_unverified=True)
    assert [e.key.text for e in entries(reloaded, "Persistent")] == [other]
    reloaded.close()
