# Progress tracker — cập nhật mỗi phase

Baseline tham chiếu: `fcf33102a6878f55739e6f90eb31e4db97766f6d`. Feature branch: `refactor/hybrid-translator`. Phase 01 vẫn **BLOCKED-HARDWARE**. Phase 02 gate: **PASS** theo checklist (unit test stub + benchmark engine thật); Mac smoke NOT RUN. Phase 02.1 (sửa review): xem dòng 02.1. Branch đã push lên `origin/refactor/hybrid-translator` (HEAD trước commit tích hợp 02.1: `dc3a46d`; sha cuối: `git log -1`). Phase 03 chỉ sau independent review và user approval.

Phase 01 chưa chạy (cần Mac/user): 15 phút replay/soak, CPU/GPU/RSS, route BlackHole→Multi-Output thật, UI smoke, route/thử âm thanh thật (`main.py --list-devices` đã chạy exit 0, thấy BlackHole 2ch và Multi-Output Device, xem `S1_close_gaps.md`), cold n>=20 cho P95. Step 1 đã chạy: text baseline cold n=5, 1 smoke replay 35 s (`reports/phase02/S1_close_gaps.md`).

| Phase | Scope | Status | Evidence / commit | Review |
|---|---|---|---|---|
| 01 | Audit + baseline benchmark | BLOCKED-HARDWARE | `context/hybrid-translator/reports/phase01/W1_source_audit.md`, `W2_perf_baseline.md`, `W3_ui_arch_audit.md`, `W4_verification.md` | W4 verdict BLOCKED-HARDWARE; chờ user |
| 02-S1 | Step 1: đóng gap Phase 01 (pytest, runner, replay, fixture) | PASS (22 test) | `c5946b7`, `reports/phase02/S1_close_gaps.md` | không có review riêng |
| 02A | Lifecycle safety | PASS | `ef2f4d4`, fix `89f57a5`, `A_lifecycle.md`, `A_fixes.md` | RA: PASS WITH CONDITIONS, F1/F3 (+F2/F5 RA) sửa ở `89f57a5` |
| 02B | Exact translation memory | PASS | `2eebea5`, bench `b15e8c2`, fix `e458d2b`, `B_exact_memory.md`, `B_fixes.md`, `BM_exact_benchmark.md` | RB: PASS WITH CONDITIONS, F1/F3/F4/F5/F6 sửa ở `e458d2b` |
| 02 | Gate tích hợp (02A+02B) | PASS (checklist); Mac smoke NOT RUN | `reports/phase02/INT_gate.md` | integration owner; chờ user duyệt |
| 02.1 | Sửa review: cache quality, verified-only persistence, lifecycle, finalization qua memory, wiring | PASS theo test/replay stub+thật; hardware/Qt/soak NOT RUN | `reports/phase021/{A_cache,B1_lifecycle,B2_integration,INT_gate}.md`, commit "phase021: integration, wiring, gate, progress" | chưa có review độc lập |
| 03 | Focus/Mini/History UI | NOT STARTED | — | — |
| 04 | Typed templates + preloaded | NOT STARTED | — | — |
| 05 | Fast model qualification | NOT STARTED | — | — |
| 06 | Streaming + fuzzy guard | NOT STARTED | — | — |
| 07 | Optional semantic + Memory/Debug UI | NOT STARTED | — | — |
| 08 | Cleanup + integration + final benchmark | NOT STARTED | — | — |

Allowed: NOT STARTED / IN PROGRESS / FAIL / BLOCKED-HARDWARE / BLOCKED / PASS / SKIPPED (optional only with rationale). Không dùng PASS nếu tests chưa chạy. Nếu hardware blocked, chỉ tiếp tục phase độc lập sau khi ghi rõ giới hạn và user chấp nhận.

## Phase log template (append per phase)
- Phase / HEAD before-after / date:
- Scope actually implemented:
- Files added/modified/deleted:
- Decisions / deviations / why:
- Commands executed and exit status:
- Unit/integration test count and failures:
- Mac smoke check (device/OS/conditions or NOT RUN):
- Benchmark artifacts (path/hash/model, n, P50/P95 or NOT RUN):
- Review findings P0/P1/P2 and resolution:
- Risks/blocked items:
- Rollback:
- Gate status / reviewer:
- Next phase (only after gate accepted):

