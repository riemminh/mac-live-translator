# W2 Performance Audit + Baseline (Phase 01)

Repo branch `refactor/hybrid-translator`, HEAD `52ad69b`. Source paths are relative to `mac_live_translator/`. Date 2026-11-30.

## 1. Task status

| Item | Status |
|---|---|
| Review Whisper/Ollama/scheduler/queue/cancel/backpressure | DONE (static, with path:line) |
| M1 Pro 16GB fit review + env record | DONE (partly estimated, marked) |
| Baseline runner under `benchmarks/` | DONE (text runner + report). `run_replay.py` NOT written (see Blockers) |
| Text translation cold/warm baseline | RAN (real, n below) |
| Audio replay / 15-min realtime / Whisper timing / hybrid tiers | NOT RUN |
| compileall + git diff --check | PASS |

## 2. Files reviewed

`AGENTS.md`, `context/hybrid-translator/{00_START_HERE,05_BENCHMARK,phases/01_AUDIT_BASELINE}.md`, `reports/phase01/{W1_source_audit,W3_ui_arch_audit}.md` (W3 only skimmed for scope). Source read in full: `asr/whisper.py`, `translation/{ollama,models,scheduler,worker}.py`, `config.py`, `events.py`, `pipeline/metrics.py`, `pipeline/live.py:25-34`. `asr/segmentation.py`, `translation/worker_jobs.py` taken from W1 line citations, grep-checked only.

## 3. Findings + evidence

### 3.1 Whisper (MLX)
- Model `mlx-community/whisper-small.en-mlx` (`config.py:10`). Local cache: `weights.npz` 459 MB (`~/.cache/huggingface/hub/...`). Loaded offline only: `local_files_only=True` (`asr/whisper.py:18`).
- Decode is `mlx_whisper.transcribe(audio, path_or_hf_repo=..., temperature=0.0, condition_on_previous_text=False)` (`asr/whisper.py:28-35`). No `fp16`, `no_speech_threshold` or thread setting is passed. MLX uses the GPU by default on Apple silicon; no thread knob exists in the code. mlx_whisper loads the model through its own cache on each call path; the warm-up call at `pipeline/live.py:30` primes it. Whether mlx_whisper re-reads weights per call was not measured.
- Per-call cost scales with window up to 7 s every 0.75 s on the same thread that drains audio (W1 `segmentation.py:53-55,183`, P1-5). No ASR timing was measured here: NOT RUN.

### 3.2 Ollama
- Model `translategemma:4b` (`config.py:11`). Installed: gemma3 family, 4.3B, Q4_K_M, file 3.3 GB (`/api/tags`).
- Request options: `temperature 0, num_ctx 1024, num_predict 160, keep_alive 10m` (`translation/ollama.py:105-106`, same at `:54-55`). No `num_thread`, `num_gpu` or `seed` is set. `ollama ps` showed `100% GPU`, context 2048 (the server reported 2048, not the 1024 requested; cause not investigated).
- A new `requests.Session` per call, no connection reuse (`ollama.py:43,92`). Local TCP cost was not isolated.
- Prompt: system text of about 120 tokens is sent every call. Measured `prompt_eval_count` is 128-130 for a 4-word input (raw file). Prompt eval duration varied from 60 ms to 310 ms for the same-size prompt, which looks like prefix-cache hits on some calls. Not verified further.
- Timeouts: `(5, 45)` connect/read (`ollama.py:57,109`).

