# Phase 06.2 C: ASR boundary tuning

Branch `refactor/hybrid-translator`, base ba2972c. Replay: `benchmarks/run_replay.py --passes 1 --memory off`, EnViT5 CT2 INT8 + Whisper small.en MLX, one process at a time. All numbers are **n=1 preliminary** unless marked n=2/n=3. Raw files: `benchmarks/out/replay_20261202_*.jsonl` (git-ignored). Metrics: `benchmarks/phase062_metrics.py` (times in s; "voiced end" = last voiced block of the segment).

## Limits of the fixture
`meeting_01.wav` is one TTS voice (Samantha), clean, 8 sentences, 1.2 s silence between sentences. Every cut is natural, no short answer, no continuous speech. The live log shows the opposite: 5 of 15 segments ended at the 7 s cut (ids 2, 3, 9, 11, 12; audio 7.3 to 7.4 s), mid-sentence ("...whether", "...the charts,", "...how your stage."). So three **derived** stress fixtures were made from the same WAV by `benchmarks/phase062_pauses.py` (stretch or squeeze silences; no recorded audio): `pauses` (in-sentence gaps 0.45 s), `cont` (all gaps 0.3 s), `cont2` (words close together, sentence gaps 0.3 s), `cont3` (same, sentence gaps 0.45 s, a realistic breath). Whisper text on stress fixtures is noisy: treat as direction, not proof. Experiments are cumulative (each on top of the kept ones), not each against the original baseline.

## Experiments

### Latency (standard fixture)
| Step | first VI P50 (onset) | voiced end to final VI P50 / max | Whisper decodes (n) | decode ms mean | decode busy s |
|---|---|---|---|---|---|
| Baseline (0.75 / 0.7 / 0.55 / 0.85) | 2.07 | 1.05 / 1.56 | 30 | 242 | 7.25 |
| (a) decode interval 0.75 to 0.5 (n=2) | 1.71, 1.65 | 0.94 / 1.27, 0.92 / 1.18 | 38, 39 | 200, 184 | 7.6, 7.2 |
| (b) min initial audio 0.7 to 0.5 (on a, n=2) | 1.51, 1.46 | 0.98 / 1.35, 0.92 / 1.20 | 38, 39 | 207, 184 | 7.9, 7.2 |
| (c) punct silence 0.55 to 0.35 (on a+b, n=2) | 1.46, 1.57 | 0.73, 0.72 / 1.19 | 39, 38 | 185, 200 | 7.2, 7.6 |
| (d) normal silence 0.85 to 0.6 (on a+b) | 1.47 | 0.95 / 1.00 | 39 | 185 | 7.2 |
| Final candidate a+b+long-segment pause (n=3) | 1.52, 1.50, 1.55 | 0.94, 0.95, 0.95 / 1.2 to 1.3 | 38 | 197 to 208 | 7.5 to 7.9 |

### Quality
| Step | Result | Verdict |
|---|---|---|
| (a) | 8 segments, 86 of 86 words, text identical, 0 forced | KEEP. First caption 0.4 s earlier, final 0.1 s earlier. Cost: 8 more Whisper decodes (+27%). Decode ms did not rise (CPU busy 7.2 to 7.9 s over 35 s, about 22%). |
| (b) | Same text, 86 of 86 | KEEP, marginal: draft only, 0.2 s; final unchanged. Short answers: a decode still needs 0.45 s of audio, so "Yes." is not lost (test). |
| (c) | Standard fixture clean and final 0.2 s earlier. On `pauses` fixture (0.45 s in-sentence gaps): 13 segments instead of 8, text broken ("the first / task is to ... last / tweet.", "F— Do that."). | REVERT. Latency gain real, but it splits sentences at normal pauses. |
| (d) | No change on standard fixture (every sentence ends in ".", so 0.85 never applies). On `pauses`: 1 forced cut, no gain. | REVERT. No measurable gain here, only risk. |

