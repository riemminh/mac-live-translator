"""Join the Vietnamese of several fragments into one sentence.

Fragment translation is unchanged; only the glue differs. A stitched text is still unverified: it never enters the
full-sentence cache, and quality checks decide whether it may be shown as a final.
"""

from __future__ import annotations

import re

from mac_live_translator.memory.quality_artifact import has_repeat

_END = re.compile(r"[.!?…:]$")


def _trim_overlap(prev: str, nxt: str) -> str:
    """Drop the head of `nxt` that repeats the tail of `prev` (1 to 4 words), the "doubled" join."""
    a, b = prev.split(), nxt.split()
    for n in range(min(4, len(a), len(b)), 0, -1):
        if [w.casefold().strip(".,;:!?") for w in a[-n:]] == [w.casefold().strip(".,;:!?") for w in b[:n]]:
            return " ".join(b[n:])
    return nxt


def stitch(parts: list[str], source: str = "") -> str:
    """Join non-empty parts: no doubled boundary words, no stray full stop, continuation starts lower-case.

    A doubled boundary is trimmed only when the SOURCE has no repeated words ("no no no" keeps its repeats).
    """
    keep = has_repeat(source)
    out = ""
    for raw in (p.strip() for p in parts):
        if not raw:
            continue
        if not out:
            out = raw
            continue
        nxt = raw if keep else _trim_overlap(out, raw)
        if not nxt:
            continue
        if not _END.search(out) and nxt[:1].isupper() and not nxt.split()[0].isupper():
            nxt = nxt[0].lower() + nxt[1:]  # shortcut: a name is lowered too; guards compare case-insensitively
        out = f"{out} {nxt}"
    return out
