"""Explicit memory operations, called from the manager's background thread."""

from __future__ import annotations

from dataclasses import replace

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.entry import USER_VERIFIED, Entry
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
        memory.persistent.change(old.key, replacement).result()
    with memory._lock:
        memory.generation += 1
        if tab == "Persistent":
            # A same-key session copy otherwise shadows an edited/deleted persistent value.
            memory.session.delete(old.key)
        elif replacement is None:
            memory.session.delete(old.key)
        else:
            memory.session.put(replacement, replace_existing=True)


def clear(memory: TranslationMemory, tab: str) -> None:
    if tab == "Session":
        memory.reset_session()
    elif tab == "Persistent" and memory.persistent is not None:
        memory.persistent.change(None).result()
        with memory._lock:
            memory.generation += 1
            # Session entries are deliberately retained by a persistent-only clear.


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

    return memory.persistent.save_import(rows).result()
