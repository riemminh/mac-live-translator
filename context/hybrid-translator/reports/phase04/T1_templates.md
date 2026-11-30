# P04-T1 Templates engine: DONE

Commit: d93bd81 (branch refactor/hybrid-translator, not pushed). Template set version 1.0.0.

## API
- `match_template(text: str, context: str = "", domains: frozenset[str] | None = None, path: Path = DEFAULT_FILE) -> TemplateMatch | None`
- `TemplateMatch(vi, template_id, template_set_version, slots: dict[str, Slot], domain, polarity)`
- `Slot(kind, text, value, vi, start, end)`: exact source span, canonical typed value, Vietnamese rendering.
- `load_templates(path) -> (version, buckets)`; `TemplateDataError` for malformed data. All in `mac_live_translator.templates`.
- `domains=None` means all enabled; `context` is ignored (templates are context-independent). T3: put `template_set_version` in the cache key.

## Templates (23)
| id | domain | polarity | EN | VI |
|---|---|---|---|---|
| meeting_start | workplace | affirmative | The meeting starts at {time}. | Cuộc họp bắt đầu lúc {time}. |
| meeting_start_neg | workplace | negative | The meeting doesn't start at {time}. | Cuộc họp không bắt đầu lúc {time}. |
| meeting_start_q | workplace | question | Does the meeting start at {time}? | Cuộc họp có bắt đầu lúc {time} không? |
| meeting_end | workplace | affirmative | The meeting ends at {time}. | Cuộc họp kết thúc lúc {time}. |
| deadline | workplace | affirmative | The deadline is {date}. | Hạn chót là {date}. |
| deadline_neg | workplace | negative | The deadline is not {date}. | Hạn chót không phải là {date}. |
| deadline_q | workplace | question | Is the deadline {date}? | Hạn chót là {date} phải không? |
| need | workplace | affirmative | We need {number} {unit}. | Chúng ta cần {number} {unit}. |
| need_neg | workplace | negative | We don't need {number} {unit}. | Chúng ta không cần {number} {unit}. |
| need_q | workplace | question | Do we need {number} {unit}? | Chúng ta có cần {number} {unit} không? |
| take | workplace | affirmative | It will take {number} {duration_unit}. | Sẽ mất {number} {duration_unit}. |
| take_neg | workplace | negative | It will not take {number} {duration_unit}. | Sẽ không mất {number} {duration_unit}. |
| take_q | workplace | question | Will it take {number} {duration_unit}? | Sẽ mất {number} {duration_unit} phải không? |
| build_takes | software | affirmative | The build takes {number} {duration_unit}. | Bản build mất {number} {duration_unit}. |
| file_size | software | affirmative | The file is {number} {data_unit}. | Tệp có dung lượng {number} {data_unit}. |
| release_date | software | affirmative | The release date is {date}. | Ngày phát hành là {date}. |
| percent_done | software | affirmative | We are {number} percent done. | Chúng ta đã hoàn thành {number} phần trăm. |
| percent_sign_done | software | affirmative | We are {number}% done. | Chúng ta đã hoàn thành {number}%. |
| available | interview | affirmative | I am available on {date}. | Tôi rảnh vào {date}. |
| available_neg | interview | negative | I am not available on {date}. | Tôi không rảnh vào {date}. |
| store_opens | daily | affirmative | The store opens at {time}. | Cửa hàng mở cửa lúc {time}. |
| store_closes | daily | affirmative | The store closes at {time}. | Cửa hàng đóng cửa lúc {time}. |
| it_is_time | daily | affirmative | It is {time}. | Bây giờ là {time}. |

Slot types: number, time, date, duration_unit, data_unit, unit (duration | data | kg/km/ms).

## Decisions (safest choice)
- Time and date are copied verbatim into VI ("3 PM UTC", "March 5th"). The memory quality gate cannot verify "ngày 5 tháng 3" against "March 5" (digit order mismatch) and VI weekday names ("thứ Hai", "thứ Sáu") count as numbers. Verbatim cannot change meaning.
- Numbers: digits, 1-2 decimals ("3.5" kept verbatim), words zero..ninety and "twenty-five" style. Rendered as digits.
- Final gate: `memory.quality.check_quality(norm, vi)`; a failure returns None.
- "we" is rendered "chúng ta" (inclusive). The text cannot tell inclusive from exclusive. Note for the reviewer.

## Rejected (return None)
Extra or missing words/tokens; wrong case or punctuation ("!" for ".", "?" vs "."); changed polarity (no curated "do not"/"never" form); changed subject (You/They/He); modality (must/can) and tense (took/takes vs will take); comma numbers ("1,000", "3,5"); "1.000"; leading zeros; more than 2 decimals; numbers out of range (percent 0-100, default 0-100000); "1 days"/"2 day"; unknown units (parsecs, bytes, "mb"); 3:30 / 10:00 without AM/PM; "3 Pm"; unknown timezone; numeric dates (03/04, 3/4); impossible dates (March 32, April 31, February 30); wrong ordinals ("March 1th"); lowercase month; "next Friday"; text over 200 chars; disabled domain; any gate failure.

## Gate-driven limits (found while testing)
- Year templates ("I have 5 years of experience", "years" in any duration slot) are always rejected: the gate reads VI "năm" as the number 5. Not shipped; falls back to LLM.
- Word numbers "one", and composed words (twenty..., eleven...) are rejected by the gate. "five" works. "five percent" is rejected ("trăm" in "phần trăm" switches the gate to digits-only); "5 percent" works.
- "có phải" triggers "modality added", so questions use "phải không".
- Not supported: currency ($, dollars), noon/midnight, relative dates, numeric dates, years in dates, thousands separators, a.m./p.m. with dots, weekday + date combos.

## Files
Code: templates/{__init__ 7, loader 102, matcher 64, model 32, slots 65, slots_time 47}.py. Data: templates/data/templates_v1.json, examples_v1.json (each template: 2 examples, 4-8 counter examples). Tests: tests/test_phase04_templates_{slots 66, match 124, data 103}.py.

## Commands
- `uv run --locked python -m pytest -q tests/test_phase04_templates_*.py` -> 140 passed (exit 0)
- `uv run --locked python -m compileall -q <AGENTS.md list>` -> exit 0
- `git diff --check` -> exit 0
No full suite, no benchmark, no inference.

## Tests
Slot roundtrip per type; punctuation; decimals; timezone; AM/PM distinct; ambiguous dates; 15 vs 50; negation; subject swap; extra token; tense; unknown unit; plural agreement; ranges; domain off; per-template self-test (2 examples + 3+ counters each); load-time validation (19 malformed cases); timing (<5 ms/call bound, a sanity check; observed 800 calls in well under 0.13 s total).
Naive regex check (`re.search`, `(.+)` slots, no parser, ignore case): 17 of 20 match tests fail (all but the basic domain/context/junk ones).

## Blockers
None. Risk: curated VI wording was checked only against the heuristic gate, not by a native reviewer.