## Forced 7 s cut (item 3)
Log: 5 of 15 finals end at 7.3 to 7.4 s, each in the middle of a sentence. Replay of `cont3` (0.45 s breaths), same code, before and after:

| | forced cuts | segments | words (ref 86) | text |
|---|---|---|---|---|
| Before (a+b) | 4 of 4 | 4 | 92 | invented words ("make sure that the", "with you"), "the team" split from its sentence |
| After | 0 | 5 | 86 | each segment ends at a sentence end |
| `cont2` (before / after) | 3 / 2 | 4 / 4 | 83 / 86 | 3 words lost before ("I think", "fix") |
| `cont` (0.3 s gaps, extreme) | 3 / 2 | 5 / 6 | 87 / 89 | some mid-sentence cuts and Whisper tail words remain; end-to-final max 7.2 to 1.2 s |

Fix (`silence_needed` in `asr/segmentation.py`): once a segment has 4 s of audio, 0.3 s of silence ends it (was 0.55 or 0.85). The 7 s hard cut stays as the last resort. Short pauses before 4 s are unchanged, so "Yes." and sentence starts are not cut. Limit: a speaker who breathes less than 0.3 s still hits 7 s; a mid-sentence breath after 4 s now splits the sentence at that breath (cleaner than a mid-word cut, but still two translations). The 4.0 s and 0.3 s values were tried once more with 3.0 s on `cont`/`cont2`: no gain (forced 3 of 4 on `cont2`), so 4.0 was kept.

**Comma fragments (LA note): not done.** `fragment_candidate` only looks for a boundary at word 8. Dropping a trailing comma would leave fewer than 8 words, so that sentence would never get a fragment and rely on drafts. Since 06.2 A the final is one whole-sentence translation, so a comma preview does no harm. Proposal from LA to stop queueing fragments from `segmentation.py` is a better fix (not mine, translation side).

## `boundary` field
Per conductor update (LB values): `english_final` and the `speech_end` trace carry `boundary`: `"natural"` (silence ended the segment) or `"forced_max_len"` (7 s cut). `handle_final` in `asr/final_path.py` got an optional `boundary` argument (one-line edit outside my files). `forced_overflow` and `forced_stop` are NOT emitted: an audio overflow cancels the segment without any `english_final`, and the worker has no stop flush, so no code path knows them.

## Result
| Parameter | Decision | Commit |
|---|---|---|
| decode interval 0.75 to 0.5 s | KEPT | b1be0eb (also adds `benchmarks/phase062_metrics.py`) |
| min initial audio 0.7 to 0.5 s | KEPT | 36c3f2d |
| punct silence 0.55 to 0.35 s | REVERTED | none |
| normal silence 0.85 to 0.6 s | REVERTED | none |
| long segment: 0.3 s pause after 4 s; `boundary` label | KEPT | f9459dc |

## Files
`mac_live_translator/asr/segmentation.py` (192 lines), `tests/test_phase062_segmentation.py` (4 tests; fail on old code: no `silence_needed`, no boundary label, no 0.3 s end), `benchmarks/phase062_metrics.py`, `benchmarks/phase062_pauses.py`.

## Commands and results
- `uv run --locked python -m pytest -q tests/test_phase062_segmentation.py tests/test_phase06_*.py tests/test_phase05_fences_emit.py tests/test_phase021_wiring.py tests/test_phase061_runtime.py`: 62 passed.
- `compileall -q mac_live_translator benchmarks tests`: exit 0. `git diff --check`: exit 0. Full suite: NOT RUN (targeted by instruction).
- Replay on real hardware: this Mac, M-series, one run at a time. Real meeting audio: NOT RUN (no recording allowed); stress fixtures are TTS derived.

## Limitations
n=1 or 2 for most rows; only the final candidate has n=3 and only on the easy fixture. Differences under about 0.1 s are within run noise (baseline spread unmeasured, n=1). Quality on stress fixtures depends on Whisper hallucination at cut edges. Translation quality was not scored here, only the English segment text.

## Rollback
`git revert f9459dc 36c3f2d b1be0eb`. No settings, data or caches touched.
