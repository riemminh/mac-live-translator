# E2 memory namespace and correctness fixes (Phase 06.1)

Branch `refactor/hybrid-translator`. No inference, no hardware, no benchmark run.

## Changes
1. **Engine namespace.** `memory/versioning.py`: `ENGINE_NAMESPACE = "envit5-ct2-int8@840bc881"`, always hashed into the cache policy (also when templates/preloaded are off). Old policy-1 (TranslateGemma) rows stay on disk, never loaded or served. `engine.py` and `persistent.py` default to `namespace_policy(None, None)` (no more `POLICY_VERSION` default). `Store.load` now also carries over `user_verified` rows of any other policy/model (the user's own text, re-keyed in RAM only). guard_checked/model_generated of another namespace are isolated, even with `allow_unverified`. No migration, no row rewritten.
2. **Stitched validation.** `translation/reconcile.py`: a result of 2+ joined fragments is run through `check_quality` for every tier (was: only tier `llm`). Failure gives `translation_incomplete` + `incomplete` final, and it is never stored. Stitched text is never committed as "full".
3. **Repeats.** `quality_artifact.py`: repeat rule is now "more doubled groups in the output than in the source" (counts, EN vs VI). `rất` removed from the doubling exemption. `reconcile_stitch.stitch(parts, source)` trims a doubled boundary only when the source has no repeat.
4. **Tense.** `quality_modal.py`: missing future/past marker no longer fails. "sẽ" fails only against a past-only source, "đã" only against a future-only source; an explicit time word (yesterday, ago, last X, tomorrow, next X, tonight) lost still fails ("tense lost"). Number/time/timezone/negation/name/person guards untouched.
5. **Clock spacing.** `quality.py`: `"3: 30"` is read as `3:30` for comparison only; text is not changed. (Number tokens already ignored the space; the normalization covers the time rules.) Real errors (`4: 30`, `3: 40`) still give "number mismatch".
6. **Revision fence.** The live state is `gui/state/captions.py` (there is no `gui/ui_state*.py`; `translation_events.py`/`subtitle_state.py` are legacy and unchanged). A `translation_revision` for a segment with no partial yet is buffered (one slot per segment, newest wins, bounded by the 300-segment cap), applied when the older partial arrives, dropped on final or cancel.

## Tests (`tests/test_phase061_memory.py`, 17 cases)
On old code (source stashed, tests kept): 13 of 17 fail: namespace, "no no no", "bye bye", garbage loop, stitch repeat, 3 tense false positives, 4 stitched tier cases, revision-before-partial. The clock-spacing test and "very very", "had had" pass on old code too (kept as guards).
Updated existing tests whose old expectation was the removed behavior: `test_phase021_cache_quality.py` (two tense-added and one tense-lost case replaced by real contradictions), `test_phase04_int_chain.py` (policy for no tiers != 1; user_verified carried across a template bump), `test_phase021_cache_persist.py` (old-namespace row stays unused even with `allow_unverified`).
The two tense false-positive sentences are rebuilt from the INT_gate replay events (id 1 text exact; id 8 English source reconstructed as "Thank you, that was all I need for today.", the log stores only VI).

## Commands and results
- `uv run --locked python -m pytest -q tests`: 817 passed.
- `uv run --locked python -m compileall -q mac_live_translator tests`: ok. `git diff --check`: ok. No file over 200 lines.

## Limits
- Repeat rule compares counts over the whole sentence, not position: a garbage loop hidden in a sentence whose source also repeats elsewhere passes.
- Tense: "I need ... yesterday" style unmarked contradictions pass (Vietnamese has no tense).
- `user_verified` carried from another model is shown for the same normalized text; not re-checked against the new engine.
- `preloaded/loader.py::PreloadedSet.to_entry` still defaults to `POLICY_VERSION` (not my file; callers pass `policy`).
- Working tree also has deleted `tests/test_lifecycle_ollama.py` and `tests/test_phase021_life_ollama.py` (not mine, not staged).
