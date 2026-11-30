"""Memory entry, key and verification levels."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

POLICY_VERSION = 1
MODEL_GENERATED, GUARD_CHECKED, USER_VERIFIED = "model_generated", "guard_checked", "user_verified"
RANK = {MODEL_GENERATED: 1, GUARD_CHECKED: 2, USER_VERIFIED: 3}
KINDS = ("fragment", "full")


@dataclass(frozen=True)
class Key:
    """Everything that must be equal for a stored translation to be reusable."""
    src: str
    tgt: str
    text: str
    kind: str
    scope: str
    policy: int
    model: str


@dataclass
class Entry:
    """A stored translation with provenance."""
    key: Key
    vi: str
    level: str = GUARD_CHECKED
    origin: str = "llm"  # llm | import | user
    updated: float = field(default_factory=time.time)
    hits: int = 0


def replaces(new_level: str, old_level: str) -> bool:
    """Deterministic precedence: only a strictly higher level replaces; equal keeps the first write."""
    return RANK[new_level] > RANK[old_level]
