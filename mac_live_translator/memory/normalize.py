"""Conservative text normalization and context scoping for exact-match keys."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WS = re.compile(r"\s+")
_WORD = re.compile(r"[\w']+")
CURATED_SCOPE = "*"  # context-independent: only for explicitly curated or verified entries
MAX_AMBIGUOUS_WORDS = 4  # "Yes", "Thank you", "That sounds good": meaning depends on the question asked
_REPLY_STARTS = frozenset({"yes", "no", "okay", "ok", "yeah", "right", "sure", "exactly"})


def normalize(text: str) -> str:
    """NFC, trim, collapse whitespace. Case, punctuation, apostrophes, numbers and negations are kept."""
    return _WS.sub(" ", unicodedata.normalize("NFC", text)).strip()


def is_ambiguous(norm: str) -> bool:
    """Short replies are only safe to reuse in the same conversational context."""
    words = _WORD.findall(norm.casefold())
    return len(words) <= MAX_AMBIGUOUS_WORDS or words[0] in _REPLY_STARTS


def is_reply_opener(norm: str) -> bool:
    """Text that starts like an answer ("Yes, ...", "So ..."): its meaning depends on the question before it."""
    words = _WORD.findall(norm.casefold())
    return not words or words[0] in _REPLY_STARTS or words[0] == "so"


def fingerprint(context: str) -> str:
    """Stable short id of the preceding conversation, or "" when there is none."""
    norm = normalize(context)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16] if norm else ""


def scope_for(norm: str, context: str) -> str | None:
    """Context scope of a key. "" = context-independent text, None = ambiguous with no context (never cached)."""
    if not is_ambiguous(norm):
        return ""
    return fingerprint(context) or None