## Phase 01 log — Audit + baseline
- Phase / HEAD before-after / date: Phase 01, HEAD `52ad69b` (branch `refactor/hybrid-translator`), không commit; 2026-11-30.
- Scope actually implemented: audit nguồn (W1), baseline text translation (W2), audit UI/kiến trúc (W3), verification (W4), tổng hợp (W5). Không sửa production.
- Files added/modified/deleted: added `benchmarks/**` (common, report, run_text, fixtures/text_en.json, out/.gitignore) và `context/hybrid-translator/reports/phase01/**`. Modified: `07_PROGRESS.md`, docstring `benchmarks/run_text.py` (`python -m benchmarks.run_text`). Deleted: không có. Production diff rỗng.
- Decisions / deviations / why: chạy từng worker một vì RAM thấp. Không viết `run_replay.py` (chưa có audio fixture). Status BLOCKED-HARDWARE, không PASS (W4, Conductor chấp nhận).
- Commands executed and exit status: `git diff --check` exit 0; `uv lock --check` (W1) ok; `uv run --locked python -m compileall -q .` **exit 1** (chỉ lỗi từ template `.venv/.../PySide6/.../__init__.tmpl.py`, không phải code project); compileall trên thư mục project (`mac_live_translator benchmarks` + file gốc) exit 0; `python -m benchmarks.run_text` (W2) chạy local Ollama.
- Unit/integration test count and failures: 0 test viết (AGENTS.md cấm test nếu không yêu cầu; gate ghi "unit tests": xung đột chưa giải quyết).
- Mac smoke check (device/OS/conditions or NOT RUN): NOT RUN (`uv sync --locked`, `main.py --list-devices`, mở app, kiểm tra routing BlackHole chưa ai chạy).
- Benchmark artifacts (path/hash/model, n, P50/P95 or NOT RUN): `benchmarks/out/text_20261130_111223.jsonl` (git-ignored), fixture sha256 `a0d7c38c...ceebf`, Ollama local, nguồn: pin (battery). Cold n=1: first-token 3696 ms, total 3854 ms (không có P95). Warm n=57 (19 câu x 3): first-token P50/P95 320/391 ms, total P50/P95 467/1001 ms, 0 lỗi. W4 tính lại khớp. Whisper, audio replay, 15 phút, RSS/CPU/GPU: NOT RUN. Số "cold 5.3 s" trong W2 không kiểm chứng được (file raw đã xóa).
- Review findings P0/P1/P2 and resolution: P0=2, P1=10, P2=12 (chưa sửa, theo luật Phase 01). Top: P0-1 lỗi pipeline bị `stopped` ghi đè và label ẩn (`gui/window.py:174,176`, `gui/translation_events.py:146`, `gui/top_bar.py:112-113`); P0-2 không có handler UI cho `translation_skipped/translation_delayed/health` (`segmentation.py:89,152`, `scheduler.py:90`, `worker_jobs.py:32`, `speculative_worker.py:64`, `live.py:103`); P1-3 một exception non-cancel dừng cả session (`worker_jobs.py:121`, `live.py:60-67`); P1-5 ASR decode chặn audio drain, mất từ (`segmentation.py:150-161`, `live.py:52-56`); P1-1 busy-spin (`worker.py:34,54-62`). UI vs spec: 20 gap (U1-U20). Cleanup: `context_service/`, `copilot/`, `knowledge/`, `meeting/` và `gui/{copilot_actions,copilot_panel,understanding_controller,understanding_panel,workers}.py` = REPLACE-FIRST (còn importer trong `window.py`/`translation_events.py`); `copilot_panels`, `memory_dialog`, `understanding_{cards,reading,dashboard}`, 4 shim gốc, deps anthropic/fastapi/uvicorn = SAFE-LATER; legacy CLI, `live_pipeline.py` = KEEP. W4: 40 claim kiểm tra, 0 sai, 3 chưa chính xác nhẹ.
- Risks/blocked items: số liệu text chạy trên pin, cold n=1; P95 n=57 yếu; runtime P1-1/2/4/5 mới là static; số dòng chỉ đúng tại `52ad69b`; `compileall .` sẽ luôn fail khi `.venv` có template PySide6.
- Rollback: xóa `benchmarks/` và `context/hybrid-translator/reports/`, hoàn lại `07_PROGRESS.md` bằng `git checkout`. Không có thay đổi production.
- Gate status / reviewer: BLOCKED-HARDWARE (W4). Item 1, 5 PASS; item 2 text PASS, audio BLOCKED-HARDWARE; item 3 NOT RUN; item 4 PARTIAL; item 6 hoàn tất bằng mục log này.
- User cần làm trên Mac để mở khóa:
  1. `uv sync --locked`
  2. `uv run --locked python main.py --list-devices` và ghi lại output.
  3. Quyết định audio fixture (cung cấp hoặc duyệt file có bản quyền rõ) để viết `run_replay.py`.
  4. Cắm AC, chạy lại `uv run --locked python -m benchmarks.run_text` với 5+ lần cold.
  5. Chọn cách đọc gate `compileall`: `uv run --locked python -m compileall -q mac_live_translator benchmarks *.py` (khuyến nghị) hoặc loại `.venv`.
  6. Quyết định chính sách unit test: AGENTS.md (không test nếu không yêu cầu) hay gate Phase 01 (cần unit tests).
  7. Duyệt rõ ràng giới hạn trên nếu muốn đi tiếp.