### 3.3 Scheduler, queue, cancel, backpressure
- Capture queue 400 blocks of 20 ms; oldest dropped when full (`pipeline/live.py:35,52-56`, via W1). A decode longer than 8 s can cause an audio gap.
- Translation queue limit: `high_jobs + low_jobs >= 16` raises `RuntimeError` and stops the session (`translation/scheduler.py:88-91`). Backpressure is therefore "stop the session", not "drop oldest" or "slow down". Speculative jobs are skipped when `high_jobs > 0` or `low_jobs >= 8` (`scheduler.py:36-38`).
- One consumer thread, one Ollama request at a time (`translation/worker.py:26-76`). Priority: fragment > speculative > reconcile (`worker.py:40-56`). No concurrency, so queue wait grows with every slow request.
- Cancel: speculative uses `cancel_event` and the stream loop checks it per received line (`ollama.py:113-118`). The check runs only when a line arrives. A stuck prefill (cold load, 3-4 s measured below) cannot be cancelled until the first line. Fragment cancel is not tied to `stop` (W1 P1-2, `worker_jobs.py:66,110`).
- Busy-spin when a low job exists while speaking (`worker.py:34,54,58-62`, W1 P1-1). CPU cost not measured.

### 3.4 Fit for MacBook M1 Pro 16GB
| Component | Size | Evidence |
|---|---|---|
| Whisper small.en MLX weights | 459 MB on disk | `du` of snapshot |
| translategemma:4b Q4_K_M | 3.3 GB file | `/api/tags` size 3298875707 |
| Ollama loaded size reported | 904-947 MB | `/api/ps` and `ollama ps` (this Ollama build). Lower than the file size, so treat as unverified; process RSS NOT MEASURED (`ps` blocked in sandbox) |
| PySide6 + python + torch in venv | not measured | |

Estimate (not measured): both models plus GUI fit in 16 GB with room, but Teams/Meet plus browser plus these workloads was not tested. The 05_BENCHMARK target (warm fast model <300 ms) is near the measured warm first-token P50 for this model (320 ms), see below. The CPU thread count is not configured anywhere in the code; MLX and llama.cpp pick their own. Host free memory was 35-51% (memory_pressure) during the run.

## 4. Environment (no secrets)
arm64, Apple M1 Pro, 10 CPU, 17179869184 bytes RAM (16 GB), macOS 27.2.1, CPython 3.12.12 (uv 0.9.27), Ollama client 0.40.14, battery power (78%, discharging) — power mode is not controlled, which may affect timing. Installed Ollama models: `translategemma:4b` only. HF cache: `mlx-community/whisper-small.en-mlx`. `.venv` was created by `uv run --locked` (already git-ignored).

## 5. Commands executed
```
uname -m; sw_vers -productVersion; sysctl -n hw.memsize hw.ncpu machdep.cpu.brand_string
uv run --locked python -V
ollama serve   # started by me (nohup), local only; stopped afterwards with pkill -f "ollama serve"
curl http://127.0.0.1:11434/api/tags
uv run --locked python -m benchmarks.run_text --warm-runs 3     # run 1 (see note) and run 2
uv run --locked python -m benchmarks.report benchmarks/out/text_20261130_111223.jsonl
uv run --locked python -m compileall -q benchmarks              # exit 0
git diff --check                                                 # exit 0
```
Note: run 1 (`text_20261130_111133.jsonl`) recorded Ollama RSS as 0 because `ps` is blocked. I fixed the sampler (None when unavailable, `/api/ps` size instead), deleted that one file I had created myself in the ignored `benchmarks/out/`, and re-ran. Latency numbers of run 1 were similar (cold 5.3 s, warm P50 481 ms, n 57). Run 2 is the reported one.

## 6. Actual test results

Runner `benchmarks/run_text.py`, production `translate_stream` unchanged, streaming, loopback only. Model unloaded (`keep_alive 0`) before the cold request. One run, 19 synthetic sentences (fixture sha256 `a0d7c38c079f0108033dd3e54d06b7cf63042d404d5651afed68fdce4e2ceebf`) x 3 warm passes. Raw output: `benchmarks/out/text_20261130_111223.jsonl` (git-ignored, contains the sentence text).

| Phase | n | failed | First token P50 | P95 | Total P50 | P95 |
|---|---:|---:|---:|---:|---:|---:|
| cold (first request after unload) | 1 | 0 | 3696 ms | n/a (n=1) | 3854 ms | n/a (n=1) |
| warm | 57 | 0 | 320 ms | 391 ms | 467 ms | 1001 ms |

