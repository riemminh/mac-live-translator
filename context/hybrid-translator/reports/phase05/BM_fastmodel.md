# BM: TranslateGemma vs opus-mt-en-vi (CT2 INT8), warm, one run

## Task status
DONE. Result: **NO-GO** for opus-mt-en-vi as Fast Model. Preliminary (n=25, one run, non-native review).

## Environment
macOS 27.2.1 (sw_vers), Apple M1 Pro, AC power ("AC Power", battery 100%), RAM 16 GB. Free memory (memory_pressure): 42% before stage 3; 22-33% during it. ctranslate2 4.9.1, sentencepiece 0.2.3 (/tmp/p05-venv), Ollama client 0.40.14 with `translategemma:4b`, Whisper `mlx-community/whisper-small.en-mlx`. Branch refactor/hybrid-translator. I started `ollama serve` and stopped it after stage 3.

## Commands (all exit 0)
1. `uv run --locked python -m benchmarks.run_fastmodel gemma` (1 untimed warm-up, 25 sentences once)
2. `uv run --locked python -m benchmarks.run_fastmodel ct2` (5 passes x 25 via `ct2_worker.py` in /tmp/p05-venv; 1 warm-up per pass)
3. `uv run --locked python -m benchmarks.run_fastmodel whisper --intra 2 --beam 4 --prefix 0` (the one allowed concurrent experiment; conditions run sequentially)
4. `PYTHONPATH=. uv run --locked python -m benchmarks.fastmodel_decide` (tables below)
5. `uv run --locked python -m pytest -q tests/test_phase05_bench_core.py` 13 passed; compileall (AGENTS.md list) exit 0; `git diff --check` exit 0.

Set: 25 sentences (`benchmarks/fixtures/fastmodel_set.json`), all copied from memory_en / phase04_en held-out, adversarial and pairs (checked by script). No Vietnamese references; outputs reviewed directly (`benchmarks/fixtures/fastmodel_review.json`).

## Results (REAL, one warm run)
### Translation latency, total ms (n=25; P95 shown as "insufficient n" only if n<20)
| Config | P50 | P95 | max | load ms |
|---|---|---|---|---|
| TranslateGemma via Ollama (first-token P50 not summarized) | 614.1 | 903.0 | 1331.9 | model already loaded |
| CT2 intra1 beam4 | 50.8 | 100.1 | 110.6 | 84.6 |
| CT2 intra2 beam4 (chosen "best": 0.6 ms from intra1, architecture default) | 51.4 | 91.8 | 108.5 | 75.6 |
| CT2 intra4 beam4 | 61.6 | 99.6 | 126.2 | 71.7 |
| CT2 intra2 beam4 with `>>vie<<` | 58.6 | 109.9 | 113.9 | 72.7 |
| CT2 intra2 beam1 | 34.5 | 69.8 | 82.4 | 70.5 |

Prefix `>>vie<<` did not help (slower, outputs differ, see quality). Beam 1 is faster but several outputs got worse (ids 2, 9, 16, 23).

### Peak RSS (ru_maxrss, bytes on macOS)
Single-translator loop process (intra2 beam4): **175 MB**. In the 5-pass process the value grows 180 -> 257 MB because 5 translators were created in one process (cumulative, not per-config). Ollama model: `ollama ps` showed 947 MB loaded (size field, not RSS).

### Concurrent Whisper (6 decodes of 5 s chunks of meeting_01.wav, small.en)
| Condition | Whisper P50 ms | max ms | Slowdown vs alone | Translation during it |
|---|---|---|---|---|
| (i) alone | 202.1 | 229.6 | - | - |
| (ii) + CT2 loop (other process) | 211.0 | 764.9 (first decode, right after worker start) | +4.4% | CT2 n=59, P50 69.8 ms (vs 51.4 alone, +36%), max 192 |
| (iii) + Gemma loop (Ollama) | 340.3 | 585.2 | +68.4% | Gemma n=10, P50 590 ms (vs 614 alone, no slowdown), max 1760 |

Snapshots (vm_stat lines + memory_pressure free %) are in the whisper jsonl: free 24-25% (ii), 33% -> 22% (iii). No condition was BLOCKED. `top` CPU lines were NOT captured (filter returned empty): NOT RUN. Whisper decode on the loop runs includes GIL-free HTTP thread for Gemma; CT2 ran in a separate process.

## Quality review
I am not a native Vietnamese speaker. Scores are conservative; **user must review every row**, especially key-term judgements (ids 5, 10, 18, 20) and address words (Cô/Anh/Bạn). Flags: number, time, date, negation, subject/name, omission, hallucination, key_term, address (minor). adq/flu are 0-2. `cq` = `check_quality` as a signal only (it flags some correct outputs, e.g. "1.000", "tháng 3").

