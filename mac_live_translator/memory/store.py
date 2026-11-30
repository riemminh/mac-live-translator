"""SQLite persistence for translation memory. Used from ONE thread (the writer) only."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from mac_live_translator.memory.entry import RANK, Entry, Key

SCHEMA_VERSION = 1
_COLS = "src, tgt, text, kind, scope, policy, model"
_RANK_SQL = "CASE {t}level WHEN 'user_verified' THEN 3 WHEN 'guard_checked' THEN 2 ELSE 1 END"


class Store:
    """Parameterized SQL only. Deletion is logical (deleted=1): rows stay in the file until it is removed."""

    def __init__(self, path: str) -> None:
        file = Path(path).expanduser()
        file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(file)
        os.chmod(file, 0o600)
        self._migrate()

    def _migrate(self) -> None:
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError(f"memory database schema {version} is newer than supported {SCHEMA_VERSION}")
        if version < 1:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS entries ("
                "src TEXT, tgt TEXT, text TEXT, kind TEXT, scope TEXT, policy INTEGER, model TEXT, "
                "vi TEXT NOT NULL, level TEXT NOT NULL, origin TEXT NOT NULL, updated REAL NOT NULL, "
                "hits INTEGER NOT NULL DEFAULT 0, deleted INTEGER NOT NULL DEFAULT 0, "
                f"PRIMARY KEY ({_COLS}))"
            )
            self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            self.db.commit()

    def load(self, src: str, tgt: str, policy: int, model: str, limit: int, verified_only: bool = False) -> list[Entry]:
        """Newest/most-used live entries for this model and policy, bounded by limit.

        user_verified rows of ANY other policy/model are carried over (the user's own text, re-keyed to the current
        namespace in RAM only). Model-made rows of another namespace stay on disk, unused.
        """
        only = "AND level = 'user_verified' " if verified_only else ""
        rows = self.db.execute(
            "SELECT text, kind, scope, vi, level, origin, updated, hits FROM entries "
            "WHERE deleted = 0 AND src = ? AND tgt = ? AND ((policy = ? AND model = ?) OR level = 'user_verified') "
            + only + f"ORDER BY {_RANK_SQL.format(t='')} DESC, (policy = ? AND model = ?) DESC, hits DESC, updated DESC LIMIT ?",
            (src, tgt, policy, model, policy, model, limit),
        ).fetchall()
        return [Entry(Key(src, tgt, r[0], r[1], r[2], policy, model), r[3], r[4], r[5], r[6], r[7]) for r in rows]

    def put_many(self, entries: list[Entry]) -> int:
        with self.db:
            return self._put_many(entries)

    def _put_many(self, entries: list[Entry]) -> int:
        """Upsert. A stored row is replaced only by a strictly higher level, or when it was deleted."""
        rank = _RANK_SQL.format(t="entries.")
        new_rank = _RANK_SQL.format(t="excluded.")
        sql = (
            f"INSERT INTO entries ({_COLS}, vi, level, origin, updated, hits, deleted) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0) "
            f"ON CONFLICT({_COLS}) DO UPDATE SET vi=excluded.vi, level=excluded.level, "
            "origin=excluded.origin, updated=excluded.updated, deleted=0 "
            f"WHERE entries.deleted = 1 OR {new_rank} > {rank}"
        )
        rows = [
            (k.src, k.tgt, k.text, k.kind, k.scope, k.policy, k.model, e.vi, e.level, e.origin, e.updated, e.hits)
            for e in entries for k in (e.key,) if e.level in RANK
        ]
        return self.db.executemany(sql, rows).rowcount

    def import_verified(self, rows: list[Entry]) -> set[Key]:
        """Keep existing approvals, including verified rows from a previous namespace."""
        added: set[Key] = set()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for entry in rows:
                key = entry.key
                approved = self.db.execute(
                    "SELECT 1 FROM entries WHERE src=? AND tgt=? AND text=? AND kind=? AND scope=? "
                    "AND deleted=0 AND level='user_verified' LIMIT 1",
                    (key.src, key.tgt, key.text, key.kind, key.scope),
                ).fetchone()
                if not approved and self._put_many([entry]):
                    added.add(key)
        return added

    def change(self, key: Key, replacement: Entry | None) -> None:
        """Remove eligible copies, including carried-over approvals, in one transaction."""
        with self.db:
            self.db.execute(
                "UPDATE entries SET deleted=1 WHERE src=? AND tgt=? AND text=? AND kind=? AND scope=? "
                "AND ((policy=? AND model=?) OR level='user_verified')",
                (key.src, key.tgt, key.text, key.kind, key.scope, key.policy, key.model),
            )
            if replacement is not None:
                self._put_many([replacement])

    def clear(self) -> int:
        """Logical delete of every entry. Returns the number of rows marked."""
        with self.db:
            return self.db.execute("UPDATE entries SET deleted = 1 WHERE deleted = 0").rowcount

    def close(self) -> None:
        self.db.close()
