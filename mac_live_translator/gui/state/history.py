"""Bounded, incrementally updated transcript history of confirmed (final, complete) EN/VI pairs."""

from __future__ import annotations

import time
import unicodedata
from bisect import bisect_left
from dataclasses import dataclass


def fold(text: str) -> str:
    """Case- and accent-insensitive form used for search."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).casefold()


@dataclass
class HistoryRow:
    seg_id: int
    en: str
    vi: str
    state: str = "confirmed"  # confirmed | incomplete | pending (pending only appears in views, never stored)
    ts: float | None = None  # wall-clock epoch when the row was first applied in the UI (None = unknown)


@dataclass(frozen=True)
class HistoryChange:
    """Row indices (after the change) a widget must refresh; no whole-transcript rebuild needed."""

    inserted: tuple[int, ...] = ()
    updated: tuple[int, ...] = ()
    removed_front: int = 0


class HistoryModel:
    def __init__(self, max_rows: int = 2000, wall=time.time) -> None:
        self.max_rows = max_rows
        self._wall = wall
        self.rows: list[HistoryRow] = []
        self.oldest_removed = 0
        self.follow_bottom = True
        self.new_below = 0

    def clear(self) -> None:
        self.rows.clear()
        self.oldest_removed = 0
        self.follow_bottom = True
        self.new_below = 0

    def _ids(self) -> list[int]:
        return [r.seg_id for r in self.rows]

    def upsert(self, seg_id: int, en: str, vi: str, state: str) -> HistoryChange:
        """Insert (ordered by segment id, so a late old final lands in place) or update one row."""
        ids = self._ids()
        i = bisect_left(ids, seg_id)
        if i < len(ids) and ids[i] == seg_id:
            row = self.rows[i]
            if row.state == "confirmed" and state != "confirmed":
                return HistoryChange()  # never downgrade
            row.en, row.vi, row.state = en, vi, state
            return HistoryChange(updated=(i,))
        self.rows.insert(i, HistoryRow(seg_id, en, vi, state, self._wall()))
        at_end = i == len(self.rows) - 1
        if not self.follow_bottom and at_end:
            self.new_below += 1
        removed = max(0, len(self.rows) - self.max_rows)
        if removed:
            del self.rows[:removed]
            self.oldest_removed += removed
        return HistoryChange(inserted=(i - removed,) if i >= removed else (), removed_front=removed)

    def set_at_bottom(self, at_bottom: bool) -> None:
        """Widget reports its scroll position; following resumes (and the counter resets) at the bottom."""
        self.follow_bottom = at_bottom
        if at_bottom:
            self.new_below = 0

    def jump_to_latest(self) -> None:
        self.set_at_bottom(True)

    def view(self, query: str = "", mode: str = "Both", include_incomplete: bool = True) -> list[tuple[int, HistoryRow]]:
        """Rows (model index, row) matching the filter. mode: EN | VI | Both."""
        q = fold(query.strip())
        out: list[tuple[int, HistoryRow]] = []
        for i, r in enumerate(self.rows):
            if r.state == "incomplete" and not include_incomplete:
                continue
            hay = {"EN": r.en, "VI": r.vi}.get(mode, r.en + "\n" + r.vi)
            if not q or q in fold(hay):
                out.append((i, r))
        return out

    @staticmethod
    def copy_text(rows: list[HistoryRow], mode: str = "Both") -> str:
        """Plain text for the clipboard, one block per row."""
        blocks = []
        for r in rows:
            lines = ([r.en] if mode in ("EN", "Both") else []) + ([r.vi] if mode in ("VI", "Both") else [])
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)
