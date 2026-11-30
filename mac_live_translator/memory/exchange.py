"""JSON import/export with validation. Nothing is read or written unless a function here is called."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.entry import (
    MODEL_GENERATED, RANK, USER_VERIFIED, Entry, Key,
)
from mac_live_translator.memory.normalize import CURATED_SCOPE, is_ambiguous, normalize
from mac_live_translator.memory.quality import check_quality

SCHEMA = "mac-live-translator-memory"
VERSION = 1
MAX_BYTES = 5_000_000
MAX_ENTRIES = 20_000
MAX_TEXT = 1000
_FINGERPRINT = re.compile(r"[0-9a-f]{16}")  # context scope of a short reply (see normalize.fingerprint)


@dataclass
class ImportPreview:
    """Dry-run result. Nothing is stored until apply_import().

    errors: structural problems, the whole file is refused. rejected: rows that fail the commit-time quality or
    scope rules, reported here and skipped on apply. generation/persistent_generation fence a stale preview.
    """
    entries: list[Entry] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    generation: int = 0
    persistent_generation: int = 0
    duplicates: int = 0
    verified_requested: set[Key] = field(default_factory=set)
    foreign_model: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors


def export_json(memory: TranslationMemory, path: str, include_session: bool = False) -> int:
    """Explicit plaintext export of full-sentence entries (persistent index, optionally session). Returns count."""
    sources = [memory.persistent._index] if memory.persistent is not None else []
    if include_session:
        sources.append(memory.session)
    best: dict[Key, Entry] = {}
    for src in sources:
        for e in src.entries():
            if e.key.kind == "full" and (e.key not in best or RANK[e.level] > RANK[best[e.key].level]):
                best[e.key] = e
    return write_entries(memory, path, best.values())


def write_entries(memory: TranslationMemory, path: str, entries: Iterable[Entry],
                  include_fragments: bool = False) -> int:
    rows = [{"en": e.key.text, "vi": e.vi, "scope": e.key.scope, "verified": e.level == USER_VERIFIED,
             **({"kind": e.key.kind} if include_fragments else {})} for e in entries]
    if len(rows) > MAX_ENTRIES:
        raise ValueError("Quá nhiều mục cho một tệp JSON.")
    doc = {"schema": SCHEMA, "version": VERSION, "src_lang": memory.src, "tgt_lang": memory.tgt,
           "model": memory.model, "entries": rows}
    raw = json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Tệp JSON vượt quá giới hạn kích thước.")
    with open(path, "wb") as fh:
        fh.write(raw)
    return len(rows)


def preview_import(raw: str | bytes, memory: TranslationMemory) -> ImportPreview:
    """Validate a JSON document without changing any memory."""
    out = ImportPreview(generation=memory.generation,
                        persistent_generation=memory.persistent.generation if memory.persistent else 0)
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
    out.foreign_model = doc.get("model", memory.model) != memory.model
    seen: set[Key] = set()
    for i, row in enumerate(doc["entries"]):
        key, entry = _row(row, memory)
        if key is None:
            out.errors.append(f"entry {i} invalid")
        elif (why := _refusal(entry, memory)) is not None:
            out.rejected.append(f"entry {i} rejected: {why}")
        elif out.foreign_model and row.get("verified") is not True:
            out.rejected.append(f"entry {i} rejected: different model")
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
    if not (isinstance(en, str) and isinstance(vi, str) and (scope in ("", CURATED_SCOPE) or (isinstance(scope, str) and _FINGERPRINT.fullmatch(scope)))):
        return None, None
    en, vi = normalize(en), normalize(vi)
    if not en or not vi or len(en) > MAX_TEXT or len(vi) > MAX_TEXT or "<think>" in vi.casefold():
        return None, None
    kind = row.get("kind", "full")
    if kind not in ("full", "fragment"):
        return None, None
    key = Key(memory.src, memory.tgt, en, kind, scope, memory.policy, memory.model)
    return key, Entry(key, vi, MODEL_GENERATED, "import")


def _refusal(entry: Entry, memory: TranslationMemory) -> str | None:
    """Same rules as TranslationMemory.commit: quality gate and context scope."""
    reason = check_quality(entry.key.text, entry.vi)
    if reason:
        return reason
    scope = entry.key.scope
    if scope == "" and is_ambiguous(entry.key.text):
        return "ambiguous without context"
    if scope not in ("", CURATED_SCOPE) and not is_ambiguous(entry.key.text):
        return "scope does not match text"
    return None


def apply_import(preview: ImportPreview, memory: TranslationMemory, confirm_verified: bool = False, *, persist: bool = True) -> int:
    """Store a valid preview. Entries are unverified unless the file asks for it AND confirm_verified is True.

    Returns the stored count. Stores nothing when the preview has errors or when the memory was reset, cleared or
    disabled after the preview was made (generation fence). Rows that failed validation are never stored.
    Unverified entries stay session-only unless the persistent store allows them. Higher levels are never replaced.
    """
    if not preview.ok:
        return 0
    out: list[Entry] = []
    for entry in preview.entries:
        entry = replace(entry)
        if confirm_verified and entry.key in preview.verified_requested:
            entry.level = USER_VERIFIED
        elif preview.foreign_model:
            continue
        elif entry.key.scope == CURATED_SCOPE:
            if is_ambiguous(entry.key.text):
                continue  # context-independent only when confirmed verified
            entry.key = replace(entry.key, scope="")
        out.append(entry)
    return memory.store_imported(out, preview.generation, preview.persistent_generation, persist=persist)
