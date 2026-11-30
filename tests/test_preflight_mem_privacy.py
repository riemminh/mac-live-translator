"""Persistent memory opt-in: Config decides, the environment can only supply a path. Admin clear helper."""

import sqlite3

import pytest

from mac_live_translator.memory.admin import clear_persistent_db
from mac_live_translator.memory.engine import DB_ENV, build_memory
from mac_live_translator.memory.entry import Entry, Key
from mac_live_translator.memory.store import Store
from tests.test_lifecycle_support import Events

EN, VI = "we ship the release today", "Hôm nay chúng tôi giao hàng"


def cfg(**kw):
    return type("C", (), {"memory_enabled": True, "translation_model": "m", **kw})()


@pytest.fixture
def guard(monkeypatch):
    """Fail the test if a persistent store is created at all."""
    def boom(*a, **k):
        raise AssertionError("PersistentMemory must not be created")
    monkeypatch.setattr("mac_live_translator.memory.engine.PersistentMemory", boom)


def test_env_set_config_off_opens_nothing(tmp_path, monkeypatch, guard):  # fails pre-fix: env enabled persistence
    monkeypatch.setenv(DB_ENV, str(tmp_path / "env.db"))
    m = build_memory(cfg(), Events())
    assert m.persistent is None
    m.commit(EN, VI, "", "full", m.generation)
    m.verify(EN, VI)
    m.close()
    assert list(tmp_path.iterdir()) == []


def test_env_set_config_off_even_with_explicit_path(tmp_path, monkeypatch, guard):  # fails pre-fix
    monkeypatch.setenv(DB_ENV, str(tmp_path / "env.db"))
    m = build_memory(cfg(memory_persistent=False, memory_db_path=str(tmp_path / "x.db")), Events())
    assert m.persistent is None
    m.close()
    assert list(tmp_path.iterdir()) == []


def test_default_config_does_nothing(tmp_path, monkeypatch, guard):
    monkeypatch.delenv(DB_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    from mac_live_translator.config import Config
    c = Config(0, "i", 0, "o")
    assert c.memory_persistent is False and c.memory_db_path == ""
    m = build_memory(c, Events())
    assert m.persistent is None
    m.close()
    assert list(tmp_path.iterdir()) == []


def test_config_on_uses_env_path(tmp_path, monkeypatch):
    db = tmp_path / "env.db"
    monkeypatch.setenv(DB_ENV, str(db))
    m = build_memory(cfg(memory_persistent=True), Events())
    m.verify(EN, VI)
    m.close()
    assert db.exists()


def test_config_on_explicit_path_beats_env(tmp_path, monkeypatch):
    monkeypatch.setenv(DB_ENV, str(tmp_path / "env.db"))
    m = build_memory(cfg(memory_persistent=True, memory_db_path=str(tmp_path / "own.db")), Events())
    m.verify(EN, VI)
    m.close()
    assert (tmp_path / "own.db").exists() and not (tmp_path / "env.db").exists()


def test_config_on_without_any_path_stays_off(monkeypatch, guard):
    monkeypatch.delenv(DB_ENV, raising=False)
    assert build_memory(cfg(memory_persistent=True), Events()).persistent is None


def test_truthy_non_bool_does_not_opt_in(tmp_path, monkeypatch, guard):
    monkeypatch.setenv(DB_ENV, str(tmp_path / "env.db"))
    assert build_memory(cfg(memory_persistent="false"), Events()).persistent is None


def make_db(path):
    s = Store(str(path))
    s.put_many([Entry(Key("en", "vi", EN, "full", "", 1, "m"), VI, "user_verified")])
    s.close()


def test_clear_removes_rows_and_files(tmp_path):
    db = tmp_path / "m.db"
    make_db(db)
    (tmp_path / "m.db-wal").write_bytes(b"x")
    (tmp_path / "other.txt").write_text("keep")
    r = clear_persistent_db(str(db))
    assert r.ok and r.rows_deleted == 1 and r.files_removed >= 1
    assert not db.exists() and not (tmp_path / "m.db-wal").exists()
    assert (tmp_path / "other.txt").read_text() == "keep"


def test_clear_missing_file_is_ok_and_creates_nothing(tmp_path):
    r = clear_persistent_db(str(tmp_path / "none.db"))
    assert r.ok and r.files_removed == 0 and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("bad", ["", "   ", "/", "~", "."])
def test_clear_refuses_unsafe_paths(bad):
    assert not clear_persistent_db(bad).ok


def test_clear_refuses_directory_and_foreign_sqlite(tmp_path):
    assert not clear_persistent_db(str(tmp_path)).ok
    other = tmp_path / "o.db"
    c = sqlite3.connect(other)
    c.execute("CREATE TABLE t (a)")
    c.commit()
    c.close()
    r = clear_persistent_db(str(other))
    assert not r.ok and other.exists()
