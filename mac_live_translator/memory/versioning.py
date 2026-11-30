"""Cache namespace: the policy number in every Key. A new namespace makes older entries unreachable, not deleted."""

from __future__ import annotations

import hashlib

from mac_live_translator.memory.entry import POLICY_VERSION


def namespace_policy(template_version: str | None, preloaded_version: str | None) -> int:
    """Integer policy for Key/SQLite. Both tiers off = the plain POLICY_VERSION (legacy namespace).

    Deterministic across runs. Any change in POLICY_VERSION, the template set (version + enabled domains)
    or the preloaded set (version string already lists enabled domains and pack versions) gives a new number.
    """
    if template_version is None and preloaded_version is None:
        return POLICY_VERSION
    raw = f"{POLICY_VERSION}|t={template_version}|p={preloaded_version}"
    return int.from_bytes(hashlib.sha256(raw.encode("utf-8")).digest()[:6], "big") + 1_000  # 48 bits, never 1
