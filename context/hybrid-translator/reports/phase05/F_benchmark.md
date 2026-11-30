# P6F-B: envit5 (CT2 INT8) and AnViMt (ONNX) vs TranslateGemma, warm, one run

## Task status
DONE. Preliminary (n=25, one warm run, AI non-native review). No production code, `pyproject.toml` or `uv.lock` changed.

**Verdicts by the Phase 05 pre-set rules (applied as written):**
- envit5 CT2 INT8: **GO-by-rules** (all 5 rules pass). Either beam. License OpenRAIL. Needs user review of the VI table before any integration.
- AnViMt ONNX: **GO-by-rules but license-blocked for products** (CC-BY-NC-4.0, non-commercial). One severe wrong-meaning error on a plain sentence (id 1).
- The rules say GO, but they do not catch every IT term miss. Both models still garble some IT terms (see Quality). Nothing is integrated.

## Safety and setup
- `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`. Nothing downloaded or installed. No `trust_remote_code`, no repo scripts, no pickle. Only `/tmp/f_envit5_ct2` (CT2) and `/tmp/f_anvimt_model` (ONNX) were loaded.
- sha256: `model.bin` (envit5) `aa117dc06b26f018f1ae8a89f99af4f369c0a26a6bac543f575bce0c62bd2f08`; `encoder_model.onnx` `591fdcb6a8cc64a04a56fd3657f6ae06761c950135af4bff9d4e0efb3f064212`; `decoder_model.onnx` `33850c6cb7264f3f8a112154c65eb962b48a0d28884cfee83a8db07e5d17ffdb`.
- Models: envit5 rev `840bc881`, AnViMt rev `5d2d5280` (see `F_provenance.md`). Mac M1 Pro 16 GB, branch `refactor/hybrid-translator`, base HEAD 16fb7f8. One inference process at a time. Ollama was NOT started: Gemma numbers are reused from Phase 05 (same 25 sentences, same config), artifact `fastmodel_gemma_20261130_152634_424ee954.jsonl`.

## Commands
```
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
F_PASSES=2:4,2:1 /tmp/f_envit5/bin/python benchmarks/f_envit5_worker.py passes /tmp/f_envit5_ct2 benchmarks/fixtures/fastmodel_set.json benchmarks/out/fastmodel_envit5_<ts>.jsonl
F_PASSES=2:1   /tmp/f_anvimt/bin/python benchmarks/f_anvimt_worker.py passes /tmp/f_anvimt_model benchmarks/fixtures/fastmodel_set.json benchmarks/out/fastmodel_anvimt_<ts>.jsonl
uv run --locked python -m benchmarks.f_whisper
```
Each pass: 1 untimed warm-up, then 25 sentences once, intra_threads 2 (same as the Phase 05 choice). Helpers added: `benchmarks/f_whisper.py`; `F_PASSES` env override in both worker files (3 lines each). No new test (benchmark glue). Full suite not run (as instructed).

## Latency and memory (REAL, n=25 each)
| Config | P50 ms | P95 ms | max ms | Peak RSS | vs Gemma P50 |
|---|---|---|---|---|---|
| TranslateGemma via Ollama (P05, reused) | 614.1 | 903.0 | 1331.9 | Ollama model 947 MB (size field) | 100% |
| envit5 CT2 INT8, beam 4 | 175.5 | 276.6 | 285.0 | 407 MB | 28.6% |
| envit5 CT2 INT8, beam 1 | 124.9 | 192.9 | 205.9 | see note | 20.3% |
| AnViMt ONNX, greedy | 94.1 | 159.9 | 168.2 | 569 MB | 15.3% |

RSS note: `ru_maxrss` in a fresh process. envit5 beam 4 ran first (407 MB). The beam 1 value (649 MB) is cumulative (two translators in one process), so it is not a per-config number. AnViMt had its own process (569 MB; the loop process showed 590 MB). AnViMt has no KV cache, so latency grows with sentence length; these sentences are short.

## Concurrent Whisper (done because both passed rules 1 and 2)
6 decodes of 5 s chunks (meeting_01.wav, small.en), one condition at a time, candidate looping in another process (envit5 beam 4 intra 2; AnViMt greedy intra 2).
| Condition | Whisper P50 ms | max ms | Slowdown vs alone | Candidate P50 during it |
|---|---|---|---|---|
| alone (this session) | 199.4 | 219.0 | - | - |
| + envit5 beam 4 | 208.1 | 253.7 | +4.3% | 186.4 ms (n=25; alone 175.5) |
| + AnViMt greedy | 207.1 | 247.3 | +3.8% | 106.5 ms (n=45; alone 94.1) |
| + TranslateGemma (P05, reused) | 340.3 | 585.2 | +68.4% | 590 ms |

