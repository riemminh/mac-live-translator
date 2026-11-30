"""JSON import/export with validation. Nothing is read or written unless a function here is called."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.entry import (
    MODEL_GENERATED, POLICY_VERSION, USER_VERIFIED, Entry, Key,
)
from mac_live_translator.memory.normalize import CURATED_SCOPE, normalize

SCHEMA = "mac-live-translator-memory"
VERSION = 1
MAX_BYTES = 5_000_000
MAX_ENTRIES = 20_000
MAX_TEXT = 1000


@dataclass
class ImportPreview:
    """Dry-run result. Nothing is stored until apply_import()."""
    entries: list[Entry] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    duplicates: int = 0
    verified_requested: set[Key] = field(default_factory=set)

    @property
    def ok(self) -> bool:
        return not self.errors


def export_json(memory: TranslationMemory, path: str, include_session: bool = False) -> int:
    """Explicit plaintext export of full-sentence entries (persistent index, optionally session). Returns count."""
    sources = [memory.persistent._index] if memory.persistent is not None else []
    if include_session:
        sources.append(memory.session)
    rows = [
        {"en": e.key.text, "vi": e.vi, "scope": e.key.scope, "verified": e.level == USER_VERIFIED}
        for src in sources for e in src.entries() if e.key.kind == "full"
    ]
    doc = {"schema": SCHEMA, "version": VERSION, "src_lang": memory.src, "tgt_lang": memory.tgt,
           "model": memory.model, "entries": rows}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    return len(rows)


def preview_import(raw: str | bytes, memory: TranslationMemory) -> ImportPreview:
    """Validate a JSON document without changing any memory."""
    out = ImportPreview()
    if len(raw) > MAX_BYTES:
        out.errors.append(f"file larger than {MAX_BYTES} bytes")
        return out
    try:
        doc = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        out.errors.append(f"not valid JSON: {exc}")
        return out
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        out.errors.append("unknown schema")
    elif doc.get("version") != VERSION:
        out.errors.append(f"unsupported version {doc.get('version')!r}")
    elif (doc.get("src_lang"), doc.get("tgt_lang")) != (memory.src, memory.tgt):
        out.errors.append("language pair mismatch")
    elif not isinstance(doc.get("entries"), list) or len(doc["entries"]) > MAX_ENTRIES:
        out.errors.append(f"entries must be a list of at most {MAX_ENTRIES}")
    if out.errors:
        return out
    seen: set[Key] = set()
    for i, row in enumerate(doc["entries"]):
        key, entry = _row(row, memory)
        if key is None:
            out.errors.append(f"entry {i} invalid")
        elif key in seen:
            out.duplicates += 1
        else:
            seen.add(key)
            out.entries.append(entry)
            if isinstance(row.get("verified"), bool) and row["verified"]:
                out.verified_requested.add(key)
    return out


def _row(row: object, memory: TranslationMemory) -> tuple[Key | None, Entry | None]:
    if not isinstance(row, dict):
        return None, None
    en, vi, scope = row.get("en"), row.get("vi"), row.get("scope", "")
    if not (isinstance(en, str) and isinstance(vi, str) and scope in ("", CURATED_SCOPE)):
        return None, None
    en, vi = normalize(en), normalize(vi)
    if not en or not vi or len(en) > MAX_TEXT or len(vi) > MAX_TEXT or "<think>" in vi.casefold():
        return None, None
    key = Key(memory.src, memory.tgt, en, "full", scope, POLICY_VERSION, memory.model)
    return key, Entry(key, vi, MODEL_GENERATED, "import")


def apply_import(preview: ImportPreview, memory: TranslationMemory, confirm_verified: bool = False) -> int:
    """Store a valid preview. Entries are unverified unless the file asks for it AND confirm_verified is True.

    A refused preview (errors) stores nothing. Existing higher-level entries are never replaced.
    """
    if not preview.ok:
        return 0
    count = 0
    for entry in preview.entries:
        if confirm_verified and entry.key in preview.verified_requested:
            entry.level = USER_VERIFIED
        elif entry.key.scope == CURATED_SCOPE:
            entry.key = replace(entry.key, scope="")  # context-independent only when confirmed verified
        count += int(memory.session.put(entry))
        if memory.persistent is not None:
            memory.persistent.put(entry, memory.persistent.generation)
    return count
