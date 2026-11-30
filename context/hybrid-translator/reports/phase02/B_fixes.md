# Phase 02B review fixes (F1, F3, F4, F5, F6)

Branch `refactor/hybrid-translator`, base 2eebea5. Not done by request: F2, F7, F8 (documented limits).

| Finding | Status | Change |
|---|---|---|
| F4 | FIXED | `engine.py`: one RLock covers generation bumps and check+put in commit/verify/reset/clear/disable/close, and passes the persistent generation read inside the lock. `writer.py`: `clear()` sets an Event flag the thread checks before each batch, so a full queue cannot drop the SQL clear. The flag runs first, so new-generation rows survive. |
| F3 | FIXED | `normalize.py`: ambiguous = at most 4 words, or first word in yes/no/okay/ok/yeah/right/sure/exactly. Needs context fingerprint. |
| F1 | FIXED | `quality.py`: numbers compared in order, not sorted. Added-negation stays a known limit. |
| F6 | FIXED | Rule-checked LLM results are stored as `model_generated`. `session.py` evicts non-verified entries first; a verified one only goes if all are verified. |
| F5 | FIXED | `writer.py`: one error per failure state (`db`, `queue`), reset when a write or enqueue succeeds. |

Files: `mac_live_translator/memory/{engine,normalize,quality,session,writer}.py`; new `tests/test_memory_fixes.py` (7 tests); existing `tests/test_memory_{core,jobs,store}.py` lengthened sample sentences to 5+ words (the old 3-4 word samples are now context-scoped by F3).

## Tests that fail on old code
All 7 in `tests/test_memory_fixes.py` (stashed `memory/` source, 7 failed).

## Commands
- `uv run --locked python -m pytest -q tests/test_memory_*.py`: 67 passed
- `uv sync --locked`: exit 0; compileall (AGENTS.md list): exit 0; `git diff --check`: exit 0
- Full `pytest -q`: 129 passed, 1 failed: `tests/test_run_memory.py::test_repeat_hits_and_calls_avoided` (hybrid_p2 hits 16, llm_calls 22, expected 0). It is the benchmark worker's untracked file (`benchmarks/**`, not mine). Cause: F3 makes short/yes-opener fixture sentences context-scoped, so repeats without matching context miss. Not changed.

## Blockers / notes
- The benchmark fixture `benchmarks/fixtures/memory_en.json` and its test need the benchmark owner to adjust, then lookup numbers must be re-run (as the decision says).
- Not verified: real Qt, Ollama, hardware. The F4 race test uses a stub persistent store with threads.
