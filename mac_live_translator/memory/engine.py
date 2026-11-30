"""Exact translation memory facade: normalization, scoping, precedence, quality gate, generation fence."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import Callable

from mac_live_translator.memory.chain import Chain, build_chain
from mac_live_translator.memory.entry import (
    GUARD_CHECKED, MODEL_GENERATED, RANK, USER_VERIFIED, Entry, Key,
)
from mac_live_translator.memory.normalize import CURATED_SCOPE, normalize, scope_for
from mac_live_translator.memory.persistent import PersistentMemory
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.memory.session import LruMemory
from mac_live_translator.memory.versioning import namespace_policy

DB_ENV = "MAC_LIVE_TRANSLATOR_MEMORY_DB"

@dataclass(frozen=True)
class Hit:
    vi: str
    tier: str  # session_exact | persistent_exact | preloaded_exact | template
    level: str
    meta: dict = field(default_factory=dict)  # template_id / pack_domain


class TranslationMemory:
    def __init__(self, model: str, session_cap: int = 2000, persistent: PersistentMemory | None = None,
                 src: str = "en", tgt: str = "vi", chain: Chain | None = None) -> None:
        self.model, self.src, self.tgt = model, src, tgt
        self.chain = chain
        self.policy = chain.policy if chain else namespace_policy(None, None)  # cache namespace (see versioning.py)
        self.session = LruMemory(session_cap)
        self.persistent = persistent
        self.generation = 0
        self._lock = threading.RLock()  # one lock for generation bumps and check-then-put
        self.closed = self.editing = False
        self.emit: Callable[[str, dict], None] = lambda kind, data: None

    def _key(self, text: str, kind: str, scope: str) -> Key:
        return Key(self.src, self.tgt, normalize(text), kind, scope, self.policy, self.model)
    def _scopes(self, text: str, context: str) -> list[str]:
        scope = scope_for(normalize(text), context)
        return [CURATED_SCOPE] if scope is None else [scope, CURATED_SCOPE]

    def lookup(self, text: str, context: str = "", kinds: tuple[str, ...] = ("fragment", "full"),
               chain: bool | None = None) -> Hit | None:
        """Chain: exact (verified/curated) > preloaded > template > weaker exact. None = ask the LLM.

        chain=None enables preloaded/template only for full-text lookups (kinds == ("full",)). Read-only: no LLM,
        no disk I/O, nothing is written to any store.
        """
        if self.closed or not normalize(text):
            return None
        hit = self._lookup(text, context, kinds, chain)
        self.emit("memory_lookup", {"tier": hit.tier if hit else None, "hit": hit is not None})
        return hit
    def _lookup(self, text: str, context: str, kinds: tuple[str, ...], chain: bool | None) -> Hit | None:
        with self._lock:
            exact = self._exact(text, context, kinds)
        if exact is not None and RANK[exact.level] >= RANK[GUARD_CHECKED]:
            return exact
        if self.chain is not None and (kinds == ("full",) if chain is None else chain):
            hit = self.chain.lookup(text, context)
            if hit is not None:
                return Hit(hit.vi, hit.tier, GUARD_CHECKED, hit.meta)
        return exact

    def _exact(self, text: str, context: str, kinds: tuple[str, ...]) -> Hit | None:
        best: Hit | None = None
        for scope in self._scopes(text, context):
            for kind in kinds:
                key = self._key(text, kind, scope)
                for tier, store in (("session_exact", self.session), ("persistent_exact", self.persistent)):
                    entry = store.get(key) if store is not None else None
                    if entry and (best is None or RANK[entry.level] > RANK[best.level]):
                        best = Hit(entry.vi, tier, entry.level)
        return best

    def commit(self, text: str, vi: str, context: str, kind: str, gen: int) -> str:
        result = self._commit(text, vi, context, kind, gen)
        self.emit("memory_commit", {"stored": result == "stored", "reason": None if result == "stored" else result})
        return result

    def _commit(self, text: str, vi: str, context: str, kind: str, gen: int) -> str:
        """Store a finished model translation. Returns "stored" or the reason it was refused."""
        if self.closed or self.editing or gen != self.generation:
            return "stale generation"
        reason = check_quality(text, vi)
        if reason:
            return reason
        scope = scope_for(normalize(text), context)
        if scope is None:
            return "ambiguous without context"
        entry = Entry(self._key(text, kind, scope), normalize(vi), MODEL_GENERATED, self.model)
        with self._lock:
            if self.closed or self.editing or gen != self.generation:
                return "stale generation"
            self.session.put(entry)
            if kind == "full" and self.persistent is not None:  # refused unless allow_unverified (see persistent)
                self.persistent.put(entry, self.persistent.generation)
        return "stored"

    def approve(self, text: str, context: str = "", kind: str = "full") -> bool:
        """Explicit user approval of a cached pair: raises it to user_verified (persisted when kind is full).

        Never automatic. Returns False when there is nothing cached for this text and context. An existing
        user_verified entry is left untouched.
        """
        scope = scope_for(normalize(text), context)
        if self.closed or scope is None:
            return False
        key = self._key(text, kind, scope)
        with self._lock:
            if self.closed or self.editing:
                return False
            old = self.session.get(key) or (self.persistent.get(key) if self.persistent is not None else None)
            if old is None:
                return False
            entry = Entry(key, old.vi, USER_VERIFIED, "user")
            self.session.put(entry)
            if kind == "full" and self.persistent is not None:
                self.persistent.put(entry, self.persistent.generation)
        return True

    def store_imported(self, entries: list[Entry], gen: int, persistent_gen: int, *, persist: bool = True) -> int:
        """Store validated import entries if no reset/clear/disable happened since gen. Returns stored count."""
        checked = [entry for entry in entries if not check_quality(entry.key.text, entry.vi)]
        count = 0
        for entry in checked:
            with self._lock:
                if self.closed or self.editing or gen != self.generation:
                    break
                count += int(self.session.put(entry))
                if persist and self.persistent is not None and entry.key.kind == "full":
                    self.persistent.put(entry, persistent_gen)
        return count

    def verify(self, text: str, vi: str, context: str = "", curated: bool = False) -> bool:
        """Explicit user action: store a user_verified full pair (never done automatically)."""
        scope = CURATED_SCOPE if curated else scope_for(normalize(text), context)
        if scope is None or not normalize(text) or not normalize(vi):
            return False
        entry = Entry(self._key(text, "full", scope), normalize(vi), USER_VERIFIED, "user")
        with self._lock:
            if self.closed or self.editing:
                return False
            self.session.put(entry)
            if self.persistent is not None:
                self.persistent.put(entry, self.persistent.generation)
        return True

    def reset_session(self) -> None:
        """New session: forget session entries and invalidate in-flight commits."""
        with self._lock:
            self.generation += 1
            self.session.clear()

    def clear_persistent(self) -> None:
        with self._lock:
            self.generation += 1
            if self.persistent is not None:
                self.persistent.clear()

    def disable_persistent(self) -> None:
        """Opt out: stop reads/writes, purge the RAM index. Rows already on disk remain until clear."""
        with self._lock:
            self.generation += 1
            if self.persistent is not None:
                self.persistent.disable()

    def close(self, timeout: float | None = 3.0) -> None:
        with self._lock:
            self.closed = True
            self.generation += 1
        if self.persistent is not None:
            self.persistent.stop(timeout)


def build_memory(cfg: object, emit: Callable[[str, dict], None]) -> TranslationMemory | None:
    if not getattr(cfg, "memory_enabled", False):
        return None
    # Opt-in rule: Config must say memory_persistent=True. The env var can only supply a PATH then.
    opted_in = getattr(cfg, "memory_persistent", False) is True
    path = (getattr(cfg, "memory_db_path", "") or os.environ.get(DB_ENV, "")) if opted_in else ""
    model = cfg.translation_model
    chain = build_chain(cfg, emit)
    persistent = None
    if path:
        persistent = PersistentMemory(
            path, model, lambda msg: emit("error", {"text": msg, "fatal": False}),
            getattr(cfg, "memory_index_cap", 10_000),
            allow_unverified=bool(getattr(cfg, "memory_persist_unverified", False)), policy=chain.policy,
        )
    memory = TranslationMemory(model, getattr(cfg, "memory_session_cap", 2000), persistent, chain=chain)
    memory.emit = emit
    return memory
