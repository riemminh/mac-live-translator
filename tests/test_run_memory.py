import json

import pytest

from benchmarks import memory_core, memory_summary, run_memory
from mac_live_translator.memory.engine import TranslationMemory

FX = json.loads(run_memory.MEM_FIXTURE.read_text(encoding="utf-8"))
SENTENCES = json.loads(run_memory.TEXT_FIXTURE.read_text(encoding="utf-8"))["sentences"]


@pytest.fixture(autouse=True)
def no_ollama(monkeypatch):
    monkeypatch.setattr("benchmarks.run_text.loaded_model_mem_mb", lambda: {"loaded_model_mem_mb": 0.0})


class Stub:
    """Stand-in for translate_stream. Output passes the memory quality gate."""

    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def __call__(self, text, model, on_token, stop, on_request_start=None, on_stats=None):
        self.calls += 1
        if self.fail:
            raise RuntimeError("down")
        on_request_start and on_request_start()
        vi = "Bản dịch: " + text
        on_token(vi)
        return vi


def ok_unload(model):
    return True, "ok"


def bad_unload(model):
    return False, "still loaded"


def go(stub, cold_runs=1, warm_runs=2, unload=ok_unload):
    return run_memory.run_all(SENTENCES, FX, "m", cold_runs, warm_runs, stub, unload)


def test_repeat_hits_and_calls_avoided():
    rows = go(Stub())
    s = memory_summary.summarize(rows)
    # The stub is not real Vietnamese, so the stricter Phase 02.1 quality gate refuses entries whose
    # modality/negation/tense it cannot see in the output. Those repeat as LLM calls (never cached).
    refused = sum(1 for r in rows if r.get("phase") == "hybrid_p1" and r.get("commit") not in (None, "stored"))
    assert s["hybrid_p2"]["hits"] > 0 and s["hybrid_p2"]["llm_calls"] == refused
    assert s["baseline_p2"]["llm_calls"] == len(SENTENCES) * 2
    assert s["repeat_hit_rate"] == pytest.approx(s["hybrid_p2"]["hits"] / s["hybrid_p2"]["n"], abs=1e-3)
    assert 0 < s["llm_calls_avoided"] < 1
    assert s["hit_latency"]["n"] == s["hybrid_p2"]["hits"]


def test_no_false_hits_and_exit_zero():
    rows = go(Stub())
    s = memory_summary.summarize(rows)
    assert s["false_hits_unseen"] == 0 and s["false_hits_empty_memory"] == 0
    assert s["adversarial"]["false_accepted"] == 0 and s["adversarial"]["stored"] > 0
    assert s["persistent"]["a_hits"] == s["persistent"]["a_lookups"] > 0
    assert s["persistent"]["false_hits_b"] == 0 and s["persistent"]["false_hits_heldout"] == 0
    assert memory_summary.exit_status(rows) == 0


def test_false_hit_is_counted_and_fails():
    rows = go(Stub())
    next(r for r in rows if r.get("type") == "adv" and r["stored"]).update(false_hit=True)
    assert memory_summary.summarize(rows)["adversarial"]["false_accepted"] == 1
    assert memory_summary.exit_status(rows) == 1


def test_failed_requests_counted_not_zeroed():
    rows = go(Stub(fail=True))
    s = memory_summary.summarize(rows)
    assert s["baseline_p1"]["failed"] == s["baseline_p1"]["n"] == len(SENTENCES) * 2  # 2 warm runs
    assert s["baseline_p1"]["total_ms_p50"] == "insufficient n"  # no ok samples: never 0
    assert memory_summary.exit_status(rows) == 1


def test_invalid_cold_run_recorded_and_fails():
    rows = go(Stub(), unload=bad_unload)
    assert any(r.get("type") == "cold_invalid" for r in rows)
    assert not any(r.get("phase", "").endswith("_cold") for r in rows if r.get("type") == "req")
    assert memory_summary.exit_status(rows) == 1


def test_context_scoping_blocks_short_reply():
    mem = TranslationMemory("m")
    r = memory_core.request(mem, Stub(), "m", "Yes.", FX["context"], "t", 0, 0)
    assert r["commit"] == "stored"
    assert mem.lookup("Yes.", FX["other_context"], ("full",)) is None
    assert mem.lookup("Yes.", FX["context"], ("full",)) is not None


def test_percentile_needs_enough_n():
    assert memory_summary.pct([1.0, 2.0], 50) == "insufficient n"
    assert memory_summary.pct([float(i) for i in range(20)], 95) != "insufficient n"
