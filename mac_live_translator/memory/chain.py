"""Lookup chain after the exact tier: preloaded (curated phrases) then template (typed slots). Read-only."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from mac_live_translator.memory.entry import GUARD_CHECKED
from mac_live_translator.memory.normalize import is_reply_opener, normalize
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.memory.versioning import namespace_policy

TIERS = ("session_exact", "persistent_exact", "preloaded_exact", "template", "llm")
DOMAINS = ("daily", "interview", "workplace", "software")
_FINAL_PUNCT = (".", "?", "!")


@dataclass(frozen=True)
class ChainHit:
    vi: str
    tier: str  # preloaded_exact | template
    meta: dict = field(default_factory=dict)  # template_id / pack_domain, for events


@dataclass(frozen=True)
class Chain:
    preloaded: object | None = None  # preloaded.PreloadedSet
    template_domains: frozenset[str] | None = None  # None = templates off
    template_version: str | None = None
    matcher: Callable | None = None  # match_template, injectable for tests

    @property
    def policy(self) -> int:
        pv = getattr(self.preloaded, "version", None)
        tv = None if self.template_version is None else f"{self.template_version}:{','.join(sorted(self.template_domains or ()))}"
        return namespace_policy(tv, pv)

    def lookup(self, text: str, context: str = "") -> ChainHit | None:
        """Preloaded first, then template. None on any doubt: the caller falls back to the LLM."""
        norm = normalize(text)
        if not norm:
            return None
        if self.preloaded is not None:
            hit = self.preloaded.lookup(norm)
            if hit is not None:
                return ChainHit(hit.vi, "preloaded_exact", {"pack_domain": hit.domain})
        if self.matcher is None or self.template_domains is None or is_reply_opener(norm):
            return None  # reply openers depend on the question; short anchored full sentences are fine
        m = self.matcher(norm, context, self.template_domains)
        if m is None or check_quality(norm, m.vi) is not None:
            return None
        return ChainHit(m.vi, "template", {"template_id": m.template_id, "pack_domain": m.domain})


def looks_complete(text: str) -> bool:
    """Speculative drafts: only text that ends like a finished sentence may use the full-text tiers."""
    return normalize(text).endswith(_FINAL_PUNCT)


def combine_tiers(tiers: set[str]) -> str:
    """Tier label of stitched fragments: any LLM piece makes it llm, else the least trusted source present."""
    if "llm" in tiers or not tiers:
        return "llm"
    return next(t for t in ("template", "preloaded_exact", "persistent_exact", "session_exact") if t in tiers)


def build_chain(cfg: object, emit: Callable[[str, dict], None]) -> Chain:
    """Chain from Config. A pack or template file that fails to load disables only that tier (reported, not fatal)."""
    domains = frozenset(d for d in getattr(cfg, "memory_domains", DOMAINS) if d in DOMAINS)
    pre, tv, matcher = None, None, None
    if domains and getattr(cfg, "memory_preloaded", True):
        try:
            from mac_live_translator.preloaded import load_preloaded
            pre = load_preloaded(domains)
        except Exception as exc:  # noqa: BLE001 - any load fault means "no preloaded", never a crash
            emit("error", {"text": f"Preloaded tắt: {exc}", "fatal": False})
    if domains and getattr(cfg, "memory_templates", True):
        try:
            from mac_live_translator.templates import load_templates, match_template
            tv, matcher = load_templates()[0], match_template
        except Exception as exc:  # noqa: BLE001
            emit("error", {"text": f"Template tắt: {exc}", "fatal": False})
    return Chain(pre, domains if tv is not None else None, tv, matcher)
