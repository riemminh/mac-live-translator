"""Phase 04 workload and phases. Uses the production memory chain (Config defaults) and request() from memory_core.

Groups: inpack (sampled FROM the preloaded packs, hit latency only, NOT held-out), template, heldout, adversarial.
Hits are read-only chain lookups; misses call the LLM through the same path the worker uses (lookup, translate, commit).
"""

from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Callable

from benchmarks.memory_core import ctx_of, request
from mac_live_translator.config import Config
from mac_live_translator.memory.chain import build_chain
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.preloaded import load_preloaded

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "phase04_en.json"
CTX = {"context": "What did you say?"}  # only used for ambiguous short texts (production scope rule)
INPACK_N = 30


def load_fixture(path: Path = FIXTURE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def inpack_sample(n: int = INPACK_N, seed: int = 0) -> list[str]:
    """Deterministic sample from the preloaded packs themselves (in-pack, so not a held-out measure)."""
    ens = sorted(e.en for e in load_preloaded().entries)
    return random.Random(seed).sample(ens, min(n, len(ens)))


def workload(fx: dict) -> list[dict]:
    """Every probe once: {group, text, must, forbid, kind}."""
    items = [{"group": "inpack", "text": t} for t in inpack_sample()]
    items += [{"group": "template", "text": t["en"], "must": t["must"], "forbid": t["forbid"]} for t in fx["template"]]
    items += [{"group": "heldout", "text": t} for t in fx["heldout"]]
    items += [{"group": f"adv_{a['near']}", "text": a["en"], "kind": a["kind"]} for a in fx["adversarial"]]
    return items


def production_memory(model: str, chain: bool = True) -> TranslationMemory:
    """Same memory the app builds: Config defaults (all domains, templates + preloaded on). chain=False = Phase 02 exact-only."""
    if not chain:
        return TranslationMemory(model)
    return TranslationMemory(model, chain=build_chain(Config(0, "", 0, ""), lambda *_: None))


def ctx_for(text: str) -> str:
    return ctx_of(text, CTX)


def lookup_row(mem: TranslationMemory, item: dict, system: str, run: int) -> dict:
    """Lookup only (no inference). A miss is a request that would go to the LLM."""
    t0 = time.perf_counter()
    hit = mem.lookup(item["text"], ctx_for(item["text"]), ("full",))
    ms = (time.perf_counter() - t0) * 1000
    row = {"type": "lookup", "system": system, "run": run, **item, "lookup_ms": ms, "hit": hit is not None,
           "tier": hit.tier if hit else "llm"}
    if hit:
        row["vi"] = hit.vi
        row["template_id"] = hit.meta.get("template_id")
    return row


def lookup_pass(model: str, items: list[dict], runs: int) -> list[dict]:
    """Chain vs exact-only lookups on the same items (real, no LLM). Exact-only = Phase 02 behaviour."""
    rows: list[dict] = []
    for run in range(runs):
        for system, chain in (("chain", True), ("exact_only", False)):
            mem = production_memory(model, chain)
            rows += [lookup_row(mem, it, system, run) for it in items]
    return rows


def request_pass(model: str, items: list[dict], translate: Callable, system: str, run: int) -> list[dict]:
    """system 'baseline' = memory off; 'hybrid' = production chain. One inference at a time."""
    mem = production_memory(model) if system == "hybrid" else None
    rows = []
    for i, it in enumerate(items):
        r = request(mem, translate, model, it["text"], ctx_for(it["text"]), f"{system}_{it['group']}", run, i)
        r.update({k: v for k, v in it.items() if k != "text"})
        r["system"] = system
        rows.append(r)
    return rows


def run_all(model: str, fx: dict, translate: Callable, warm_runs: int) -> list[dict]:
    items = workload(fx)
    rows = lookup_pass(model, items, warm_runs)
    warm = request_pass(model, items[:1], translate, "baseline", -1)  # untimed model warm-up, labelled
    rows += [{**r, "type": "warmup"} for r in warm]
    for run in range(warm_runs):
        for system in ("baseline", "hybrid"):
            rows += request_pass(model, items, translate, system, run)
    return rows
