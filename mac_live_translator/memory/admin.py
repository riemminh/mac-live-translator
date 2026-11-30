"""Safe admin helper: wipe a persistent memory database file (for the UI delete button)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ClearResult:
    ok: bool
    rows_deleted: int = 0
    files_removed: int = 0
    error: str = ""


def _refuse(path: str) -> str:
    if not isinstance(path, str) or not path.strip():
        return "empty path"
    p = Path(path).expanduser()
    if p.name in ("", ".", "..") or p.resolve() == Path.home().resolve() or p.resolve().parent == p.resolve():
        return "unsafe path"
    if p.is_dir() or p.is_symlink():
        return "not a regular file"
    return ""


def clear_persistent_db(path: str) -> ClearResult:
    """Delete all rows (logical + physical), then remove the db file and its -wal/-shm. Touches nothing else.

    A missing file is success (nothing to delete). Only a SQLite file with an `entries` table is accepted.
    Call it while no session writes to the file (stop the pipeline first).
    """
    reason = _refuse(path)
    if reason:
        return ClearResult(False, error=reason)
    file = Path(path).expanduser()
    if not file.exists():
        return ClearResult(True)
    rows = 0
    try:
        db = sqlite3.connect(file)
        try:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='entries'").fetchone():
                return ClearResult(False, error="not a translation memory database")
            rows = db.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
            with db:
                db.execute("DELETE FROM entries")
            db.execute("VACUUM")
        finally:
            db.close()
        removed = 0
        for f in (file, Path(f"{file}-wal"), Path(f"{file}-shm")):
            if f.is_file():
                f.unlink()
                removed += 1
        return ClearResult(True, rows, removed)
    except (sqlite3.Error, OSError) as exc:
        return ClearResult(False, rows, error=str(exc))
