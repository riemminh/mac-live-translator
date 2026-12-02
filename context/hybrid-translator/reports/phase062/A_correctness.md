# Phase 06.2 A: correctness and simple final translation

Branch `refactor/hybrid-translator`, base 8975ee4. Evidence: `session_20261201_120620_s1.jsonl` (1597 events, read only, not committed). Event numbers below are 0-based line indexes.

## Findings from the log

| Problem | Cause | Evidence |
|---|---|---|
| 55 of 110 VI partials repeat | `translate_stream` calls `on_token` once with the full string, then returns it. Fragment job emitted in `token` and again when done. Speculative job emitted in `token` and again with `result`. | pairs 27/28, 47/48, 74/76, 102/104 ... 1590/1591 (56 repeats found by text compare) |
| Stable text repeated a draft | Done-emit did not look at what was already visible | 1362 (seg 13 stable = draft 1335) |
| Suffix-only draft can replace stable caption | Draft job only has the uncommitted words (4 to 10). Its revision can be newer than the stable partial while the next fragment still translates, so `CaptionState` accepts it. | drafts 206, 1082, 1246, 1265 are suffix-only (seg 2, 11, 12) |
| Seg 12 lost "based on some of the trends." | Fragment 1 = 2 sentences + comma (hash 26483cb19f, event 1216). EnViT5 returned an unrelated sentence (1226). Quality gate flagged "sentence missing" (1289, 1293). The source was cut mid-sentence at "if you scroll down," by the stability rule, not by a bug in `final_path`. | 1211 to 1296 |
| Stitching errors | Fragments are translated alone, then glued. Seen in seg 1 ("tốt. công việc"), 2, 9, 11, 12. | 109, 281, 886, 1140, 1296 |
| 'PMs -> PM' false "proper name missing" | `_names()` treats `PMs` as a name; Vietnamese has no plural -s. | 1538 |
| 0 of 70 cache hits | See below | 70 `memory_lookup`, all `hit:false` |

### Why 0/70 hits (expected)
Exact keys are the full normalized EN plus context. In this 87 s session no sentence repeated, so a first-seen key cannot hit. Most lookups were on mid-sentence fragments and drafts, whose text changes every ASR pass, so they are new keys by design. Preloaded and template tiers are only tried for whole sentences; none of the 15 finals matched a preloaded phrase or template. 0/70 is expected for non-repeating speech. Cache value shows only on repeated phrases (benchmark Phase 02B: 94.7% on repeated input). Not a bug.

## Changes

1. **One partial per text.** `worker_jobs.py`: `token` only keeps first-token bookkeeping. The caption is emitted once at done. `speculative_worker.py`: `token` removed, one draft after the result.
2. **Stable caption kept.** `Segment.shown_vi` records the last VI text emitted. A fragment or draft partial with the same visible text is not emitted. A draft is composed as `done prefix VI + draft`, skipped while a prefix fragment still translates, skipped if `seg.revision != job.revision`. `SpeculativeJob.seg` added. `translation_revision` resets `shown_vi`.
3. **Seg 12.** Cause is the model dropping a sentence when two sentences and a cut clause go in one request, and the cut at a comma. Not in my files. For LC (`asr/segmentation.py`): `fragment_candidate` commits a stable prefix ending in a comma or open clause ("if you scroll down,"). With the new final path this prefix is only a preview, so it no longer breaks the final. Cutting previews at sentence ends would make previews clean. The quality gate still marks a final incomplete if EnViT5 drops a sentence from the full text; this is the remaining risk (see Limitations).
4. **PMs.** `memory/quality.py`: `_stem()` checks `^[A-Z]{2,}s$` words by their stem (PMs -> PM, GBs -> GB). Real names are unchanged; a dropped `PM`, or a dropped `Kenny`, still fails.
5. **Simple final** (`asr/final_path.py`):
   - (a) lookup: `execute_fragment_job` does the exact lookup first, plus preloaded/template because the fragment is the whole sentence (`whole=True`).
   - (b) miss: one EnViT5 call on the full final EN.
   - (c) `maybe_finalize` runs `check_quality` and commits `full` only if source is covered, same generation, not stopped (unchanged fences).
   - (d) speculative results stay drafts and are never committed (unchanged).
   - (e) a fragment is reused only if `frag.english == current` exactly. Otherwise earlier fragments are cancelled (`frag.cancel`, stale results dropped) and one new fragment with the whole text is queued.
   - (f) After the change the final path always holds exactly one fragment, so `stitch()` and `reconcile` never run in production. I did not delete `reconcile.py`, `reconcile_job.py`, `reconcile_stitch.py`, `check_should_reconcile`, `low_jobs`: ~10 tests use them, and deleting is a separate step. **Proposal:** delete them next. Fragment translation of mid-sentence prefixes adds no value now (EnViT5 request 0.17 to 0.22 s in the log, events 1229, 1291), so also stop `scheduler.enqueue` from `segmentation.py` (LC), keep drafts for the live caption.
6. **Job events.** New `translation/job_ids.py`: `job_ids()` (`job_id`, `job_kind`, `segment_id`, `job_revision`) and `source_en()` (key `en`). Added to fragment `dequeued`, `translate_request_start`, `translation_done`, the fragment partial, and to speculative traces and drafts. Session id is added by the emitter already (top-level `session`). Privacy: `en` is in `TRANSCRIPT_KEYS` of `SessionLogger` (8975ee4), so it is removed unless `include_transcripts` is on; `text_hash` always stays. Without a logger the field exists only in the in-memory event. Replay benchmarks (not mine) write all event fields to `benchmarks/out/` (git-ignored).

## Files
`asr/final_path.py`, `memory/quality.py`, `translation/{models,scheduler,speculative_worker,worker_jobs,job_ids}.py`, `tests/test_phase062_correctness.py` (new, 8 tests), `tests/test_phase021_final_core.py` (one test updated to the new behavior).
No change needed in `gui/state/captions.py`: it already rejects a same-revision draft over stable text; the fix is at the source.

## Tests that fail on old code
Old code via `git stash` of `mac_live_translator/`: 7 of 8 new tests failed (one-partial, unchanged text, suffix draft, draft ids, one full final, fragment ids, PMs). `test_exact_existing_fragment_is_reused` passes on both (guards behavior).

## Commands and results
- `uv run --locked python -m pytest -q` on 26 targeted test files (final, lifecycle, memory, guards, session logger, captions, envit5): 287 passed.
- `uv run --locked python -m pytest -q tests/test_phase062_correctness.py tests/test_phase021_final_core.py tests/test_lifecycle_jobs.py tests/test_phase04_int_jobs.py tests/test_phase06_lifecycle.py tests/test_memory_jobs.py`: 62 passed.
- `python -m compileall -q mac_live_translator tests`: exit 0. `git diff --check`: exit 0. No file over 200 lines.
- Full suite, replay and hardware: NOT RUN (targeted only by instruction).

## Limitations
- The new final sends the whole sentence to EnViT5. A long two-sentence final may still lose a sentence (as in seg 12); the gate then shows it as incomplete, as before. Per-sentence split on gate failure is a possible follow-up, not done.
- Draft status vs stable status: when the stable text equals the visible draft, no event follows, so the caption stays marked draft until the final. Final always arrives.
- A fragment cancelled by the final may finish its CT2 call (not interruptible); the final job waits up to about 0.2 s.
- Not verified on replay or real audio.

## Rollback
`git revert` the commit. No data, settings or caches touched.
