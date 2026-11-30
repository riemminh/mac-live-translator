"""Modality and tense markers. Heuristic filter, NOT a proof of correct translation.

Forward checks (English marker needs a Vietnamese counterpart) use strict English cues.
Reverse checks (Vietnamese marker needs an English cause) use permissive cues, so they reject only clear additions.
A false reject only costs a cache miss, so every rule errs towards rejecting.
"""

from __future__ import annotations

import re

_I = re.I
_OBLIGE = re.compile(r"\b(must|mustn't|have to|has to|had to|need to|needs to|required|mandatory)\b", _I)
_ADVISE = re.compile(r"\b(should|shouldn't|ought to|had better|recommend\w*|suggest\w*)\b", _I)
_ABLE = re.compile(r"\b(can|can't|cannot|could|couldn't|able to|unable|might|maybe|perhaps|possibly|probably)\b|\bmay\b", _I)
_FUTURE = re.compile(r"\b(will|won't|shall|going to|gonna)\b|'ll\b", _I)
_PAST = re.compile(r"\b(was|were|wasn't|weren't|had|hadn't|did|didn't|yesterday|ago|already|last (?:week|month|year|night|quarter|time))\b", _I)
_NEED_VI = {
    "oblige": ("phải", "cần", "bắt buộc", "buộc", "yêu cầu", "nhất định", "cấm", "không được", "đừng", "đòi hỏi"),
    "advise": ("nên", "cần", "khuyến nghị", "đề xuất", "đề nghị", "tốt hơn", "tốt nhất", "hãy", "gợi ý", "sẽ", "chắc", "đáng", "lẽ"),
    "able": ("có thể", "được", "biết", "thể", "khả năng", "có lẽ", "cho phép", "nổi", "chắc", "biết đâu", "đủ", "kịp", "hoặc"),
    "future": ("sẽ", "sắp", "định", "tới", "mai", "sau", "lát", "chút nữa", "ngay", "để", "sớm", "chuẩn bị"),
    "past": ("đã", "vừa", "rồi", "hôm qua", "trước", "qua", "từng", "mới", "xong", "ngoái"),
}
# Vietnamese words that look modal but are not ("bên phải" = right side, "phải không" = tag question).
_NOT_MODAL_VI = re.compile(r"bên phải|phải không|không phải|phải chăng|phải trả|phía bên phải")
_CAUSE_EN = {
    "phải": re.compile(r"\b(must|have to|has to|had to|need\w*|require\w*|mandatory|necessary|shall|supposed|oblig\w*|ensure|make sure|important|forced|got to|better|should)\b", _I),
    "nên": re.compile(r"\b(should|ought|better|recommend\w*|suggest\w*|so|therefore|thus|hence|because|since|why|advis\w*|prefer\w*|best|please|let's)\b", _I),
    "có thể": re.compile(r"\b(can|could|may|might|able|possib\w*|maybe|perhaps|probably|allow\w*|permit\w*|enable\w*|let|if|would|capable|option\w*|available|likely|feasible|potential\w*|whether)\b", _I),
    "sẽ": re.compile(r"\b(will|won't|shall|going|gonna|would|tomorrow|next|soon|later|tonight|upcoming|plan\w*|expect\w*|about to|intend\w*|if|when|let's|then|schedul\w*|until|after|before|once)\b|'ll\b|'d\b", _I),
    "đã": re.compile(r"\b(was|were|had|did|have|has|just|recent\w*|since|yet|already|ever|never|ago|yesterday|last|finish\w*|done|ready|complet\w*|\w{3,}ed|went|came|sent|made|said|got|took|gave|saw|found|told|knew|thought|left|ran|wrote|began|bought|built|held|kept|met|paid|heard|lost|won|became|spoke|read)\b|'ve\b", _I),
}
_TAG = re.compile(r"(?<!\w)(phải|nên|có thể|sẽ|đã)(?!\w)")


def _has(words: tuple[str, ...], low: str) -> bool:
    return any(re.search(rf"(?<!\w){w}(?!\w)", low) for w in words)


def check_modal(en: str, vi: str) -> str | None:
    low = vi.casefold()
    plain = _NOT_MODAL_VI.sub(" ", low)
    if re.search(r"\b(mustn't|must not)\b", en, _I) and "không phải" in low and not _has(("không được", "cấm", "đừng"), low):
        return "modality changed"
    for name, rx in (("oblige", _OBLIGE), ("advise", _ADVISE), ("able", _ABLE)):
        if rx.search(en) and not _has(_NEED_VI[name], plain):
            return "modality lost"
    if re.search(r"\b(don't|do not|doesn't|does not|needn't|need not) (have|need) to\b", en, _I) \
            and _has(("cấm", "không được", "đừng"), low) and not _has(("không cần", "không phải", "khỏi"), low):
        return "modality changed"
    # Tense: Vietnamese has no tense, so a missing marker is never an error. Only a clear contradiction fails.
    for marker in dict.fromkeys(_TAG.findall(plain)):
        if marker in ("sẽ", "đã"):
            if _contradicts(marker, en):
                return "tense added"
        elif not _CAUSE_EN[marker].search(en):
            return "modality added"
    if (_PAST_ADVERB.search(en) or _FUTURE_ADVERB.search(en)) and not _has(_NEED_VI["past"] + _NEED_VI["future"], low):
        return "tense lost"  # an explicit time word ("yesterday", "tomorrow") vanished with no time word in Vietnamese
    return None


_PAST_ADVERB = re.compile(r"\b(yesterday|ago|last (?:week|month|year|night|quarter))\b", _I)
_FUTURE_ADVERB = re.compile(r"\b(tomorrow|next (?:week|month|year|quarter)|tonight)\b", _I)


def _contradicts(marker: str, en: str) -> bool:
    """"sẽ" against a past-only source, or "đã" against a future-only source. Anything mixed or neutral passes."""
    past = bool(_PAST.search(en) or _PAST_ADVERB.search(en))
    future = bool(_FUTURE.search(en) or _FUTURE_ADVERB.search(en) or re.search(r"\b(would|soon|later)\b", en, _I))
    return (marker == "sẽ" and past and not future) or (marker == "đã" and future and not past)
