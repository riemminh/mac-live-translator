# Phase 04 Preflight PA: memory privacy and stitched cache

Branch `refactor/hybrid-translator`, base 728d222. All three items DONE.

## Public API (for PC)

- Config (`mac_live_translator/config.py`):
  - `memory_persistent: bool = False` (NEW, explicit opt-in)
  - `memory_db_path: str = ""` (unchanged name; used only when `memory_persistent is True`)
  - `memory_enabled`, `memory_session_cap`, `memory_index_cap`, `memory_persist_unverified` unchanged.
- `gui/run_config.py` MUST now set `memory_persistent=persistent and memory` next to `memory_db_path`.
  Until PC does this, the UI toggle yields NO persistence (safe default).
- Admin helper (`mac_live_translator/memory/admin.py`):
  `clear_persistent_db(path: str) -> ClearResult`; `ClearResult(ok: bool, rows_deleted: int = 0, files_removed: int = 0, error: str = "")`.
  Deletes all rows, VACUUMs, removes db + `-wal` + `-shm`. Refuses empty, `/`, `~`, `.`, directories, symlinks, and sqlite files without an `entries` table. Missing file = ok. Call it with the pipeline stopped.

## 1. Env cannot enable persistence: DONE
`memory/engine.py::build_memory`: path is read only if `cfg.memory_persistent is True`; then `memory_db_path`, else env `MAC_LIVE_TRANSLATOR_MEMORY_DB`. Config off: no PersistentMemory, no file, no thread.
Tests `tests/test_preflight_mem_privacy.py`. Fail on pre-fix code: `env_set_config_off_opens_nothing`, `env_set_config_off_even_with_explicit_path`, `truthy_non_bool_does_not_opt_in` (checked with stash).
Existing tests `test_memory_store.py` and `test_phase021_cache_persist.py` got `"memory_persistent": True` in their fake configs (one line each).

## 2. Admin helper: DONE
Tests: clear rows+files, other files kept, missing file, unsafe paths, directory, foreign sqlite.

## 3. No stitched full entries: DONE
`translation/reconcile.py::maybe_finalize`: `commit` also needs `reconciled_text is not None or fragments_count == 1`. The final is still shown. Fragment commits (`worker_jobs.py`) untouched.
Tests `tests/test_preflight_mem_stitch.py`: stitched not committed and not served on replay (fails pre-fix); single whole-sentence final committed; reconcile pass committed; fragment entries still stored.

## Verification
- `uv run --locked python -m pytest -q tests/test_memory_*.py tests/test_phase021_*.py tests/test_preflight_mem_*.py`: 201 passed.
- Pre-fix check: with engine.py and reconcile.py stashed, 4 new tests failed.
- compileall (AGENTS.md list) and `git diff --check`: both exit 0.

## Limits
- A sentence of 2+ fragments with no risky boundary is never cached as full (hit rate on such repeats drops; fragments still hit). `shortcut`: could cache once a reconcile pass is run for all multi-fragment finals.
- Opt-in is enforced in `build_memory` only; any other code building `PersistentMemory` directly is not covered (none found).
- Full suite and hardware not run (per rules). `gui/state/captions.py` is modified in the tree by PB; not mine, not staged.
