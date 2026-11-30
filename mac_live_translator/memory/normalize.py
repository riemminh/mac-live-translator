"""Conservative text normalization and context scoping for exact-match keys."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WS = re.compile(r"\s+")
_WORD = re.compile(r"[\w']+")
CURATED_SCOPE = "*"  # context-independent: only for explicitly curated or verified entries
MAX_AMBIGUOUS_WORDS = 2  # "Yes", "No", "Okay", "Thank you": meaning depends on the question asked


def normalize(text: str) -> str:
    """NFC, trim, collapse whitespace. Case, punctuation, apostrophes, numbers and negations are kept."""
    return _WS.sub(" ", unicodedata.normalize("NFC", text)).strip()


def is_ambiguous(norm: str) -> bool:
    """Short replies are only safe to reuse in the same conversational context."""
    return len(_WORD.findall(norm)) <= MAX_AMBIGUOUS_WORDS


def fingerprint(context: str) -> str:
    """Stable short id of the preceding conversation, or "" when there is none."""
    norm = normalize(context)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16] if norm else ""


def scope_for(norm: str, context: str) -> str | None:
    """Context scope of a key. "" = context-independent text, None = ambiguous with no context (never cached)."""
    if not is_ambiguous(norm):
        return ""
    return fingerprint(context) or None
