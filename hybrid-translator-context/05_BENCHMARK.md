# Benchmark & quality gates

Không có kết quả benchmark mới tại thời điểm tạo tài liệu. Chạy trên chính M1 Pro 16GB (Teams/Meet hoặc tải tương đương), arm64 Python 3.12, cùng OS, power mode, audio input, fixture, model version, quantization, thread count. Ghi cấu hình và SHA. Không so số liệu inference thuần với end-to-end.

## Runner đề xuất
`benchmarks/run_text.py` (dịch text, từng tier), `benchmarks/run_replay.py` (replay PCM có timing 20ms như live; dùng pipeline event contract, không dùng mock inference cho số liệu hardware), `benchmarks/report.py` (JSONL → Markdown); chia file khi >200 lines. `benchmarks/fixtures/` chứa corpus có quyền sử dụng; synthetic case OK cho correctness, không giả làm meeting thật. Raw audio/transcript cá nhân không commit; output ignored. Runner tách install models và run offline. Baseline giữ bằng git worktree/branch riêng hoặc engine LLM-only giữ đúng hành vi ban đầu; nếu lifecycle thay đổi phải báo rõ.

## Matrix
| Dataset/run | Mục đích |
|---|---|
| Cold startup | Model load & ready-to-listen; không trộn warm latency |
| Warm LLM-only baseline | Cùng audio, cấu hình hiện tại |
| Warm hybrid empty | Miss path, overhead so với baseline |
| Curated preloaded | Hit hợp lệ, không nạp câu held-out |
| Repeated conversation | Session/persistent reuse; lần đầu và lần sau riêng |
| Unseen held-out | Khả năng dịch câu mới, false hit, fallback |
| Adversarial pairs | Negation, names, tense, amount, unit, subject/object, modality, ambiguous context |
| 15-minute realtime audio | Queue age, drift, RAM growth, drop, cancel, stop/start |

Text fixtures tối thiểu gồm: `I can do it.` vs `I can't do it.`; `We need 15 days.` vs `We need 50 days.`; `I will deploy it.` vs `I deployed it.`; `John fixed the bug.` vs `Peter fixed the bug.`; `You should approve it.` vs `You must approve it.`; `Yes.`/`No.`/`Okay.`; `The meeting starts at 3 PM.` vs `The meeting starts at 3 AM.`; `That's fine.` trong nhiều context; ASR rewrite `We can` → `We can't deploy today.`; đoạn câu dài và ngắt quãng. Tạo bản dịch reference do người kiểm tra, có thể chấp nhận nhiều cách diễn đạt. Không lấy held-out làm preloaded. Tách tập tune và tập final.

## Metric definitions
- Capture age: now - audio block timestamp. ASR inference = decode return - decode start. ASR first EN = first transcript ready - segment speech onset. Record onset definition (first voiced block, không phải wall clock UI).
- Lookup per tier = start/end monotonic; include guard cost, report hit/miss riêng. Translation queue wait = dequeued - queued. Inference = backend request start → usable first output / done (tách warm load, tokenize/prompt, eval nếu có).
- First VI received = first usable VI event - speech onset. First VI applied = UI updates text - onset. First VI painted = actual paint timestamp if instrumented reliably, otherwise report `applied` not `painted`. Also stable VI and final VI, with latency from end-of-speech where available. Keep provisional separately; invalidated draft is not stable success.
- E2E latency from onset and final speech end to corresponding first/stable/final VI, name explicitly. Report P50/P95, count, dropped/failed/cancelled count; never replace missing with zero. A fast wrong translation is not a success.
- Cache hits by tier / eligible requests; count rejected candidates, false accepted hits, unique vs duplicate requests, fragment vs full. LLM reduction = 1 - hybrid actual LLM calls / baseline actual LLM calls on same workload (baseline zero → N/A). Include reconciliation/warm-up separately. Coverage = finalized source words/segments represented; manual semantic review.
- Translation quality: manual bilingual critical-error checklist (negation, quantity, unit, time, entity, subject/object, modality, omission, hallucination), adequacy & fluency; optional chrF/COMET offline only if validated/installed, not sole gate. Compare per engine and tier; zero false accepts on adversarial fixture is necessary, not proof for all inputs. Record disagreements.
- Resources: process/app RSS + Ollama/child processes, system memory pressure/swap, CPU %, GPU only if measured with supported tool (e.g. Instruments/powermetrics with user permission); no GPU figures inferred from model file size. Sample periodically not per token.

## Targets (not measured)
Exact <1ms, template <5ms, fuzzy candidate+guard <10ms, warm fast model ideally <300ms on typical short segments. Report P50/P95 separately; aim no miss-path E2E regression and lower First VI P50/P95 without critical errors or worse coverage. No hard fail based solely on an aspirational number; correctness regression is fail. No guaranteed subsecond: speech duration and syntax impose latency. For small samples report counts and don't claim statistically meaningful improvement.

## Gate report template
| Metric | Baseline | New | Delta | n / run | Status |
|---|---:|---:|---:|---|---|
| First VI applied P50/P95 | NOT RUN | NOT RUN | — | — | BLOCKED |
| Stable/final VI P50/P95 | NOT RUN | NOT RUN | — | — | BLOCKED |
| Cache / template / fuzzy lookup | — | NOT RUN | — | — | BLOCKED |
| Critical error / false accepted hit | NOT RUN | NOT RUN | — | — | BLOCKED |
| LLM calls / coverage / drops | NOT RUN | NOT RUN | — | — | BLOCKED |
| RAM peak / CPU / GPU | NOT RUN | NOT RUN | — | — | BLOCKED |

Save runner command, environment, JSONL path, fixture hash, model versions, test results and limits per phase. For non-Mac work run deterministic unit tests with fake backends only for correctness; never publish mock timing as real inference.