- Next phase (only after gate accepted): Phase 02 only after user approval.

## Phase 02 log — Lifecycle safety + exact memory
- Phase / HEAD before-after / date: Step 1 `ca42764`→`c5946b7`; 02A `c5946b7`→`ef2f4d4`→`89f57a5`; 02B `89f57a5`→`2eebea5`→`b15e8c2`→`e458d2b`; gate commit "phase02: integration gate and progress"; 2026-11-30. Đã push cùng nhánh ở bước 02.1.
- Scope actually implemented: Step 1 (pytest, runner fix, replay runner, audio fixture); 02A session/revision/cancel/failure/EOF/no-spin/error hiển thị; 02B memory exact (session LRU, SQLite opt-in, writer async, JSON import/export, hook engine, nhãn tier). Không thêm model nhanh, template, fuzzy, embedding, UI mới.
- Files added/modified/deleted: xem từng report trong `reports/phase02/`. Gate này: `benchmarks/memory_core.py` (dùng `is_ambiguous` của production để chọn context), `tests/test_memory_exchange.py` (câu mẫu dài hơn vì F3), `07_PROGRESS.md`, `INT_gate.md`, RA/RB reports. Không xóa file. Không sửa production.
- Decisions / deviations / why: F3 (RB) coi câu <=4 từ hoặc mở đầu yes/no/okay... là mơ hồ, cần context. Benchmark fixture nay gọi chính `normalize.is_ambiguous` thay vì hằng số chép tay. `USE_CONTEXT=False` (ollama.py) là biện pháp tạm cho lỗi VI lặp câu cũ.
- Commands executed and exit status: `uv sync --locked` 0; compileall (danh sách AGENTS.md) 0; `pytest -q` 130 passed, exit 0; `git diff --check` 0; `python -m benchmarks.run_memory --cold-runs 3 --warm-runs 3` exit 0.
- Unit/integration test count and failures: step1 22; sau 02A-fix 56; sau 02B-fix 129 passed + 1 fail (test_run_memory); gate cuối 130 passed, 0 failed.
- Mac smoke check (device/OS/conditions or NOT RUN): NOT RUN: BlackHole thật, UI Qt thật, soak 15 phút, RSS/CPU/GPU, replay xác nhận hết rò rỉ VI.
- Benchmark artifacts (path/hash/model, n, P50/P95 or NOT RUN): `benchmarks/out/memory_20261130_120859_b8fb3327.jsonl` (code sạch, HEAD e458d2b + sửa benchmarks; M1 Pro, AC, `translategemma:4b`). Repeat hit 54/57 = 94.7%; lookup hit P50 0.016 ms, P95 0.025 ms; LLM calls tránh được 47.4% (60 vs 114, chỉ cho workload lặp đúng một lần); false hit 0 (unseen 66, near-miss 20 đã lưu); persistent reload 40/40. Warm first-token P50/P95 baseline 290/346 vs hybrid 291/346 (pass 1). File cũ `memory_20261130_120101_96b6b7f4.jsonl` (cây làm việc bẩn) giữ nguyên, số gần như trùng. Memory growth, stress 15 phút: NOT RUN.
- Review findings P0/P1/P2 and resolution: RA PASS WITH CONDITIONS (0 P0, 1 P1): F1, F3 sửa ở `89f57a5`. RB PASS WITH CONDITIONS (0 P0): F1/F3/F4/F5/F6 sửa ở `e458d2b`.
- Risks/blocked items (giới hạn đã biết): RB-F2 quality gate chỉ theo luật, bỏ lọt sai thì/ngôi/câu hỏi và thêm phủ định; RB-F7 biên export/import; RB-F8 xóa persistent là logical delete, quyền file -wal chưa siết; RA-F4 dedup gần như no-op; RA-F6 partial muộn của segment cũ bị ẩn; `USE_CONTEXT=False` chờ replay phần cứng xác nhận không còn rò VI; P1-5 (ASR decode chặn drain) mới PARTIAL; `memory_enabled` mặc định True (chỉ RAM phiên, SQLite tắt); "The meeting starts at 3 PM." không bao giờ được cache (model viết 15:00, bị number mismatch).
- Rollback: `git revert` các commit `ef2f4d4..` theo thứ tự ngược; hoặc `memory_enabled=False` để về LLM-only.
- Gate status / reviewer: PASS theo checklist `phases/02_EXACT_MEMORY_LIFECYCLE.md` (chi tiết `INT_gate.md`); reviewer RA, RB độc lập.
- Next phase (only after gate accepted): Phase 03 only after user approval.