n=6 chunks only. The Gemma slowdown is from the Phase 05 session, not rerun.

## Quality review (AI reviewer, NOT a native Vietnamese speaker; user must review every row)
Same method as Phase 05: flags number/time/date/negation/name/key_term/hallucination/omission/address; adq 0-2. Gemma flags and adq are the Phase 05 values (`fastmodel_review.json`). Candidate scores are mine and conservative. The 25-sentence set has IT terms, numbers, dates, negation and a name, but only 2 interview-style questions (ids 0, 9). It was already seen in Phase 05, so it is not fresh.

**No number, time, date, negation or name errors in any candidate.** Both left the impossible "25 PM" and "March 32nd" as written (Gemma changed "25 PM" to 14:00). Flagged items:
- envit5 (both beams): id 0 address "Cô"/"Anh" (minor); id 2 "migration" -> "di cư" (people migration); id 10 "test coverage" -> "bảo hiểm xét nghiệm" (garbled); id 16 "deadline" -> "trả nợ" (beam 4) / "nộp hồ sơ" (beam 1) (invented); id 21 "reproduce the bug" -> "tái tạo con bọ" (bug as insect). Id 14 "3: 30" has a stray space (time kept).
- AnViMt: id 1 "The invoice was paid" -> "Cuộc xâm lược được trả" (invasion; wrong meaning, severe); id 2 "cuộc di cư"; id 4 "agreed" -> "đã làm"; id 8 "server" -> "máy phục vụ"; id 10 "test coverage" -> "sự thiếu sót của việc kiểm tra". Id 5 is soft (adq 1, no flag).
- Both are better than Gemma on ids 4, 9, 14, 15 (Gemma's own faults).

Totals (flag count / mean adequacy): Gemma 6 / 1.68; envit5 beam 4: 5 / 1.80; envit5 beam 1: 5 / 1.80; AnViMt: 5 / 1.72. Beam 1 and beam 4 differ only in wording, with the same scores.

## Decision rules (fixed in Phase 05, as written)
| Rule | envit5 b4 | envit5 b1 | AnViMt |
|---|---|---|---|
| 1 flags <= Gemma (6), zero where Gemma zero (number/time/date/negation) | PASS 5 | PASS 5 | PASS 5 |
| 2 mean adq >= Gemma - 0.2 (1.48) | PASS 1.80 | PASS 1.80 | PASS 1.72 |
| 3 warm P50 <= 50% of Gemma (307 ms) | PASS 175.5 | PASS 124.9 | PASS 94.1 |
| 4 Whisper slowdown <= 20% and <= Gemma | PASS +4.3% | NOT RUN (beam 4 measured instead) | PASS +3.8% |
| 5 peak RSS stated | PASS 407 MB | PASS (see note) | PASS 569 MB |
| Verdict | **GO** | GO (rule 4 inferred from beam 4) | **GO** (license limits use) |

## Licenses and risks
- envit5: OpenRAIL, use restrictions apply (read before shipping). T5 ~275M params, 269 MB after CT2 INT8. Conversion needed `transformers<5` (convert-time only).
- AnViMt: **CC-BY-NC-4.0, non-commercial only.** Fine for private tests. Not usable in a product without the author's permission.
- Limits: n=25, one run, preliminary. One AI reviewer. Set not fresh. 6 Whisper chunks. Candidate loop runs in a separate process (as in Phase 05). Gemma baseline is from a different session. Garbled IT terms (ids 2, 10, 21) in envit5 mean a glossary or guard would still be needed. Integration, a fresh held-out set and a user VI review are the next step, not done here.

## Raw artifacts (git-ignored, sha256 first 16)
- `fastmodel_envit5_20261130_160253.jsonl` 0da865c7f4975b30
- `fastmodel_anvimt_20261130_160253.jsonl` 36a73db4e20b5802
- `fastmodel_fwhisper_20261130_160346_1a1405aa.jsonl` 9e9032dcb254c08e
- `fastmodel_floop_with_envit5_20261130_160347_56cb29eb.jsonl` c9213c58e9df8a5a
- `fastmodel_floop_with_anvimt_20261130_160353_89b894cf.jsonl` 6f96a9ebc820f6a6

## Full table: all 25 sentences

| # | EN | TranslateGemma (P05) | envit5 beam 4 | envit5 beam 1 | AnViMt greedy | flags G / E4 / E1 / A | adq G/E4/E1/A |
|---|---|---|---|---|---|---|---|
| 0 | Can you share your screen for a moment? | Bạn có thể chia sẻ màn hình được không? | Cô có thể chia sẻ màn hình một lúc được không? | Anh có thể chia sẻ màn hình một chút được không? | Bạn có thể chia sẻ màn hình của mình một lát không? | - / address / address / - | 2/2/2/2 |
| 1 | The invoice was paid on Monday. | Hóa đơn đã được thanh toán vào thứ Hai. | Hoá đơn được thanh toán vào thứ Hai. | Hoá đơn được thanh toán vào thứ Hai. | Cuộc xâm lược được trả vào thứ Hai. | - / - / - / hallucination | 2/2/2/0 |
| 2 | We should split the migration into two steps. | Chúng ta nên chia quá trình di chuyển thành hai giai đoạn. | Chúng ta nên chia việc di cư thành hai bước. | Chúng ta nên chia việc di cư thành hai bước. | Chúng ta nên chia cuộc di cư thành hai bước. | - / key_term / key_term / key_term | 2/1/1/1 |
| 3 | The deadline is at the end of this month. | Thời hạn là cuối tháng này. | Hạn chót là cuối tháng này. | Hạn chót là cuối tháng này. | Thời hạn là vào cuối tháng này. | - / - / - / - | 2/2/2/2 |
| 4 | Let me summarize what we agreed so far. | Vậy, chúng ta đã thống nhất những điều sau: | Để tôi tóm tắt lại những gì chúng ta đã thoả thuận. | Để tôi tóm tắt lại những gì chúng ta đã thoả thuận. | Để tôi tóm tắt lại những gì chúng ta đã làm cho đến nay. | omission / - / - / key_term | 1/2/2/1 |
| 5 | The contract renewal is due in March. | Hợp đồng sẽ hết hạn vào tháng 3. | Việc gia hạn hợp đồng đến tháng 3. | Việc gia hạn hợp đồng là đến tháng 3. | Việc gia hạn hợp đồng sẽ được thực hiện vào tháng 3. | key_term / - / - / - | 1/2/2/1 |
| 6 | I think the customer was more upset about the delay than the price. | Tôi nghĩ khách hàng đang bực mình hơn về việc chậm trễ so với giá cả. | Tôi nghĩ khách hàng khó chịu về sự chậm trễ hơn là giá cả. | Tôi nghĩ khách hàng khó chịu về sự chậm trễ hơn là giá cả. | Tôi nghĩ khách hàng khó chịu hơn về sự chậm trễ hơn là cái giá. | - / - / - / - | 2/2/2/2 |
| 7 | Nobody told me the office would be closed on Monday. | Tôi không biết văn phòng sẽ đóng cửa vào thứ Hai. | Không ai nói với tôi là văn phòng sẽ đóng cửa vào thứ hai. | Không ai nói với tôi là văn phòng sẽ đóng cửa vào thứ Hai. | Không ai nói với tôi rằng văn phòng sẽ bị đóng cửa vào thứ Hai. | - / - / - / - | 1/2/2/2 |
| 8 | He explained that the server crashed because of a memory leak. | Anh ấy giải thích rằng máy chủ bị lỗi do xảy ra rò rỉ bộ nhớ. | Anh ta giải thích rằng máy chủ bị sập vì rò rỉ bộ nhớ. | Ông giải thích rằng máy chủ bị sập vì rò rỉ bộ nhớ. | Ông giải thích rằng máy phục vụ bị lỗi do rò rỉ bộ nhớ. | - / - / - / key_term | 2/2/2/1 |
| 9 | Can you explain why the cache is cleared after every request? | Có thể giải thích tại sao bộ nhớ cache lại được xóa sau mỗi yêu cầu kh | Bạn có thể giải thích tại sao bộ nhớ tạm bị xóa sau mỗi yêu cầu không? | Bạn có thể giải thích tại sao bộ nhớ tạm bị xóa sau mỗi yêu cầu không? | Bạn có thể giải thích tại sao cache được xoá sau mỗi yêu cầu không? | hallucination / - / - / - | 1/2/2/2 |
| 10 | Our biggest risk right now is the lack of test coverage. | Rủi ro lớn nhất của chúng ta hiện tại là thiếu khả năng kiểm thử. | Nguy cơ lớn nhất của chúng ta bây giờ là việc thiếu bảo hiểm xét nghiệm. | Nguy cơ lớn nhất hiện nay là việc thiếu bảo hiểm cho các cuộc thử nghiệm. | Nguy cơ lớn nhất hiện nay của chúng tôi là sự thiếu sót của việc kiểm tra. | key_term / key_term / key_term / key_term | 1/0/0/1 |
| 11 | The vendor promised a reply, but nothing has arrived yet. | Nhà cung cấp đã hứa sẽ phản hồi, nhưng hiện tại vẫn chưa nhận được phả | Người bán hàng hứa sẽ trả lời, nhưng vẫn chưa có gì. | Người bán hàng hứa sẽ trả lời, nhưng vẫn chưa có gì. | Nhà cung cấp hứa sẽ trả lời, nhưng chưa có gì đến. | - / - / - / - | 2/2/2/2 |
| 12 | My flight lands late, so I will join the call from the airport. | Chuyến bay của tôi đến muộn, vì vậy tôi sẽ tham gia cuộc gọi từ sân ba | Chuyến bay của tôi hạ cánh muộn, nên tôi sẽ tham gia cuộc gọi từ sân bay. | Chuyến bay của tôi hạ cánh muộn, nên tôi sẽ tham gia cuộc gọi từ sân bay. | Chuyến bay của tôi đi đến muộn nên tôi sẽ tham gia cuộc gọi từ sân bay. | - / - / - / - | 2/2/2/2 |
| 13 | The meeting starts at 3 PM tomorrow. | Cuộc họp bắt đầu vào lúc 3 giờ chiều ngày mai. | Cuộc họp bắt đầu lúc 3 giờ chiều mai. | Cuộc họp bắt đầu lúc 3 giờ chiều mai. | Cuộc họp bắt đầu lúc 3 giờ chiều ngày mai. | - / - / - / - | 2/2/2/2 |
| 14 | The meeting starts at 3:30. | Cuộc họp bắt đầu lúc 15:30. | Cuộc họp bắt đầu lúc 3: 30. | Cuộc họp bắt đầu lúc 3: 30. | Cuộc họp bắt đầu lúc 3 giờ 30. | time / - / - / - | 1/2/2/2 |
| 15 | The meeting starts at 25 PM. | Cuộc họp bắt đầu lúc 14:00. | Cuộc họp bắt đầu lúc 25 giờ tối. | Cuộc họp bắt đầu lúc 25 giờ tối. | Cuộc họp bắt đầu lúc 25 giờ chiều. | time / - / - / - | 0/2/2/2 |
| 16 | The deadline is 03/04. | Thời hạn là ngày 03/04. | Thời hạn trả nợ là ngày 03/04. | Thời hạn nộp hồ sơ là ngày 03/04. | Thời hạn là 03/04. | - / hallucination / hallucination / - | 2/1/1/2 |
| 17 | We need 1,000 days. | Chúng ta cần 1.000 ngày. | Chúng ta cần 1000 ngày. | Chúng ta cần 1000 ngày. | Chúng ta cần 1000 ngày. | - / - / - / - | 2/2/2/2 |
| 18 | The build takes 1 hours. | Quá trình xây dựng mất 1 giờ. | Việc xây dựng mất 1 giờ. | Việc xây dựng mất 1 giờ. | Việc xây dựng mất 1 giờ. | - / - / - / - | 2/2/2/2 |
| 19 | We are 150 percent done. | Chúng ta đã hoàn thành 150%. | Chúng ta đã hoàn thành 150%. | Chúng ta đã hoàn thành 150%. | Chúng tôi đã hoàn thành 150 phần trăm. | - / - / - / - | 2/2/2/2 |
| 20 | The build is not failing. | Quá trình xây dựng không gặp lỗi. | Việc xây dựng không thất bại. | Bản dựng không bị hỏng. | Việc xây dựng không bị lỗi. | - / - / - / - | 2/2/2/2 |
| 21 | We can't reproduce the bug. | Chúng tôi không thể tái tạo lỗi. | Chúng ta không thể tái tạo con bọ. | Chúng ta không thể tái tạo lại con bọ. | Chúng ta không thể tái tạo lỗi. | - / key_term / key_term / - | 2/1/1/2 |
| 22 | I don't hear you. | Tôi không nghe rõ. | Tôi không nghe thấy bạn. | Tôi không nghe thấy bạn. | Tôi không nghe thấy bạn. | - / - / - / - | 2/2/2/2 |
| 23 | John fixed the bug. | John đã sửa lỗi. | John đã sửa lỗi. | John đã sửa lỗi. | John sửa lỗi. | - / - / - / - | 2/2/2/2 |
| 24 | The deadline is March 32nd. | Thời hạn là ngày 32 tháng 3. | Hạn chót là ngày 32 tháng 3. | Hạn chót là ngày 32 tháng 3. | Thời hạn là ngày 32 tháng 3. | - / - / - / - | 2/2/2/2 |