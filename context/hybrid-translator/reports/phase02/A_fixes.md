# 02A fixes (review RA findings F1, F2, F3, F5)

## Task status
Done: F1, F2, F3, F5. Not touched: F4, F6. No hardware, Ollama or benchmark run.

## Files
- `mac_live_translator/translation/worker_jobs.py`: F1 (stale/cancelled fragment error is dropped, not failed), F5 (`token` returns if `frag.cancel` is set).
- `mac_live_translator/pipeline/queueing.py` (new): `put_making_room`, drop oldest, one retry, never raises.
- `mac_live_translator/gui/window.py`: `post` uses `put_making_room` for stopped/error (F2).
- Tests: `tests/test_lifecycle_jobs.py` (+2), `tests/test_lifecycle_scheduler.py` (+1), `tests/test_lifecycle_queueing.py` (new, 3).

## Commands
| Command | Exit |
|---|---|
| `uv run --locked python -m pytest -q tests/test_lifecycle_*.py` | 0 (34 passed) |
| `uv run --locked python -m pytest -q` (once) | 0 (56 passed) |
| compileall (AGENTS.md list) | 0 |
| `git diff --check` | 0 |

## Fail-before-fix evidence
- F1 `test_failure_of_a_cancelled_fragment_does_not_skip_the_segment` and F5 `test_cancelled_fragment_does_not_emit_a_partial`: stashed `worker_jobs.py`, both FAILED (2 failed, 12 passed). Pass after.
- F3 `test_take_next_holds_reconcile_while_speaking`: mutation M2 (removed `and not self.active_speaking`) makes it FAIL. Restored afterwards.
- F2 tests: the old inline code raised `queue.Empty` in the race; new tests cover race and never-fits. The old code is inline in Qt `Window`, so no pre-fix run was done (reasoning only).

## Limits
`Window.post` itself is not tested with a Qt window; only the pure helper is. If the queue never fits, a `stopped`/`error` event is still lost (returns False).

## Not checked
Hardware replay, real Ollama cancel behaviour.
