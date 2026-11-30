"""End-to-end wiring: memory and stop reach every finalization and speculative path."""

import inspect
import threading
import time
from collections import deque

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.pipeline import live
from mac_live_translator.translation import reconcile_job, worker, worker_jobs
from mac_live_translator.translation.models import SpeculativeJob
from tests.test_lifecycle_support import CFG, Events, make_scheduler, make_segment, recent

EN = "we ship the release today"


def test_translation_worker_passes_memory_to_speculative(monkeypatch):
    seen = {}
    stop, mem, sched = threading.Event(), TranslationMemory("m"), make_scheduler()
    job = SpeculativeJob(1, 1, EN.split(), "", time.monotonic())
    jobs = [("speculative", job)]
    sched.take_next = lambda fast: jobs.pop(0) if jobs else None

    def fake(cfg, scheduler, payload, emit, stop_, memory=None):
        seen["memory"] = memory
        stop.set()

    monkeypatch.setattr(worker, "execute_speculative_job", fake)
    worker.run_translation_worker(CFG, sched, Events(), stop, {"translation": 0}, deque(), memory=mem)
    assert seen["memory"] is mem


def test_live_passes_memory_to_asr_worker():
    src = inspect.getsource(live)
    assert "run_asr_worker(cfg, blocks, scheduler, emit, stop, dropped, recent_final_en, memory)" in src


def test_reconcile_job_passes_stop_to_finalize(monkeypatch):
    calls = []
    monkeypatch.setattr(reconcile_job, "maybe_finalize", lambda *a, **k: calls.append(k.get("stop")))
    stop = threading.Event()
    sched = make_scheduler()
    seg, _ = make_segment(sched, EN.split(), final=EN)
    monkeypatch.setattr(reconcile_job, "translate_stream", lambda *a, **k: "Bản dịch")
    reconcile_job.execute_reconcile_job(CFG, sched, seg, EN, Events(), recent(), None, None, stop)
    assert calls == [stop]

    def boom(*a, **k):
        raise ValueError("x")

    monkeypatch.setattr(reconcile_job, "translate_stream", boom)
    seg.reconciled = False
    reconcile_job.execute_reconcile_job(CFG, sched, seg, EN, Events(), recent(), None, None, stop)
    assert calls == [stop, stop]


def test_fragment_job_passes_stop_to_finalize():
    assert "memory=memory, stop=stop)" in inspect.getsource(worker_jobs.execute_fragment_job)


def test_segmentation_enqueue_passes_start():
    from mac_live_translator.asr import segmentation

    assert "start=len(prefix)" in inspect.getsource(segmentation.run_asr_worker)