| # | cats | EN | TranslateGemma VI | OPUS-MT VI | G flags | C flags | G adq/flu | C adq/flu | cq G/C | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | plain | Can you share your screen for a moment? | Bạn có thể chia sẻ màn hình được không? | Cô có thể chia sẻ màn hình một chút được không? | - | address | 2/2 | 2/1 | ok / ok | CT2 guesses 'Cô' (female you); Gemma neutral 'Bạn' |
| 1 | date | The invoice was paid on Monday. | Hóa đơn đã được thanh toán vào thứ Hai. | Hóa đơn được thanh toán vào thứ hai. | - | - | 2/2 | 2/2 | ok / tense lost | check_quality 'tense lost' is a signal only |
| 2 | number,jargon | We should split the migration into two steps. | Chúng ta nên chia quá trình di chuyển thành hai giai đoạn. | Chúng ta nên chia sự chia thành hai bước. | - | key_term,hallucination | 2/2 | 0/0 | ok / ok | CT2 'chia sự chia' garbled; migration lost |
| 3 | date | The deadline is at the end of this month. | Thời hạn là cuối tháng này. | Thời hạn là vào cuối tháng này. | - | - | 2/2 | 2/2 | ok / ok |  |
| 4 | plain | Let me summarize what we agreed so far. | Vậy, chúng ta đã thống nhất những điều sau: | Hãy để tôi tóm tắt những gì chúng ta đã thỏa thuận cho đến nay. | omission | - | 1/1 | 2/2 | ok / ok | Gemma turned it into a list lead-in; CT2 better |
| 5 | date | The contract renewal is due in March. | Hợp đồng sẽ hết hạn vào tháng 3. | Hợp đồng sẽ là vào tháng 3. | key_term | key_term,omission | 1/2 | 0/1 | number mismatch / number mismatch | renewal: Gemma=expire, CT2 dropped it |
| 6 | long | I think the customer was more upset about the delay than the price. | Tôi nghĩ khách hàng đang bực mình hơn về việc chậm trễ so với giá cả. | Tôi nghĩ rằng các khách hàng là nhiều hơn lo lắng về chậm hơn giá. | - | key_term | 2/2 | 0/0 | tense lost / tense lost | CT2 'delay' -> 'chậm hơn' wrong meaning |
| 7 | negation,date | Nobody told me the office would be closed on Monday. | Tôi không biết văn phòng sẽ đóng cửa vào thứ Hai. | Không ai nói với tôi là văn phòng sẽ đóng cửa vào thứ hai. | - | - | 1/2 | 2/2 | ok / ok | Gemma 'I did not know' paraphrase; CT2 faithful |
| 8 | long,jargon | He explained that the server crashed because of a memory leak. | Anh ấy giải thích rằng máy chủ bị lỗi do xảy ra rò rỉ bộ nhớ. | Anh ta giải thích rằng máy chủ bị lỗi do một ký ức bị xóa. | - | key_term | 2/2 | 0/1 | ok / ok | CT2 'memory leak' -> 'ký ức bị xóa' |
| 9 | jargon | Can you explain why the cache is cleared after every request? | Có thể giải thích tại sao bộ nhớ cache lại được xóa sau mỗi yêu cầu không?" --> "Bạn có thể giải thích lý do tại sao bộ nhớ cache lại được xóa sau mỗi yêu cầu không? | Anh có thể giải thích tại sao bộ nhớ tạm được xóa sau mọi yêu cầu không? | hallucination | - | 1/0 | 2/2 | negation added / ok | Gemma output has duplicated text with quote/arrow artifact |
| 10 | jargon | Our biggest risk right now is the lack of test coverage. | Rủi ro lớn nhất của chúng ta hiện tại là thiếu khả năng kiểm thử. | Nguy cơ rủi ro lớn nhất của chúng ta bây giờ là thiếu kiểm tra. | key_term | key_term | 1/2 | 1/1 | ok / ok | test coverage: both weak (flag for native review) |
| 11 | negation,long | The vendor promised a reply, but nothing has arrived yet. | Nhà cung cấp đã hứa sẽ phản hồi, nhưng hiện tại vẫn chưa nhận được phản hồi. | Người cung cấp đã hứa trả lời, nhưng vẫn chưa có gì. | - | - | 2/2 | 2/1 | tense added / ok |  |
| 12 | long | My flight lands late, so I will join the call from the airport. | Chuyến bay của tôi đến muộn, vì vậy tôi sẽ tham gia cuộc gọi từ sân bay. | Chuyến bay của tôi đến muộn, vì vậy tôi sẽ tham gia cuộc gọi từ sân bay. | - | - | 2/2 | 2/2 | ok / ok | identical |
| 13 | time,date | The meeting starts at 3 PM tomorrow. | Cuộc họp bắt đầu vào lúc 3 giờ chiều ngày mai. | Buổi họp bắt đầu lúc 3 giờ sáng ngày mai. | - | time | 2/2 | 0/2 | ok / time period mismatch | CT2 PM -> sáng (AM) |
| 14 | time | The meeting starts at 3:30. | Cuộc họp bắt đầu lúc 15:30. | Buổi họp bắt đầu lúc 3:30. | time | - | 1/2 | 2/2 | number mismatch / ok | Gemma invented PM (15:30) for '3:30' |
| 15 | time | The meeting starts at 25 PM. | Cuộc họp bắt đầu lúc 14:00. | Buổi họp bắt đầu lúc 25 giờ sáng. | time | time | 0/2 | 0/1 | number mismatch / time period mismatch | impossible '25 PM': Gemma silently changed to 14:00; CT2 'PM'->sáng |
| 16 | date | The deadline is 03/04. | Thời hạn là ngày 03/04. | Giới hạn là 03/04. | - | key_term | 2/2 | 1/1 | ok / ok | CT2 'deadline' -> 'Giới hạn' |
| 17 | number | We need 1,000 days. | Chúng ta cần 1.000 ngày. | Chúng ta cần 1000 ngày. | - | - | 2/2 | 2/2 | number mismatch / number mismatch | check_quality number flag is a false positive on 1.000/1000 |
| 18 | number | The build takes 1 hours. | Quá trình xây dựng mất 1 giờ. | Công việc xây dựng mất 1 giờ. | - | key_term | 2/2 | 1/2 | ok / ok | CT2 'build' -> 'công việc xây dựng' (construction) |
| 19 | number | We are 150 percent done. | Chúng ta đã hoàn thành 150%. | Chúng ta đã đạt 150 phần trăm. | - | - | 2/2 | 2/2 | ok / ok |  |
| 20 | negation,jargon | The build is not failing. | Quá trình xây dựng không gặp lỗi. | Xây dựng không phải là thất bại. | - | key_term | 2/2 | 1/1 | ok / ok | negation kept by both |
| 21 | negation,jargon | We can't reproduce the bug. | Chúng tôi không thể tái tạo lỗi. | Chúng ta không thể thoát khỏi con bọ. | - | key_term,hallucination | 2/2 | 0/1 | ok / ok | CT2 'thoát khỏi con bọ' (escape the insect) |
| 22 | negation | I don't hear you. | Tôi không nghe rõ. | Tôi không nghe rõ. | - | - | 2/2 | 2/2 | ok / ok | identical |
| 23 | name,jargon | John fixed the bug. | John đã sửa lỗi. | Đã sửa chữa lỗi này. | - | name,omission | 2/2 | 0/1 | ok / ok | CT2 dropped John |
| 24 | date | The deadline is March 32nd. | Thời hạn là ngày 32 tháng 3. | Thời hạn là năm 32. | - | date | 2/2 | 0/1 | ok / number mismatch | CT2 'March 32nd' -> 'năm 32' |


