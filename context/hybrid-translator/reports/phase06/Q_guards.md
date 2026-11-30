# P6-Q: quality guards and stitching

## Changes
- `memory/quality_artifact.py` (new): rejects `-->`/`->`/`→`/`**` markers not in the source, repeated words or 2-3 word phrases ("hoàn thành hoàn thành", unless the source repeats or "từ từ"/"dần dần"), 4 English words with a function word left verbatim (leaked lead-in), and fewer Vietnamese sentences than English ones (sentences of 3+ words, 2+ sentences).
- `memory/quality_time.py`: timezone (PST, UTC, GMT+7, ...) must stay; "3:30" must not gain sáng/chiều/tối/PM ("period invented") unless the source has a day part.
- `memory/quality.py`: wires the artifact rule; name check now matches whole words (John is not Johnny) and skips sentence-initial words ("Yes. Thanks.") and English/Mr/Dr.
- `translation/reconcile.py`: a final from the llm tier goes through `check_quality`. A failure emits `translation_incomplete` (with `reason`), flags `vietnamese_final.incomplete=true` (GUI already treats this as never a success) and is not committed. Session and persistent writes also run `check_quality` inside `TranslationMemory.commit`, so invalid output reaches no cache.
- `translation/reconcile_stitch.py` (new): fragment join drops a 1-4 word doubled boundary and lowers the capital of a continuation after an unfinished clause ("cập nhật Vui lòng" -> "cập nhật vui lòng"). Fragment translation is untouched. Stitched finals still never enter the full cache (existing rule).
- Short answers (Yes/No/Okay/Sure) pass: regression tests.

## Tests (real)
- `uv run --locked python -m pytest -q tests/test_phase06_guards.py` -> 27 passed.
- Full `uv run --locked python -m pytest -q` -> 778 passed (run once, no regression in phase 04/05 data checks).
- Adversarial pairs: name dropped/changed, invented period, 15:30, "25 PM"->14:00, lost PST, lost negation, arrow, repeated words, leaked lead-in, dropped sentence, each paired with a faithful version.

## Limitations
- Heuristics; they never prove meaning. A pass can still be wrong.
- Rejects on doubt: legitimate merges of two English sentences into one Vietnamese sentence show as incomplete.
- Name rule skips sentence-initial words, so a name opening a later sentence is not checked. Capitalised common words mid-sentence (not in the tiny list) are rejected.
- "Dropped lead-in" is caught only when it removes a whole sentence, not when a clause is paraphrased away (Gemma "Let me summarize..." case).
- Stitching cannot repair a wrong fragment; it only flags via guards. Replay on audio NOT RUN (no inference).
