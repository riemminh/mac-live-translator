# 02.1-A Cache correctness, persistence policy, import/export

Branch `refactor/hybrid-translator`, base HEAD 131977f. Tests: mocks only, no inference, no benchmarks, no full suite.

## Status per requirement

| Req | Status | Notes |
|---|---|---|
| 1a Quality rules | DONE (heuristic) | person, negation both ways, numbers/quantity order, modality, tense |
| 1b Persistence policy | DONE | verified-only by default, explicit `approve()`, legacy rows kept but unused |
| 6 Import/export | DONE | same quality gate, generation fence, scoped round trip |

## 1a Quality rules (heuristic filter, NOT proof)
`quality.py` now runs `check_numbers`, `check_negation`, `check_person`, `check_modal` after the old checks. A pair that passes can still be a wrong translation. Code docstrings say so.
- `quality_person.py`: unambiguous VI pronouns only (tôi, chúng tôi/ta, bạn/các bạn, họ, anh ấy, cô ấy ...). Reasons: `person mismatch`, `person order` (I/you swap).
- `quality_neg.py`: EN not/n't/no/never/none/nothing/nobody/nowhere/neither/nor/cannot/without vs VI không/chưa/chẳng/đừng/chả (+ khỏi, đâu, cấm, thiếu, vắng, miễn, hết accepted as translations). `negation lost` and `negation added`. Exempt: implicit EN negatives (unable, fail*, un-words ...), question particle `...không?`, VI compounds (không gian, không khí, không sao ...).
- `quality_num.py`: digits compared in value and order. Spelled two..ten and hai..mười count as digits (so `three`/`3`/`ba` agree; `3 managers and 5 engineers` vs swapped is rejected). Composed numbers fall back to digits only.
- `quality_modal.py`: must/should/can/may need a VI counterpart (`modality lost`); VI phải/nên/có thể without an EN cause is `modality added`; `must not` -> `không phải` is `modality changed`; will/'ll/going to need sẽ/time word, past cues need đã/hôm qua (`tense lost`); VI sẽ/đã without EN cue is `tense added`.

## 1b Persistence policy (behaviour change)
- Default: only `user_verified` entries are written to SQLite, loaded into the RAM index, or reused from it. `PersistentMemory(allow_unverified=False)`; config `memory_persist_unverified=False` (added to `config.py`, one line).
- Model output stays session-only. `Store.load(verified_only=True)` keeps old unverified rows out of the index (they do not crowd the capped index). Rows stay on disk, nothing deleted. `allow_unverified=True` brings the old behaviour back.
- `TranslationMemory.approve(text, context="", kind="full") -> bool`: explicit only. Upgrades a cached pair to `user_verified` and persists it. False if nothing is cached. Existing `user_verified` is never overwritten (LRU and SQL precedence).
- Existing tests updated honestly: `test_memory_store.py` (restart, opt-out, clear, write-failure used `commit` and expected persistence; now `verify`; bounded-index rows now `user_verified`; test renamed `..._verified_full...`), `test_memory_jobs.py::test_only_full_final_is_persisted_and_survives_restart` (opts in with `allow_unverified=True`), `test_memory_core.py` near-miss sample VI got `Hôm qua` because of the new tense rule.

## 6 Import/export
- `exchange.preview_import`: every row goes through `check_quality`, normalization, limits, and scope rules. Quality failures go to `ImportPreview.rejected` (reported, skipped on apply, even with `confirm_verified`). Structural errors still refuse the file.
- Generation fence: preview records `memory.generation` and the persistent generation. `apply_import` -> `TranslationMemory.store_imported` (under the memory lock) stores 0 if reset/clear/disable/close happened after the preview. It also re-runs the quality gate.
- Scoped round trip: export already wrote `scope`; import refused it. Now a 16-hex fingerprint scope is accepted for short replies, and re-imports into the same context (hit with same context, miss with another or none). Scope `""` on an ambiguous text, and a fingerprint scope on a long text, are rejected. Unconfirmed `*` on an ambiguous text is skipped.
- Export merges persistent and session entries without duplicates (highest level wins).

## Tests (new files; failing on pre-fix code = 42 of 72, checked with `git stash` of memory/** and config.py)
- `tests/test_phase021_cache_quality.py`: 32 known-bad pairs (all fail pre-fix except those the old rules already caught) and 21 good pairs; one test shows a fluent wrong pair still passes (limit).
- `tests/test_phase021_cache_persist.py`: unverified never written or reused; approve persists and survives restart; no automatic approval; legacy rows kept and not reused; no crowding; flag restores old behaviour; verified never overwritten. Pre-fix fails: 5 of 7.
- `tests/test_phase021_cache_exchange.py`: quality rejects in preview/apply; stale preview after reset/clear/disable; ambiguous unscoped row; scoped and unscoped round trips, verified and unverified; scope/text mismatch; export dedupe. Pre-fix fails: 11 of 16.

## Commands
- `uv run --locked python -m pytest -q tests/test_memory_*.py tests/test_phase021_cache_*.py` -> 139 passed, exit 0.
- compileall (AGENTS.md list) exit 0. `git diff --check` exit 0. All files <= 200 lines (engine.py 167).

## Remaining limits
- Rules are heuristics. They miss wrong terms, wrong subject without pronouns, number attached to the wrong noun, and they over-reject (a false reject is only a cache miss): e.g. `Can you hear me?` -> `Bạn nghe thấy tôi không?` has no `có thể`, so it is rejected.
- "một", "năm" (year) and composed numbers are only partly handled.
- `approve()` has no UI yet. Persistent clear is still a logical delete (RB-F8, not in scope).
- Pre-existing DBs: unverified rows remain on disk until `clear_persistent`.

## Blockers
None. Edited outside owned paths: `mac_live_translator/config.py` (+1 line, flag default False).
