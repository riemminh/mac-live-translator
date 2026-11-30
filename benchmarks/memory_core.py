"""Phases of the exact-memory benchmark. Uses the production TranslationMemory unchanged.

A request does what the worker does for a full sentence: lookup, on miss call the
LLM, then commit. Failures are recorded as rows, never dropped or zeroed.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from benchmarks.ollama_ctl import unload_and_verify
from benchmarks.run_text import one_request
from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.normalize import is_ambiguous, normalize
from mac_live_translator.memory.persistent import PersistentMemory

def ctx_of(text: str, fx: dict) -> str:
    """Context question for ambiguous short replies (production rule); others need none."""
    return fx["context"] if is_ambiguous(normalize(text)) else ""


def request(memory: TranslationMemory | None, translate: Callable, model: str, text: str,
            ctx: str, phase: str, run: int, idx: int) -> dict:
    """One timed request through memory (or straight to the LLM when memory is None)."""
    info: dict = {}

    def via_memory(t, m, on_token, stop, on_request_start=None, on_stats=None):
        info.clear()
        if memory is not None:
            t0 = time.perf_counter()
            hit = memory.lookup(t, ctx, ("full",))
            info["lookup_ms"] = (time.perf_counter() - t0) * 1000
            if hit:
                info.update(tier=hit.tier, llm_call=False)
                on_token(hit.vi)
                return hit.vi
        gen = memory.generation if memory else 0
        info.update(tier="llm", llm_call=True)
        vi = translate(t, m, on_token, stop, on_request_start=on_request_start, on_stats=on_stats)
        if memory is not None:
            info["commit"] = memory.commit(t, vi, ctx, "full", gen)
        return vi

    row = one_request(via_memory, text, model, phase, run, idx)
    row.update(info)
    row["type"] = "req"
    row["text"] = text
    return row


def sweep(memory, translate, model, texts, fx, phase, run) -> list[dict]:
    return [request(memory, translate, model, t, ctx_of(t, fx), phase, run, i) for i, t in enumerate(texts)]


def cold(translate, model, text, fx, run, unload: Callable = unload_and_verify) -> list[dict]:
    """Verified-cold first request: baseline, then hybrid with empty memory."""
    rows: list[dict] = []
    for phase, mem in (("baseline_cold", None), ("hybrid_cold", TranslationMemory(model))):
        ok, reason = unload(model)
        if not ok:  # do not report a possibly-warm model as cold
            rows.append({"type": "cold_invalid", "phase": phase, "run": run, "reason": reason})
            continue
        rows.append(request(mem, translate, model, text, ctx_of(text, fx), phase, run, 0))
    return rows


def warm_run(translate, model, sentences, heldout, fx, run) -> list[dict]:
    """Baseline vs hybrid on the same workload: pass 1, pass 2 (repeat), held-out (unseen)."""
    rows: list[dict] = []
    for name, mem in (("baseline", None), ("hybrid", TranslationMemory(model))):
        for phase, texts in (("p1", sentences), ("p2", sentences), ("heldout", heldout)):
            rows += sweep(mem, translate, model, texts, fx, f"{name}_{phase}", run)
    return rows


def adversarial(translate, model, fx) -> tuple[list[dict], dict[str, str]]:
    """Store one side, look up the other: any hit is a false accept. Returns rows and stored A-side vi."""
    rows: list[dict] = []
    stored_a: dict[str, str] = {}
    for i, (a, b) in enumerate(fx["pairs"]):
        for direction, (src, other) in (("a_to_b", (a, b)), ("b_to_a", (b, a))):
            mem = TranslationMemory(model)
            r = request(mem, translate, model, src, ctx_of(src, fx), "adv_store", 0, i)
            stored = r.get("ok") and r.get("commit") == "stored"
            hit = mem.lookup(other, ctx_of(other, fx), ("full",)) if stored else None
            rows.append({"type": "adv", "kind": "pair", "pair": i, "dir": direction, "stored_text": src,
                         "probe_text": other, "stored": bool(stored), "commit": r.get("commit"),
                         "request_ok": r.get("ok", False), "false_hit": hit is not None})
            if stored and direction == "a_to_b":
                stored_a[src] = r["vi"]
    for i, text in enumerate(fx["same_text_other_context"]):
        mem = TranslationMemory(model)
        r = request(mem, translate, model, text, fx["context"], "adv_store", 0, i)
        stored = r.get("ok") and r.get("commit") == "stored"
        same = mem.lookup(text, fx["context"], ("full",)) if stored else None
        other = mem.lookup(text, fx["other_context"], ("full",)) if stored else None
        rows.append({"type": "adv", "kind": "context", "text": text, "stored": bool(stored),
                     "commit": r.get("commit"), "request_ok": r.get("ok", False),
                     "same_context_hit": same is not None, "false_hit": other is not None})
    return rows, stored_a


def _lookup_ms(mem: TranslationMemory, text: str, ctx: str) -> tuple[float, bool]:
    t0 = time.perf_counter()
    hit = mem.lookup(text, ctx, ("full",))
    return (time.perf_counter() - t0) * 1000, hit is not None


def persistent(model: str, stored_a: dict[str, str], pairs: list, heldout: list[str], fx: dict,
               tmpdir: Path, repeats: int = 5, wait_s: float = 5.0) -> list[dict]:
    """Store A sides (approved by the user: only verified entries persist), close, reopen the file, look up A (hit), B and held-out (miss)."""
    path = str(tmpdir / "memory.sqlite")
    errors: list[str] = []
    mem = TranslationMemory(model, persistent=PersistentMemory(path, model, errors.append))
    for text, vi in stored_a.items():
        ctx = ctx_of(text, fx)
        mem.commit(text, vi, ctx, "full", mem.generation)
        mem.approve(text, ctx, "full")  # Phase 02.1: unverified entries stay session-only; persist only user-approved
    mem.close()
    mem2 = TranslationMemory(model, persistent=PersistentMemory(path, model, errors.append))
    a_texts = list(stored_a)
    rows: list[dict] = [{"type": "persist", "kind": "setup", "stored_a": len(a_texts), "errors": errors}]
    if not a_texts:
        return rows + [{"type": "persist", "kind": "blocked", "reason": "no A-side entry was stored"}]
    t0, deadline = time.monotonic(), time.monotonic() + wait_s
    while time.monotonic() < deadline and not mem2.lookup(a_texts[0], ctx_of(a_texts[0], fx), ("full",)):
        time.sleep(0.01)
    rows.append({"type": "persist", "kind": "reload_wait_ms", "ms": (time.monotonic() - t0) * 1000})
    b_texts = [b for a, b in pairs if a in stored_a and b not in stored_a]
    for kind, texts in (("a_hit", a_texts), ("b_probe", b_texts), ("heldout_probe", heldout)):
        for _ in range(repeats):
            for text in texts:
                ms, hit = _lookup_ms(mem2, text, ctx_of(text, fx))
                rows.append({"type": "persist", "kind": kind, "text": text, "lookup_ms": ms, "hit": hit})
    mem2.close()
    return rows
