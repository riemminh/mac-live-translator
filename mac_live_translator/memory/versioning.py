"""Cache namespace: the policy number in every Key. A new namespace makes older entries unreachable, not deleted."""

from __future__ import annotations

import hashlib

from mac_live_translator.config import ENGINE_ID, ENVIT5_REVISION

from mac_live_translator.memory.entry import POLICY_VERSION


ENGINE_NAMESPACE = f"{ENGINE_ID}@{ENVIT5_REVISION}"  # translation engine behind model_generated/guard_checked entries


def namespace_policy(template_version: str | None, preloaded_version: str | None) -> int:
    """Integer policy for Key/SQLite.

    Deterministic across runs. Any change in POLICY_VERSION, ENGINE_NAMESPACE, the template set (version + enabled
    domains) or the preloaded set (version string already lists enabled domains and pack versions) gives a new number.
    Rows made under an older namespace (including TranslateGemma rows, policy 1) stay on disk but are never loaded
    or served; only user_verified rows are carried over (see Store.load).
    """
    raw = f"{POLICY_VERSION}|e={ENGINE_NAMESPACE}|t={template_version}|p={preloaded_version}"
    return int.from_bytes(hashlib.sha256(raw.encode("utf-8")).digest()[:6], "big") + 1_000  # 48 bits, never 1
