# P05-FA Templates: number consistency + date/time localization

Status: item 1 DONE, item 2 DONE. Branch refactor/hybrid-translator, not pushed. template_set_version 1.0.0 -> **1.1.0**.

## 1. One number-token definition: `memory/numtokens.py` (new, 72 lines)
Imported by `templates/slots.py` (parser) and `memory/quality_num.py` (guard). Holds INT/DEC regexes, MAX_DIGITS, WORD_VALUES, `en_values`, `vi_values`.
- EN tokens in text order: digit groups verbatim (`3.5`, `1,000`, `1.000`, `2024`); ordinals/percent/range are just their digit groups (`3rd`->[3], `50%`->[50], `3-5`->[3,5]); words two..ninety-nine (any case in the guard); `Month D` -> [D, month].
- `zero` and `one` are NOT number words in either place (`one` is mostly a pronoun). Parser returns None for "one day"; guard ignores "one". Before, the parser accepted "one" and the guard rejected its output.
- Years (2024) and word numbers (twelve, twenty-five) are supported in BOTH. Before, "twenty", "twelve" were rejected by the guard.
- VI side: digits, hai..mười. "năm" after a number or next to mỗi/hàng/... is "year", not 5 ("5 năm"). Any word after "thứ" is a weekday. "phần trăm" is percent. This makes year durations ("3 years" -> "3 năm") and "five percent" work.
- Parser accepts a strict subset (plain ints up to 9 digits, 1-2 decimals, lowercase words, hyphen compounds). Guard still rejects any VI whose tokens differ in value or order.
- `quality_num.py`: `hundred/thousand/...` and VI `mươi/trăm/...` still switch to digits-only compare. Removed twelve..ninety from that list (now exact).

Parser-rejected, guard reads (documented in `tests/test_phase05_templates_numbers.py`): `1,000`, `1.000`, `3,5` (separator ambiguity), `3rd` (ordinal), `50%` (sign belongs to template text), `3-5` (range), `Twenty` (case), `twenty five` (needs hyphen), `007`, `3.555`.

## 2. Date/time localization: `memory/timeloc.py` (new, 42 lines), used by `templates/slots_time.py`
| Source | Vietnamese |
|---|---|
| 12 AM | 12 giờ đêm |
| 1-11 AM | H giờ sáng |
| 12 PM | 12 giờ trưa |
| 1-5 PM | H giờ chiều |
| 6-11 PM | H giờ tối |
| H:MM AM/PM (any case) | H giờ MM period (`4:30 PM` -> `4 giờ 30 chiều`, `4:00 PM` -> `4 giờ 00 chiều`, keeps the source "00") |
| 24h `15:00`, `00:30` | unchanged |
| timezone (EST, UTC, GMT+7) | verbatim, after the period word |
| March 5 / March 5th | ngày 5 tháng 3 |
| Monday..Saturday | thứ Hai, thứ Ba, thứ Tư, thứ Năm, thứ Sáu, thứ Bảy |
| Sunday | Chủ nhật |
| Friday, March 5th | thứ Sáu, ngày 5 tháng 3 |
Still None (LLM): no AM/PM and not 24h, numeric dates, years in dates, "Friday March 5" (no comma), unknown weekday, impossible dates.

Guard changes: new `memory/quality_time.py` (37 lines): AM/PM period word must equal the one from the table (or the English "3 PM" must be kept); weekdays likewise. `quality.py`: runs it; `_names` no longer demands the English month/weekday name. Wrong output rejected: 3 AM as chiều, 7 PM as chiều, 12 PM as đêm, dropped AM/PM, hour/minute swap, day/month swap (`ngày 3 tháng 5` for March 5), wrong weekday.
Data: `templates_v1.json` version 1.1.0; template VI strings unchanged (slot text changed); `examples_v1.json` examples regenerated from the matcher and checked by eye; `loader.py` date slot regex allows a comma.
Version bump: `namespace_policy("1.0.0", None) != namespace_policy("1.1.0", None)` (tested), so old-namespace cache entries are unreachable.

## Files
New: memory/numtokens.py 72, memory/timeloc.py 42, memory/quality_time.py 37, tests/test_phase05_templates_numbers.py 68, tests/test_phase05_templates_time.py 88. Changed: memory/quality.py, memory/quality_num.py, templates/{slots,slots_time,loader}.py, templates/data/{templates,examples}_v1.json, tests/test_phase04_templates_{slots,match}.py (expected VI and years/"five percent" now supported, "one"/"zero" rejected), tests/test_phase04_int_chain.py (one line, not in my list: asserts localized "3 giờ sáng"). All py files <= 200 lines.

## Commands
- `uv run --locked python -m pytest -q tests/test_phase04_templates_*.py tests/test_phase05_templates_*.py tests/test_phase021_cache_quality.py tests/test_memory_*.py tests/test_phase04_int_*.py` -> 411 passed, exit 0.
- compileall (AGENTS.md list) exit 0; `git diff --check` exit 0. No full suite, no benchmark, no inference.
- Before the change: 40 old tests failed once VI became localized (expected output changed); the two new phase05 files fail at collection on HEAD (numtokens/timeloc do not exist), so they were not run behaviourally on old code.

## Limits
- Localized VI wording is not native-reviewed. "Ngày phát hành là ngày 5 tháng 3" repeats "ngày".
- Guard period/weekday check only compares words it knows; a model that writes "sáng nay" next to an English "3 PM" is rejected (conservative).
- Month names without a day number are not read as numbers; `May` only counts when followed by a day.
- Guard EN word numbers now include 2..99 in free text: cached model output that dropped or changed them is rejected (fewer cache hits, safer).
- Composed words (hundred, thousand, mươi, trăm) are still digits-only compare.

## Blockers
None.
