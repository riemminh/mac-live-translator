# P03-U2 Replay: memory wired, missing-translation check

Branch `refactor/hybrid-translator`, base HEAD 9b865b4. No production file touched.

## Status
| Task | Status |
|---|---|
| 1. Memory in replay (`--memory on\|off`, `--passes N`, tier/source, summary) | DONE |
| 2. Checker detects MISSING / duplicate / out-of-order, exit non-zero | DONE |
| 3. One real 35 s replay, 2 passes, checker run | DONE |

## Task 1
- `benchmarks/run_replay.py` builds memory with the public `memory.engine.build_memory(cfg, emit)` (same call as `pipeline/live.py`) and passes it to both `run_asr_worker` and `run_translation_worker`.
- Flags: `--memory on|off` (default on), `--passes N`, `--pass-gap-s` (default 12 s silence so pass-1 finals commit), `--memory-db PATH` (explicit opt-in).
- Memory is session-only by default (the env var `MAC_LIVE_TRANSLATOR_MEMORY_DB` is removed inside the runner). Entries produced by the model are unverified, so by the 02.1 policy they live only in the session and are never written to disk.
- New `benchmarks/replay_summary.py`: per-segment `tier`/`source`, `llm_calls` (count of `ollama_stats` events), `hits`, per pass. Written as a `replay_summary` event in the JSONL and printed. `meta` has `pass_starts`.
- Both passes run in one session as one audio stream (seq stays continuous).

## Task 2
`benchmarks/replay_check.py` rewritten. Per (session, id): each `english_final` needs exactly one non-empty `vietnamese_final` that is not earlier than it.
- MISSING reasons: `no vi final`, `empty vi`, `skipped/incomplete only`.
- DUPLICATE, OUT_OF_ORDER (VI before EN) also fail.
- Counts events named `translation_incomplete*` / `translation_skipped*`; unknown event names are ignored.
- Leak check kept (ratio > 2.5 or shared 4-word run with an earlier VI of the same session and pass; same pass only, or pass 2 would always "leak").
- Exit 1 on any problem. The revision is not used as a match key: EN finals carry none and VI finals carry the later revision.
- Tests: `tests/test_phase03_replay_check.py` (8) with synthetic rows: missing VI, empty VI, skipped only, duplicate, out-of-order, other session, second pass, exit code, summary. The old checker cannot import `analyze`, so these fail on it.

## Commands
| Command | Result |
|---|---|
| `uv run --locked python -m pytest -q tests/test_replay_*.py tests/test_phase03_replay_*.py` | 18 passed |
| `uv run --locked python -m compileall -q <AGENTS.md list>` | exit 0 |
| `git diff --check` | exit 0 |
| `ollama serve` (I started it, then stopped it) | not running now |
| `uv run --locked python -m benchmarks.run_replay --wav benchmarks/fixtures/audio/meeting_01.wav --drain-s 15 --passes 2` | artifact written; errors [], dropped 0 (exit code not captured by my shell; the code returns 0 in that case) |
| `uv run --locked python -m benchmarks.replay_check <artifact>` | exit 0 (OK) |

## REAL replay numbers
Artifact: `benchmarks/out/replay_20261130_142136_f9e768ea.jsonl` (old artifacts kept). One run, cold, n=1.
- EN finals 16 (8 per pass), VI finals 16, **missing 0**, duplicate 0, out of order 0, skipped/incomplete events 0, audio dropped 0.
- Pass 1: 8 finals, all `llm`, 0 hits. Pass 2: 8 finals, **5 `session_exact`** (ids 10-14), 3 `llm` (ids 9, 15, 16).
- LLM calls total 15 (counted as `ollama_stats` events; one call per LLM fragment, not per final). Pass 2 exact finals came 0.0005 s after the EN final.
- Leak ratios VI/EN: pass 1 = 1.62, 1.09, 1.29, 1.38, 1.12, 1.55, 1.42, 1.44. Pass 2 identical. No leaks.

## Findings (not fixed, production out of scope)
- The bad stitched finals from pass 1 were committed to memory and replayed as exact hits in pass 2: id 12 "cập nhật Vui lòng cung cấp tài liệu", id 14 "…trước nhé Chúng tôi đưa ra quyết định cuối cùng". The checker does not flag them, because the ratios are normal. Ids 4, 6, 7 are still ugly; id 7 has "hoàn thành hoàn thành" (the `repeated_word` flag is only reported in the row). The commit gate lets wrong-but-covered text into memory.
- Ids 1, 7, 8 were not reused in pass 2 (ids 9, 15, 16 went to the LLM). I did not check why (short or ambiguous text, or no commit).

## Limits
- One run, n=1, 35 s, one machine. No repeat, no soak.
- The checker finds missing/duplicate/leaks. It cannot judge translation quality or fragment stitching.
- The pass boundary is taken from `meta.pass_starts` by EN final time, so a final that lands late across the boundary is put in the next pass.
- Persistent DB path was not exercised.

## Blockers
None.
