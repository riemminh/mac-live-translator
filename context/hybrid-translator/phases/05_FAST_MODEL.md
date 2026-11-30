# Phase 05 — Fast model qualification
**Goal:** Reduce miss-path inference if measured quality allows.

Tasks:
- Verify OPUS-MT EN-VI weights, tokenizer/config/license, CT2 INT8 compatibility with actual macOS arm64 Python 3.12; pin model/revision/dependencies. Check actual availability; if incompatible, record and benchmark another local specialized model only with evidence. No model download during live meeting.
- Benchmark current TranslateGemma baseline vs candidate on same held-out text/meeting audio, with Whisper concurrently and typical calls. Warm and cold separately. Try controlled CPU threads 1/2/4; report CPU/RAM impact, ASR latency and quality.
- Only if qualified, implement adapter with one warm instance, fast-only diagnostic and hybrid fallback; runtime quality checks conservative. Fallback on disabled/unavailable/invalid/high-risk; no double inference on every call. If backend non-cancellable, discard stale output. If not qualified, retain LLM default and mark phase findings; no forced adoption.

Gate checklist:
- [ ] Actual install/license/revision validated or blocked with logs.
- [ ] Held-out quality and critical errors reviewed; not worse on acceptance set; fallback behavior tested.
- [ ] Actual P50/P95 and concurrent ASR impact measured or BLOCKED-HARDWARE; <300ms aspirational.
- [ ] Adapter mock correctness tests incl timeout/error/cancellation; no network runtime.
- [ ] No forced default switch without evidence; all tests/compile/diff, progress.

Prompt: Benchmark first; integrate fast model only if it passes quality and resource gates. Do not claim acceleration from model size alone.