## Phase 02.1 log — Review fixes
- Phase / HEAD before-after / date: HEAD `dc3a46d` (A `821317a`/`dc3a46d`, B1, B2 `26fb855`/`29dfc2f`) -> commit "phase021: integration, wiring, gate, progress"; 2026-11-30. Đã push `origin/refactor/hybrid-translator` (không force, không đụng main).
- Scope actually implemented: cache quality rules chặt hơn (đảo chủ ngữ, thêm/mất phủ định...), persistence chỉ cho entry đã verify (`approve()`), import/export có scope + validation; lifecycle (cancel speculative/reconcile, commit dưới lock, token-limit Ollama bị từ chối, dedup theo span); finalization qua `maybe_finalize` + `source_covered`; final VI cũ chỉ vào history. Integration: nối `memory` vào `execute_speculative_job` và `run_asr_worker`, `stop` vào `maybe_finalize` (reconcile_job, worker_jobs). Không Phase 03, không model/fuzzy/embedding/UI mới.
- Files: `translation/{worker,worker_jobs,reconcile_job}.py`, `pipeline/live.py` (wiring); `benchmarks/memory_core.py`, `tests/test_run_memory.py` (fixture); mới `benchmarks/replay_check.py`, `tests/test_phase021_wiring.py`, `tests/test_replay_check.py`. Không xóa file.
- Decisions: benchmark `persistent` nay gọi `approve()` (entry chưa verify chỉ ở session, không ghi đĩa). Stub của test_run_memory không còn thêm "không" (bị luật phủ định từ chối); câu bị luật từ chối được tính là LLM call lặp, không cache.
- Commands: `uv sync --locked` 0; compileall (danh sách AGENTS.md) 0; `pytest -q` **248 passed** (trước tích hợp 237 passed + 3 fail test_run_memory); `git diff --check` 0; không .py nào >200 dòng.
- Mac smoke: NOT RUN (BlackHole thật, Qt thật, soak, RSS/CPU).
- Replay (35 s, 1 lần, Ollama `translategemma:4b`, AC): `benchmarks/out/replay_20261130_141135_7b660496.jsonl` so với `replay_20261130_112936_a9b3ef8f.jsonl` (giữ nguyên). Tỉ lệ từ VI/EN id 3,4,6,7: cũ 3.43/3.92/4.09/6.17 -> mới 1.29/1.38/1.55/1.42; `benchmarks.replay_check`: cũ LEAK, mới no leak. Rò câu trước: đã hết trong lần chạy này (n=1, chưa lặp). Còn lỗi chất lượng: id 4 "cập nhật Vui lòng cung cấp tài liệu", id 6 thiếu một phần, id 7 "hoàn thành hoàn thành" (ghép fragment).
- Benchmark: không chạy lại full/cold matrix/15 phút. `run_memory` thật không chạy lại ở 02.1 (NOT RUN, số 02 giữ nguyên nhưng chạy trước luật cache chặt hơn nên hit rate hiện nay thấp hơn).
- Risks / giới hạn: luật chất lượng là heuristic, có thể từ chối quá tay (modality/negation/tense) và vẫn bỏ lọt lỗi; chưa kiểm chứng Qt thật, phần cứng, soak; kiểm tra queue-full còn ở hai chỗ; wiring test cho `live.py`, `worker_jobs`, `segmentation` kiểm bằng nguồn (inspect), không chạy luồng thật; replay n=1.
- Rollback: `git revert` commit tích hợp; `memory_enabled=False` về LLM-only.
- Next: Phase 03 only after independent review and user approval.
