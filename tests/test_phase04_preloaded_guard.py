"""Preloaded safety: held-out separation, quality gate, rank rule, read-only."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from mac_live_translator.memory.entry import GUARD_CHECKED, RANK, USER_VERIFIED, replaces
from mac_live_translator.memory.normalize import CURATED_SCOPE, normalize
from mac_live_translator.memory.quality import check_quality
from mac_live_translator.preloaded import PreloadedSet, load_preloaded

ROOT = Path(__file__).resolve().parent.parent
THIS = Path(__file__).parent
_WORDS = re.compile(r"[\w']+")


def fold(text: str) -> str:
    return " ".join(_WORDS.findall(normalize(text).casefold()))


def _strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [s for n in node for s in _strings(n)]
    if isinstance(node, dict):
        return [s for n in node.values() for s in _strings(n)]
    return []


def held_out() -> set[str]:
    found: list[str] = []
    for p in (ROOT / "benchmarks" / "fixtures").rglob("*"):
        if p.suffix == ".json":
            found += _strings(json.loads(p.read_text(encoding="utf-8")))
        elif p.suffix == ".txt":
            found += p.read_text(encoding="utf-8").splitlines()
    for p in THIS.glob("test_*.py"):
        if not p.name.startswith("test_phase04_preloaded_"):
            found += [n.value for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return {fold(s) for s in found if s.strip()}


def test_heldout_set_is_found() -> None:
    assert len(held_out()) > 40
    assert fold("The server restarted twice last night.") in held_out()


def test_no_preloaded_sentence_is_a_fixture_or_test_sentence() -> None:
    clash = sorted(e.en for e in load_preloaded().entries if fold(e.en) in held_out())
    assert clash == [], f"preloaded EN equals a held-out/fixture sentence: {clash}"


def test_every_pair_passes_quality_gate_and_is_curated_scope() -> None:
    for e in load_preloaded().entries:
        assert check_quality(e.en, e.vi) is None, e.en
        ent = PreloadedSet.to_entry(e, "m")
        assert ent.key.scope == CURATED_SCOPE and ent.level == GUARD_CHECKED and ent.origin == "preloaded"


def test_no_numbers_or_bare_replies_in_data() -> None:
    for e in load_preloaded().entries:
        assert not re.search(r"\d", e.en + e.vi), e.en
        assert _WORDS.findall(e.en.casefold())[0] not in {"yes", "no", "okay", "ok", "yeah", "right", "sure", "so"}, e.en


def test_preloaded_never_replaces_user_verified() -> None:
    assert RANK[GUARD_CHECKED] < RANK[USER_VERIFIED]
    assert not replaces(GUARD_CHECKED, USER_VERIFIED)  # preloaded cannot overwrite a user correction
    assert replaces(USER_VERIFIED, GUARD_CHECKED)  # a user correction overrides preloaded
    assert not replaces(GUARD_CHECKED, GUARD_CHECKED)  # equal level keeps the first write


def test_package_has_no_write_or_network_path() -> None:
    src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "mac_live_translator" / "preloaded").glob("*.py"))
    for banned in ("write_text", "open(", "socket", "urllib", "requests", "httpx", "sqlite3", "subprocess"):
        assert banned not in src, banned