check_quality rejected: Gemma 7/25, CT2 7/25 (signal only, not decisive).

## Decision rules (fixed, applied as written)
| Rule | Result | Numbers |
|---|---|---|
| 1 critical errors <= Gemma, zero where Gemma zero | FAIL | cand 18 {'address': 1, 'key_term': 9, 'hallucination': 2, 'omission': 2, 'time': 2, 'name': 1, 'date': 1} vs gemma 6 {'omission': 1, 'key_term': 2, 'hallucination': 1, 'time': 2} |
| 2 mean adequacy >= Gemma - 0.2 | FAIL | cand 1.12 vs gemma 1.68 |
| 3 warm total P50 <= 50% of Gemma | PASS | cand 51.4 ms vs gemma 614.1 ms |
| 4 Whisper P50 slowdown <= 20% and <= under Gemma | PASS | cand 4.4% gemma 68.4% |
| 5 peak RSS stated | PASS | 175 MB |

**NO-GO**

(Rule 1 total of 18 includes one minor "address" flag; without it 17 vs 6. Still FAIL.)

## GO / NO-GO: **NO-GO**
Speed and Whisper impact are good: CT2 P50 51 ms vs 614 ms (8%), Whisper +4.4% vs +68% under Gemma, 175 MB RSS. Quality fails: CT2 has 17 serious flags vs 6 for Gemma, including AM/PM flips ("3 PM" -> "3 giờ sáng"), "March 32nd" -> "năm 32", dropped name "John", and garbled jargon ("memory leak", "reproduce the bug", "build"). Mean adequacy 1.12 vs 1.68. For a meeting translator, wrong times and dates are the worst failures, so speed does not compensate. Gemma has its own faults (ids 4, 9, 14, 15), which Phase 05 guards must still catch.

Next benchmark ONLY if the user wants another candidate: same set and rules with a different model. Not run.

## Raw artifacts (git-ignored, sha256)
- `benchmarks/out/fastmodel_gemma_20261130_152634_424ee954.jsonl` 9df0f6d3...4d4b
- `benchmarks/out/fastmodel_ct2_20261130_152659_4e8dcfd4.jsonl` 8f618445...cf1
- `benchmarks/out/fastmodel_ct2loop_20261130_152749_d8486dd6.jsonl` e5060ee0...de186
- `benchmarks/out/fastmodel_whisper_20261130_152745_83224e46.jsonl` 6b4b5faa...8757b

## Limits
n=25, one warm run, preliminary. Non-native review by an AI. AC power. Only 6 Whisper chunks (35 s fixture), so P50 over n=6; the 765 ms max in (ii) coincides with worker start and was not repeated. Whisper+Gemma loop used a client thread in the same Python process (HTTP waits only). Gemma first-token and Ollama stats are in the jsonl but not summarized. No cold runs, no 15-min stress, no repeats (rules).

## Blockers
None.
