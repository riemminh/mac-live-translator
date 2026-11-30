"""Live caption state keyed by (segment id, revision). EN and VI never share a global 'current id'."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

RANK = {"draft": 0, "stable": 1, "final": 2}
PROVISIONAL = ("draft", "stable")


@dataclass
class SegState:
    """Everything known about one segment id in the current session."""

    id: int
    en: str = ""
    en_final: bool = False
    vi: str = ""
    vi_status: str = ""  # "" | draft | stable | final | incomplete
    vi_revision: int = -1
    en_revision: int = -1
    final_revision: int = -1
    min_revision: int = 0  # partials below this revision belong to a cancelled run
    tier: str = ""
    filler: bool = False
    covered: int = 0
    total: int = 0
    pending_rev: tuple[int, str] | None = None  # revision that arrived before any partial (one slot, newest wins)


@dataclass(frozen=True)
class CaptionView:
    """What the caption widgets show. `pair_*` is one segment's own EN+VI; pending EN is separate."""

    pair_id: int | None
    pair_en: str
    pair_vi: str
    vi_status: str  # "" | draft | stable | final | incomplete
    tier: str
    pending_en_id: int | None
    pending_en: str


def _rev(d: dict[str, Any]) -> int | None:
    """Revision of an event, or None when missing or malformed."""
    try:
        return None if d.get("revision") is None else int(d["revision"])
    except (TypeError, ValueError):
        return None


class CaptionState:
    """Applies EN/VI events per segment; stale revisions are discarded."""

    def __init__(self) -> None:
        self.segs: dict[int, SegState] = {}

    def seg(self, seg_id: int) -> SegState:
        return self.segs.setdefault(seg_id, SegState(seg_id))

    def apply(self, kind: str, d: dict[str, Any]) -> tuple[bool, bool]:
        """Return (live_changed, accepted). `accepted` is False for discarded stale events."""
        s = self.seg(d["id"]) if "id" in d else None
        if s is None:
            return False, False
        s.filler = s.filler or bool(d.get("is_filler", False))
        before = self.view()
        ok = getattr(self, "_" + kind)(s, d)
        if len(self.segs) > 300:  # bounded: history rows are built at final time, old segs are not needed
            for old in sorted(self.segs)[:100]:
                del self.segs[old]
        return ok and self.view() != before, ok

    def _english_partial(self, s: SegState, d: dict[str, Any]) -> bool:
        rev = _rev(d)
        if s.en_final or (rev is not None and rev < s.en_revision):
            return False
        s.en_revision = max(s.en_revision, rev if rev is not None else s.en_revision)
        s.en = d["text"]
        return True

    def _english_final(self, s: SegState, d: dict[str, Any]) -> bool:
        if s.en_final:
            return False
        s.en, s.en_final = d["text"], True
        return True

    def _vietnamese_partial(self, s: SegState, d: dict[str, Any]) -> bool:
        status = d.get("status") or ("draft" if d.get("is_draft") else "stable")
        rev = _rev(d)
        rev = 0 if rev is None else rev  # shortcut: no revision is treated as revision 0, so it never beats newer data
        if s.vi_status in ("final", "incomplete") or rev < s.min_revision or rev < s.vi_revision:
            return False
        if rev == s.vi_revision and s.vi_status and RANK.get(status, 0) < RANK[s.vi_status]:
            return False  # a draft never overwrites the stable text of the same revision
        s.vi, s.vi_status, s.vi_revision = d["text"], status, rev
        s.tier = d.get("tier", s.tier)
        if s.pending_rev and s.pending_rev[0] > rev:  # the revision overtook its partial: apply it now, in order
            s.vi_revision, s.vi, s.vi_status = s.pending_rev[0], s.pending_rev[1], ("stable" if s.pending_rev[1] else "")
        s.pending_rev = None
        return bool(s.vi)

    def _translation_revision(self, s: SegState, d: dict[str, Any]) -> bool:
        rev = int(d["revision"])
        if not s.vi_status and s.vi_revision < 0 and rev >= s.min_revision:
            if s.pending_rev is None or rev > s.pending_rev[0]:
                s.pending_rev = (rev, d.get("preview", ""))  # buffered until its partial arrives
            return False
        if s.vi_status not in PROVISIONAL or rev <= s.vi_revision or rev < s.min_revision:
            return False
        s.vi_revision = rev
        preview = d.get("preview", "")
        s.vi, s.vi_status = preview, ("stable" if preview else "")  # empty preview clears the caption
        return True

    def _vietnamese_cancelled(self, s: SegState, d: dict[str, Any]) -> bool:
        """Cancel of revision R clears a provisional of revision <= R only. No R: it targets what is shown now."""
        rev = _rev(d)
        # late partials of the cancelled run stay out (no R: everything up to the stored revision)
        s.min_revision = max(s.min_revision, (s.vi_revision if rev is None else rev) + 1)
        if s.vi_status not in PROVISIONAL or (rev is not None and s.vi_revision > rev):
            return False  # a final or a newer revision stays
        s.vi, s.vi_status, s.pending_rev = "", "", None
        s.min_revision = max(s.min_revision, s.vi_revision + 1)
        return True

    def _vietnamese_final(self, s: SegState, d: dict[str, Any]) -> bool:
        if d.get("incomplete"):
            return self._translation_incomplete(s, d)
        rev = _rev(d)
        if not self._final_allowed(s, rev):
            return False
        s.vi, s.vi_status, s.tier, s.pending_rev = d["text"], "final", d.get("tier", s.tier), None
        s.vi_revision = max(s.vi_revision, rev or 0)
        s.final_revision = -1 if rev is None else rev
        return True

    def _translation_incomplete(self, s: SegState, d: dict[str, Any]) -> bool:
        rev = _rev(d)
        if not self._final_allowed(s, rev):
            return False
        s.vi, s.vi_status = d.get("text", ""), "incomplete"
        s.covered, s.total = int(d.get("covered", 0)), int(d.get("total", 0))
        s.final_revision = -1 if rev is None else rev
        return True

    def _final_allowed(self, s: SegState, rev: int | None) -> bool:
        """A stored final is replaced (an incomplete never) only by a strictly newer revision; a cancelled or older run never lands."""
        if s.pending_rev is not None and (rev is None or rev < s.pending_rev[0]):
            return False
        if s.vi_status == "incomplete":
            return False  # an incomplete result is terminal for the id
        if s.vi_status == "final":
            return rev is not None and rev > s.final_revision
        return rev is None or (rev >= s.min_revision and rev >= s.vi_revision)

    def clear_transient(self) -> None:
        """On Stop: drop provisional VI and unfinished EN; finals stay."""
        for s in self.segs.values():
            if s.vi_status in PROVISIONAL:
                s.vi, s.vi_status = "", ""
            if not s.en_final:
                s.en = ""

    def view(self) -> CaptionView:
        shown = [s for s in self.segs.values() if not s.filler]
        vi_segs = [s for s in shown if s.vi and s.vi_status]
        pair = max(vi_segs, key=lambda s: s.id, default=None)
        en_segs = [s for s in shown if s.en]
        newest = max(en_segs, key=lambda s: s.id, default=None)
        pending = newest if newest and (pair is None or newest.id > pair.id) else None
        return CaptionView(
            pair.id if pair else None, pair.en if pair else "", pair.vi if pair else "",
            pair.vi_status if pair else "", pair.tier if pair else "",
            pending.id if pending else None, pending.en if pending else "",
        )
