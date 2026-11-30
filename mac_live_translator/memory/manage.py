"""Explicit memory operations, called from the manager's background thread."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from typing import Iterator

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.entry import USER_VERIFIED, Entry, Key
from mac_live_translator.memory.exchange import (
    MAX_BYTES, MAX_TEXT, ImportPreview, apply_import, preview_import, write_entries,
)
from mac_live_translator.memory.normalize import normalize


def entries(memory: TranslationMemory, tab: str) -> list[Entry]:
    if tab == "Session":
        return memory.session.entries()
    if tab == "Persistent":
        return memory.persistent.entries().result() if memory.persistent else []
    preloaded = memory.chain.preloaded if memory.chain else None
    if preloaded is None:
        return []
    hits = preloaded.hit_counts()
    return [replace(preloaded.to_entry(e, memory.model, memory.policy), origin=f"preloaded / {e.domain}",
                    hits=hits.get(e.en, 0)) for e in preloaded.entries]


@contextmanager
def _edit_persistent(memory: TranslationMemory, expected: int | None = None) -> Iterator[bool]:
    """Fence model commits before enqueue and after completion, without holding a lock during SQLite."""
    with memory._lock:
        entered = not (memory.closed or memory.editing or
                       (expected is not None and expected != memory.generation))
        if entered:
            memory.editing = True
            memory.generation += 1
    try:
        yield entered
    finally:
        if entered:
            with memory._lock:
                memory.generation += 1
                memory.editing = False


def _invalidate_session(memory: TranslationMemory, keys: set[Key]) -> None:
    for key in keys:
        memory.session.delete(key)


def modify(memory: TranslationMemory, tab: str, old: Entry, vi: str | None) -> None:
    replacement = None
    if vi is not None:
        vi = normalize(vi)
        if not vi or len(vi) > MAX_TEXT or "<think>" in vi.casefold():
            raise ValueError("Bản dịch trống hoặc không hợp lệ.")
        replacement = Entry(old.key, vi, USER_VERIFIED, "user", hits=old.hits)
    elif tab == "Preloaded":
        raise ValueError("Preloaded chỉ đọc.")
    if tab == "Persistent":
        assert memory.persistent is not None
        with _edit_persistent(memory) as entered:
            if not entered:
                raise RuntimeError("Memory is busy or closed")
            memory.persistent.change(old.key, replacement, lock=memory._lock,
                                     publish=lambda keys: _invalidate_session(memory, keys)).result()
        return
    with memory._lock:
        if memory.closed or memory.editing:
            raise RuntimeError("Memory is busy or closed")
        memory.generation += 1
        if replacement is None:
            memory.session.delete(old.key)
        else:
            memory.session.put(replacement, replace_existing=True)


def clear(memory: TranslationMemory, tab: str) -> None:
    if tab == "Session":
        memory.reset_session()
    elif tab == "Persistent" and memory.persistent is not None:
        with _edit_persistent(memory) as entered:
            if not entered:
                raise RuntimeError("Memory is busy or closed")
            memory.persistent.change(None).result()
            # Session and Persistent clears are scoped to their respective tabs.


def export_file(memory: TranslationMemory, tab: str, path: str) -> int:
    return write_entries(memory, path, entries(memory, tab), include_fragments=True)


def import_preview(memory: TranslationMemory, path: str) -> ImportPreview:
    with open(path, "rb") as file:
        return preview_import(file.read(MAX_BYTES + 1), memory)


def import_rows(memory: TranslationMemory, tab: str, preview: ImportPreview, verified: bool) -> int:
    if tab == "Session":
        return apply_import(preview, memory, verified, persist=False)
    assert memory.persistent is not None
    if (not verified or not preview.ok or preview.generation != memory.generation
            or preview.persistent_generation != memory.persistent.generation):
        return 0
    rows = [replace(e, level=USER_VERIFIED, origin="import") for e in preview.entries
            if e.key in preview.verified_requested and e.key.kind == "full"]
    if not rows:
        return 0

    with _edit_persistent(memory, preview.generation) as entered:
        if not entered:
            return 0
        return memory.persistent.save_import(
            rows, lambda keys: _invalidate_session(memory, keys), memory._lock).result()