- Cold request: Ollama `load_duration` 3.34 s of 3.85 s total. Cold n=1 only; run 1 gave 5.3 s, so cold varies between runs.
- Warm total scales with output length: 230-600 ms for 1-7 word sentences, 922 ms and 1324 ms for the two long sentences (single sample per pass, 3 passes).
- Ollama loaded-model size via `/api/ps`: 904 MB after load. Process RSS, CPU %, GPU %, swap: NOT MEASURED.
- Fast-model target (warm <300 ms) not met by this model on this fixture (first token P50 320 ms; this is text-only, not end-to-end).
- Quality observation (my single read, not a formal review, 05_BENCHMARK checklist not completed): "You should approve it." -> "Tôi nên phê duyệt." and "You must approve it." -> "Tôi cần phải phê duyệt nó." translate "you" as "I" (subject error). "The meeting starts at 3 PM." -> "15:00" is acceptable. Negation (`can't`) and 15 vs 50, 3 PM vs 3 AM were kept correctly in this sample. "Yes."/"Okay."/"That's fine." gave short outputs (Được rồi for two different inputs). These are regression candidates for Phase 04+, not a measured error rate.

NOT RUN: Whisper decode latency, audio replay, 15-minute run, cold startup (app-level), hybrid/cache tiers, RAM growth, CPU/GPU, queue age, drops, cancel latency. First/stable/final VI percentiles cannot be given: they need the live pipeline events.

## 7. Blockers
- BLOCKED-HARDWARE/FIXTURE: no audio fixture with permitted rights exists in the repo, and replay needs BlackHole-free PCM injection into `segmentation` plus an event sink. Writing it means instrumenting or wrapping the pipeline; I stayed read-only on production. `run_replay.py` is not written.
- `ps` and likely other process tools are blocked in this sandbox, so process RSS/CPU sampling is not possible here. Use `memory_pressure`, Activity Monitor, or `top -l` from the user shell.
- Power: on battery, mode unrecorded. Re-run on AC with a fixed power mode for the final baseline.

## 8. Recommendations
1. Treat the 57-sample text run as a smoke baseline only. For the Phase gate repeat on AC power, add 5+ cold runs (unload between), and keep n and raw JSONL.
2. Phase 02 gate needs `run_replay.py` driving `asr.segmentation` with timed PCM and the existing `trace`/`ollama_stats` events (`pipeline/metrics.py`, `events.py`). Needs one licensed 2-5 minute recording and the user's decision on where it lives (ignored dir).
3. Cold start is 3.3-5.3 s of model load: warm Ollama before "ready" (already done at `pipeline/live.py:32`). Keep that.
4. Add `ollama_stats` fields (`load_duration`, `prompt_eval_duration`, `eval_count`) to the baseline; they separate load, prompt and decode as 05_BENCHMARK asks. The runner already records them.
5. Cheap fixes that affect latency and are already in W1: cancel in-flight streams on stop (P1-2), reuse one HTTP session (P2-3), stop the busy-spin (P1-1). Do not optimize before the replay baseline exists.
6. Check why Ollama reports context 2048 when 1024 is requested, and why `/api/ps` size (904 MB) is below the 3.3 GB file, before using either number as a RAM gate.
7. Subject-pronoun errors ("you" -> "I") belong in the adversarial fixture; add after tune/final split.

## 9. Artifacts
- `benchmarks/common.py` (79 lines), `benchmarks/run_text.py` (98), `benchmarks/report.py` (42), `benchmarks/__init__.py`, `benchmarks/fixtures/text_en.json`, `benchmarks/out/.gitignore`.
- Reproduce: `ollama serve` (separate shell), then `uv run --locked python -m benchmarks.run_text --warm-runs 3` and `uv run --locked python -m benchmarks.report <jsonl>`.
- Not checked: Whisper timing, replay, formal quality review. Risk: single run on battery power, so numbers are indicative only.
