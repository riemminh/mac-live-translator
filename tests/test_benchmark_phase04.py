"""Phase 04 benchmark runner: fixture hygiene, lookup pass, summary rules. Inference is stubbed."""

import json
import re

from benchmarks.common import ROOT
from benchmarks.phase04_core import FIXTURE, inpack_sample, load_fixture, lookup_pass, run_all, workload
from benchmarks.phase04_summary import exit_status, lookup_summary, review_list, summarize, violates
from mac_live_translator.memory.normalize import normalize
from mac_live_translator.preloaded import load_preloaded

_W = re.compile(r"[\w']+")


def fold(t: str) -> str:
    return " ".join(_W.findall(normalize(t).casefold()))


def fixture_texts(fx: dict) -> list[str]:
    return [t["en"] for t in fx["template"]] + list(fx["heldout"]) + [a["en"] for a in fx["adversarial"]]


def other_fixture_strings() -> set[str]:
    found: list[str] = []

    def walk(n: object) -> None:
        if isinstance(n, str):
            found.append(n)
        elif isinstance(n, list):
            [walk(x) for x in n]
        elif isinstance(n, dict):
            [walk(x) for x in n.values()]

    for p in (ROOT / "benchmarks" / "fixtures").glob("*.json"):
        # fastmodel_* (Phase 05) are copied from this fixture on purpose: derived eval set, not a leak.
        if p != FIXTURE and not p.name.startswith("fastmodel_"):
            walk(json.loads(p.read_text(encoding="utf-8")))
    return {fold(s) for s in found}


def test_fixture_is_disjoint_from_packs_templates_and_other_fixtures():
    texts = [fold(t) for t in fixture_texts(load_fixture())]
    assert len(texts) == len(set(texts))  # no duplicates inside the fixture
    packs = {fold(e.en) for e in load_preloaded().entries}
    ex = json.loads((ROOT / "mac_live_translator/templates/data/examples_v1.json").read_text(encoding="utf-8"))
    examples = {fold(e["en"]) for v in ex["templates"].values() for e in v["examples"]}
    assert not set(texts) & packs
    assert not set(texts) & examples
    assert not set(texts) & other_fixture_strings()


def test_workload_groups_and_inpack_really_in_pack():
    items = workload(load_fixture())
    groups = {g: [i for i in items if i["group"] == g] for g in ("inpack", "template", "heldout", "adv_preloaded", "adv_template")}
    assert len(groups["inpack"]) == 30 and len(groups["template"]) >= 30 and len(groups["heldout"]) >= 30
    packs = {e.en for e in load_preloaded().entries}
    assert set(inpack_sample()) <= packs and inpack_sample() == inpack_sample()  # deterministic


def test_lookup_pass_no_false_hits_and_exit_zero():
    rows = lookup_pass("m", workload(load_fixture()), 3)
    s = lookup_summary(rows)
    assert s["false_hits_heldout"] == 0 and s["false_hits_adversarial"] == 0 and s["template_must_forbid_violations"] == 0
    assert s["inpack"]["hit_rate"] == 1.0 and s["template"]["hits"] > 0
    assert exit_status(rows) == 0
    assert all(r["tier"] == "llm" for r in rows if r.get("system") == "exact_only")  # Phase 02 behaviour: empty memory misses


def test_violation_and_false_hit_flip_exit_status():
    assert violates({"tier": "template", "vi": "x 3 PM", "must": ["3 AM"]})
    assert violates({"tier": "template", "vi": "x 3 PM", "must": [], "forbid": ["PM"]})
    assert not violates({"tier": "template", "vi": "x 3 AM", "must": ["3 AM"], "forbid": ["PM"]})
    bad = [{"type": "lookup", "system": "chain", "run": 0, "group": "heldout", "hit": True, "tier": "template",
            "lookup_ms": 0.1, "text": "t", "vi": "v"}]
    assert exit_status(bad) == 1


def stub(text, model, on_token, stop, on_request_start=None, on_stats=None):
    on_request_start and on_request_start()
    on_token("vi " + text)
    return "Bản dịch giả lập cho câu dài đủ chữ. " + str(len(text))


def test_run_all_with_stub_counts_llm_calls_and_failures():
    fx = load_fixture()
    rows = run_all("m", fx, stub, 1)
    s = summarize(rows)
    n = len(workload(fx))
    base = sum(v["baseline_llm_calls"] for v in s["llm"].values())
    hyb = sum(v["hybrid_llm_calls"] for v in s["llm"].values())
    assert base == n and hyb < base and s["failed_requests"] == 0
    assert s["hybrid_requests_served_without_llm"] == base - hyb
    assert any(r["type"] == "warmup" for r in rows)
    assert all(r["tier"] != "llm" for r in review_list(rows))


def test_failed_request_is_recorded_and_fails_exit():
    def boom(*a, **k):
        raise RuntimeError("down")
    rows = run_all("m", load_fixture(), boom, 1)
    assert summarize(rows)["failed_requests"] > 0 and exit_status(rows) == 1
