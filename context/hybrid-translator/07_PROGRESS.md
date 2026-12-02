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
| 03 | Focus/Mini/History UI | PASS cho mục có bằng chứng (312 test, smoke cocoa thật bằng sự kiện ghi lại); meeting/Teams thật, 15 phút UI NOT RUN | `reports/phase03/{U1_state_core,U2_replay,U3_focus_mini,U4_history_settings,INT_gate}.md`, `reports/phase03/screenshots/` | chưa có review độc lập |
| 04-pre | Preflight (7 sửa): env/persistence, delete-memory, revision fence, EventBuffer, Mini alert, routing, stitched cache | PASS theo unit/offscreen test; màn hình/audio Mac thật NOT RUN | `d91a62e`, `9e24713`, `d2be8c8`, `49d0934`, `reports/phase04/{PA_memory_preflight,PB_state_preflight,PC_widgets_preflight}.md`, bảng trong `INT_gate.md` mục 5 | chưa có review độc lập |
| 04 | Typed templates + preloaded | PASS cho mục có bằng chứng (598 test, benchmark thật trên M1 Pro); tiếng Việt curated CHƯA được người bản ngữ duyệt (USER REVIEW REQUIRED); Mac meeting smoke NOT RUN | `d93bd81`, `edcc6d8`, `4d4622d`, commit 'phase04: integration, benchmark, gate, progress', `reports/phase04/{T1_templates,T2_preloaded,T3_integration,INT_gate}.md`, `benchmarks/out/phase04_20261130_151339_6acda7e1.jsonl` | chờ review độc lập và user duyệt |
| 05 | Fast model qualification + pre-implementation fixes | Benchmarked: NO-GO (opus-mt-en-vi), no adapter; TranslateGemma vẫn mặc định. Pre-implementation fixes (FA, FB) xong, unit test; 751 test pass; Mac smoke NOT RUN | FB `5eba2bc`, FA `9059e02`, BM `ebd4d12`, `reports/phase05/{RS_candidate,FA_templates_fix,FB_wiring_fences,BM_fastmodel,INT_gate}.md` | integration owner; chờ review độc lập |
| 06 | Streaming + fuzzy guard | Guard chất lượng + lifecycle + ngưỡng fragment 8: PASS theo test (799) và 1 replay preliminary (n=1); fuzzy SKIPPED; Mac meeting/15 phút NOT RUN | Q `aa76813`, M `cc8d804`, L `2953751`..`d9b09b1`, commit 'phase06: integration gate and progress', `reports/phase06/{Q_guards,M_baseline,L_lifecycle,INT_gate}.md` | chưa có review độc lập |
| 06.1 | EnViT5 CT2 INT8 thay TranslateGemma/Ollama (E1 engine, E2 memory/đúng đắn, E3 runtime/UI) | PASS cho mục có bằng chứng (821 test, replay 2 pass không Ollama n=1 PRELIMINARY, ui_smoke 25 PASS); tải model mới, BlackHole/meeting thật, 15 phút, native review NOT RUN | `4376291`, `acc24bb`, `a4112ad`, `8e5f907`, `acd483b`, `reports/phase061/{E1_engine,E2_memory,E3_runtime_ui,INT_gate}.md` | chưa có review độc lập |
| 06.2 | Đúng đắn bản dịch (A), logging (B), tinh chỉnh ASR (C) | Replay 35 s n=1 PRELIMINARY: partial VI trùng 25/50 -> 0/29, first VI P50 2.01 -> 1.49 s, final không đổi; pytest 858 passed. Chờ review độc lập. |
| 07 | Memory Management, Debug UI và review fixes | PASS integration (831 tests, Cocoa smoke 28 PASS, replay thật 1 pass). Semantic SKIPPED | `reports/phase07/INT_gate.md` | review tại `d2a22e4`, user chấp nhận với sửa tiếp ở Phase 08 |
| 08 | Cleanup, model integrity, memory race fixes và final gate | PASS cho mục có bằng chứng (833+3 test mới, Cocoa smoke 31 PASS, replay 1 pass unseen + 24 pass/15m36s soak); BlackHole/Teams thật, live app RSS, say VI NOT RUN/BLOCKED | `reports/phase08/INT_gate.md`, `reports/phase08/ARCHITECTURE_CLEANUP.md` | chờ review độc lập cuối |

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

## Phase 03 log — Focus/Mini/History UI
- Phase / HEAD before-after / date: HEAD trước `4a65c7c` -> commit "phase03: integration, UI smoke, gate, progress" (sha: `git log -1`); 2026-11-30. Push `origin/refactor/hybrid-translator` (không force, không đụng main).
- Scope actually implemented: U1 UiState (ghép EN/VI theo session/id/revision, history tăng dần, metrics thật), U2 replay nối memory + bộ kiểm tra thiếu bản dịch, U3 Focus/Mini/Freeze/MainWindow (không khởi tạo Copilot), U4 History/Settings/Debug. Integration: `HistoryRow.ts` (HH:MM từ đồng hồ tường lúc áp dụng), `benchmarks/ui_smoke.py`, `benchmarks/ui_imports_check.py`. Không thêm model/template/fuzzy/embedding, không xóa legacy.
- Files: `gui/**`, `ui.py`, `translation/reconcile.py` (sự kiện translation_incomplete), `benchmarks/{run_replay,replay_check,ui_smoke,ui_imports_check}.py`, tests `test_phase03_*`. Chi tiết trong reports/phase03.
- Commands: `uv sync --locked` 0; compileall (mac_live_translator benchmarks tests ui.py main.py) 0; `QT_QPA_PLATFORM=offscreen pytest -q` **312 passed**, 0 failed; `git diff --check` 0; không .py nào >200 dòng; `benchmarks.ui_imports_check` 0 (không nạp anthropic/fastapi/copilot/understanding/context_service, không socket, persistent OFF, không file); `benchmarks.ui_smoke` 25 pass/0 fail.
- Mac smoke (cocoa thật, PySide6 6.12.0, Qt 6.12.0, macOS 27.2.1, M1 Pro): cửa sổ thật + danh sách thiết bị thật; sự kiện là **replayed recorded events (pass 1 của `replay_20261130_142136_f9e768ea.jsonl`), không phải live capture**. Đã chạy: Focus mặc định/min/resize, hide EN, font, Freeze/Resume, History search/copy, Pin, Mini opacity, Settings, Debug. Start bị khóa kèm lý do vì routing không hợp lệ trên máy này. Không bắt audio, không Whisper/Ollama.
- Screenshots: `reports/phase03/screenshots/01..09_*.png` (nguồn từng ảnh trong INT_gate.md; ảnh 09 là sự kiện lỗi tổng hợp).
- Review-fix evidence: bảng test theo tên trong INT_gate.md, tất cả PASS.
- Mac meeting smoke: NOT RUN (không playback + Teams/meeting cạnh nhau, không BlackHole capture qua UI, không chạy UI 15 phút).
- Giới hạn: không đo thời gian vẽ; không kiểm chứng chống cướp focus với app khác; thời gian giải mã ASR N/A; history không re-wrap khi resize; Phase 02.1 còn mở: luật cache chất lượng heuristic, ghép fragment xấu vẫn bị commit vào session memory (U2: id 12, 14 thành exact hit ở pass 2; id 7 "hoàn thành hoàn thành"); `DB_ENV` có thể bật persistence ngoài UI.
- Rollback: `git revert` commit tích hợp rồi U4..U1.
- Gate status / reviewer: PASS cho mục có bằng chứng; chờ review độc lập.
- Next: Phase 04 only after independent review and user approval.

## Phase 04 log — Preflight + Templates + Preloaded
- Phase / HEAD before-after / date: Phase 04 (gồm preflight PA/PB/PC, T1, T2, T3, INT), HEAD `728d222` trước preflight; `df16b9c` trước INT; sau INT: xem `git log` (commit 'phase04: integration, benchmark, gate, progress'); 2026-11-30.
- Scope actually implemented: 7 sửa preflight; 23 template có kiểu (số, giờ AM/PM, ngày, đơn vị); 185 cặp preloaded curated (4 domain); chuỗi exact -> preloaded -> template -> exact yếu -> LLM; domain settings; namespace versioning; metrics theo tầng. INT: template cho câu đầy đủ ngắn không bắt đầu bằng từ trả lời (yes/no/okay/so...), `reconcile_job` giữ `template_id`, benchmark Phase 04. Không thêm fast model, fuzzy, embedding; không xóa legacy; không gọi cloud.
- Files added/modified/deleted: thêm `mac_live_translator/{templates,preloaded}/**`, `memory/{chain,versioning,admin}.py`, `audio/diagnose.py`, `gui/{memory_delete,domain_prefs,event_drain}.py`, `benchmarks/{run_phase04,phase04_core,phase04_summary}.py`, `benchmarks/fixtures/phase04_en.json`, tests mới. Sửa ở INT: `memory/{chain,normalize}.py`, `translation/{reconcile,reconcile_job}.py`, `tests/test_phase04_int_chain.py`. Không xóa file.
- Decisions / deviations / why: template dùng `is_reply_opener` thay ngưỡng 4 từ (template đã neo toàn câu và có kiểm tra riêng); preloaded giữ độc lập ngữ cảnh. Template giữ ngày/giờ nguyên văn tiếng Anh trong câu tiếng Việt vì quality gate không kiểm được dạng "ngày 5 tháng 3".
- Commands executed and exit status: `uv sync --locked` exit 0; `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q` exit 0; `compileall` (danh sách AGENTS.md) exit 0; `git diff --check` exit 0; `python -m benchmarks.run_phase04 --warm-runs 3` exit 0.
- Unit/integration test count and failures: full suite 598 passed, 0 failed. Không file .py nào quá 200 dòng.
- Mac smoke check (device/OS/conditions or NOT RUN): NOT RUN cho meeting thật, paint time, 15 phút. Benchmark chạy trên M1 Pro, macOS 27.2.1, nguồn AC, Ollama 0.40.14 local.
- Benchmark artifacts (path/hash/model, n, P50/P95 or NOT RUN): `benchmarks/out/phase04_20261130_151339_6acda7e1.jsonl` (git-ignored), fixture sha256 `5ea70bc9...`, `translategemma:4b`, 3 warm runs. Lookup hit P50/P95: preloaded 0.011/0.020 ms (n=90), template 0.085/0.130 ms (n=90). Template hit 30/32; in-pack 30/30 (không phải held-out); held-out 0/30; adversarial 0/39 hit; slot violations 0. Tổng latency hybrid vs baseline P50: in-pack 0.017 vs 477 ms; template 0.128 vs 559 ms; held-out 733 vs 747 ms (nhiễu). LLM calls so với Phase 02 exact-only trên cùng 131 câu: 131 -> 71 (giảm 45.8%); workload được thiết kế chứa câu đủ điều kiện, không dự đoán cho họp thật, held-out giảm 0%. 15 phút soak, cold matrix: NOT RUN.
- Review findings P0/P1/P2 and resolution: chưa có review độc lập Phase 04. Bảng sửa của INT: reconcile mất `template_id` -> sửa; template bỏ qua câu <=4 từ -> sửa; `english_final` thiếu tier -> ghi chú, chưa sửa.
- Risks/blocked items: VI curated và VI template CHƯA được người bản ngữ duyệt (USER REVIEW REQUIRED; file: `mac_live_translator/preloaded/data/*.json`, `mac_live_translator/templates/data/templates_v1.json`); quality gate là heuristic; template để ngày/thứ bằng tiếng Anh; `asr/segmentation.py:129` cancel thiếu revision; 2 câu template miss (`We need twelve MB.`, `I am not available on May 9th.`) chưa tìm nguyên nhân; Phase 01 vẫn BLOCKED-HARDWARE.
- Rollback: `git revert` commit INT; tắt bằng Settings (preloaded/templates off) hoặc `Config.memory_templates/memory_preloaded=False`.
- Gate status / reviewer: PASS cho mục có bằng chứng (xem `INT_gate.md`); Mac meeting smoke NOT RUN; chờ review độc lập.
- Next phase (only after gate accepted): Phase 05 only after independent review and user approval.

## Phase 05 log — Fast model qualification
- Phase / HEAD before-after / date: Phase 05 (RS, FB, FA, BM, INT). HEAD trước Phase 05: `c6987f9`; trước INT: `ebd4d12`; sau INT: commit 'phase05: integration gate and progress (fast model NO-GO)' (`git log -1`); 2026-11-30.
- Scope actually implemented: RS chọn ứng viên `Helsinki-NLP/opus-mt-en-vi` @ `989c9fb9ec63987901022baf0182dcec3e149be6` (Apache-2.0, CT2 4.9.1 INT8, wheel cp312 macosx_11_0_arm64, chỉ trong `/tmp/p05-venv`). FB: `run_replay` chỉ bật persistent khi có `--memory-db`; cancel mang revision; test fence. FA: một định nghĩa số dùng chung cho parser và guard; bản địa hoá giờ/ngày tiếng Việt cố định, `template_set_version` 1.1.0. BM: benchmark Gemma vs CT2, một warm run. INT: gate, sửa 2 test hỏng do Phase 05.
- Files added/modified/deleted: FB/FA/BM xem báo cáo từng worker. INT sửa `tests/test_benchmark_phase04.py` (bỏ qua fixture `fastmodel_*` khi kiểm disjoint) và `benchmarks/fixtures/phase04_en.json` (18 mục must/forbid đổi sang dạng VI theo bảng FA); thêm `reports/phase05/INT_gate.md`. Không đổi `pyproject.toml`/`uv.lock` (`git diff c6987f9 -- pyproject.toml uv.lock` rỗng).
- Decisions / deviations / why: **NO-GO** theo luật cố định trong `BM_fastmodel.md`: luật 1 FAIL (17 vs 6 lỗi nghiêm trọng; 18 nếu tính 1 lỗi address nhỏ), luật 2 FAIL (adequacy 1.12 vs 1.68); luật 3-5 PASS (P50 51.4 vs 614.1 ms; Whisper +4.4% vs +68.4%; RSS 175 MB). Không làm adapter, không fast-only diagnostic. Ứng viên khác chỉ khi user yêu cầu.
- Commands executed and exit status: `uv sync --locked` 0; `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q` lần đầu 1 (2 fail ở `test_benchmark_phase04.py`), sau sửa 0; compileall (danh sách AGENTS.md) 0; `git diff --check` 0.
- Unit/integration test count and failures: full suite 751 passed, 0 failed. Không file .py nào quá 200 dòng. Mạng: chỉ Ollama loopback `127.0.0.1:11434`. `memory_persistent` mặc định False.
- Mac smoke check (device/OS/conditions or NOT RUN): NOT RUN (meeting thật, Qt UI thật, 15 phút). BM chạy trên M1 Pro, macOS 27.2.1, nguồn AC.
- Benchmark artifacts (path/hash/model, n, P50/P95 or NOT RUN): `benchmarks/out/fastmodel_gemma_20261130_152634_424ee954.jsonl` `9df0f6d3…4d4b`; `fastmodel_ct2_20261130_152659_4e8dcfd4.jsonl` `8f618445…7cf1`; `fastmodel_ct2loop_20261130_152749_d8486dd6.jsonl` `e5060ee0…e198`; `fastmodel_whisper_20261130_152745_83224e46.jsonl` `6b4b5faa…757b` (sha đầy đủ trong `INT_gate.md`). n=25 câu, 1 warm run (preliminary). Gemma P50/P95 614.1/903.0 ms; CT2 intra2 beam4 51.4/91.8 ms. Whisper P50 202.1 ms một mình, 211.0 (+4.4%) với CT2, 340.3 (+68.4%) với Gemma, n=6.
- Review findings P0/P1/P2 and resolution: chưa có review độc lập Phase 05. Gate: 2 test hỏng do Phase 05 (fixture fastmodel trùng Phase 04 có chủ ý; must/forbid tiếng Anh sau bản địa hoá FA) -> sửa ở INT.
- Risks/blocked items: TranslateGemma cũng sai trên bộ này: id 4 bỏ ý (thành câu dẫn danh sách), id 9 lặp chữ kèm dấu ngoặc/mũi tên, id 14 tự thêm PM ("15:30" cho "3:30"), id 15 lặng lẽ đổi "25 PM" thành "14:00". Guard Phase 06+ phải bắt được. `check_quality` loại 7/25 cho cả hai và báo sai với "1.000"/"tháng 3". Whisper chậm +68% khi TranslateGemma dịch đồng thời (n=6, 1 run): rủi ro tranh chấp tài nguyên, cần đo lại dài hơn trước khi Phase 06 dựa vào. Tiếng Việt do AI duyệt, không phải người bản ngữ: USER REVIEW REQUIRED cho `benchmarks/fixtures/fastmodel_review.json`. Artifact Phase 04 cũ (fixture sha `5ea70bc9…`) không so trực tiếp chỉ số slot violation với fixture mới (`419795af…`).
- Rollback: xoá `benchmarks/run_fastmodel.py`, `benchmarks/fastmodel_*.py`, `benchmarks/ct2_worker.py`, `benchmarks/fixtures/fastmodel_*`, `tests/test_phase05_bench_core.py`. Không có thay đổi dependency production. FA/FB: `git revert` từng commit.
- Gate status / reviewer: gate PASS cho mục có bằng chứng (`reports/phase05/INT_gate.md`); fast model NOT QUALIFIED; adapter NOT APPLICABLE; chờ review độc lập.
- Next phase (only after gate accepted): Phase 06 only after independent review and user approval.

## Phase 06 log — Streaming safety + fuzzy guard
- Phase / HEAD before-after / date: Q `3eff070`->`aa76813`; M `cc8d804`; L `2953751`,`406e8fd`,`ab4166f`,`39646f0`,`d9b09b1`; INT: commit 'phase06: integration gate and progress' (`git log -1`); 2026-11-30. Đã push `origin/refactor/hybrid-translator` (không force).
- Scope actually implemented: Q: guard chất lượng, final không hợp lệ hiện là incomplete, ghép fragment. L: bộ đếm (spec_*, asr_decode, events_dropped...), draft không phát gì sau Stop, draft cũ/final-first/giới hạn tuổi reconcile/không bỏ event, MIN_FRAGMENT_WORDS 4->8. Fuzzy: SKIPPED (chưa có đường tương đương an toàn; độ tương đồng đơn thuần không tái dùng bản dịch).
- Decisions / deviations / why: giữ ngưỡng 8 sau replay: 0 câu thiếu bản dịch, lỗi ghép id 4/6/7 hết, latency P50 4.38->4.46 s (n=1, không quy riêng cho L3 vì Q guard cũng đổi giữa hai lần chạy).
- Commands executed and exit status: `uv sync --locked` 0; compileall (danh sách AGENTS.md) 0; pytest 799 passed; `git diff --check` 0; không file .py > 200 dòng.
- Unit/integration test count and failures: 799 passed, 0 failed.
- Mac smoke check: NOT RUN (meeting thật, Qt UI thật, 15 phút).
- Benchmark artifacts: `benchmarks/out/replay_20261130_155246_e3a5a2b4.jsonl` (mới) vs `replay_20261130_154135_eedc02d9.jsonl` (baseline), 35 s, n=1, PRELIMINARY. Final VI P50/max 4.46/5.50 s (baseline 4.38/5.39). Đo được: spec_completed 16, asr_decode 30, fragment request 9 (baseline 12). NOT MEASURED: spec_started/committed, thời lượng Whisper tổng, phương sai (n>=3).
- Review findings P0/P1/P2 and resolution: chưa có review độc lập Phase 06.
- Risks/blocked items: (1) id 3 vẫn lặp cụm "lỗi đăng nhập. lỗi mà..." (lỗi ghép còn 1/8). (2) Cờ incomplete báo "tense added/lost" cho id 1 và 8 dù bản dịch đúng (nghi báo sai, tiếng Việt không có thì). (3) Reconcile không hủy được, có thể chặn tới 45 s. (4) Whisper +68% khi Gemma chạy cùng chưa đo dài. (5) Thứ tự final-first giữa các segment. (6) Chưa có người bản ngữ duyệt tiếng Việt. (7) Q và L3 cùng có hiệu lực nên chưa tách được tác động.
- Rollback: `git revert` từng commit L/Q; hoàn tác ngưỡng: đặt `MIN_FRAGMENT_WORDS` về 4 trong `segmentation.py`.
- Gate status / reviewer: gate PASS cho mục có bằng chứng (`reports/phase06/INT_gate.md`); chờ review độc lập và user duyệt.
- Next phase (only after gate accepted): Phase 07 only after independent review and user approval.

## Phase 06.1 log — EnViT5 engine thay TranslateGemma
- Phase / HEAD before-after / date: `8e5f907` -> `acd483b` + commit 'phase061: INT gate and progress' (`git log -1`); 2026-11-30. Push `origin/refactor/hybrid-translator`.
- Scope actually implemented: E1 engine `translation/envit5.py` (beam 1, intra 2, inter 1, offline), `setup_model`, shim ollama; E2 namespace cache theo engine, kiểm bản dịch ghép, guard lặp/thì/giờ, buffer revision; E3 runtime/UI chạy EnViT5, Start bị khóa khi thiếu model, replay không Ollama. INT: reconcile_job import envit5, bỏ 2 test Ollama HTTP.
- Commands executed and exit status: `uv sync --locked` 0; compileall (danh sách AGENTS.md) 0; pytest 821 passed; `git diff --check` 0; không file .py > 200 dòng.
- Mac smoke: ui_smoke (sự kiện ghi lại) 25 PASS. NOT RUN: BlackHole/âm thanh thật, meeting thật, 15 phút.
- Benchmark artifact: `benchmarks/out/replay_20261130_162340_72ef87bf.jsonl`, 35 s x 2 pass, n=1 PRELIMINARY: final VI P50/max 3.74/4.90 s (Gemma 4.46/5.50), final_en->final_vi P50 0.11 s (0.73), Whisper decode P50 185 ms, RSS đỉnh ~994 MiB, 0 thiếu/incomplete, pass 2 8/8 memory hit. Không tuyên bố tăng tốc tổng thể.
- Risks: dịch sai thuật ngữ IT (user chấp nhận, không glossary); không có người bản ngữ duyệt; đường tải model mới chưa kiểm chứng (NOT RUN); lời gọi CT2 không hủy được; `user_verified` mang sang giữa engine; tên sự kiện `ollama_stats` giữ.
- Rollback: `git revert` E1..E3 và `acd483b`.
- Gate status / reviewer: `reports/phase061/INT_gate.md`; chờ review độc lập và user duyệt.
- Next phase: Phase 07 chỉ sau review và user duyệt.

## Phase 07 log — Memory Management và Debug UI

- HEAD đầu vào `d3900da`, nhánh `refactor/hybrid-translator`, 2026-11-30.
- Memory View dùng chung RAM index với pipeline. SQLite/JSON/search chạy nền, có xác minh chủ động, override Preloaded, import/export và opt-in Persistent. Debug hiển thị event ASR, CT2, cache và backlog thực tế.
- Review fixes gồm pending revision fence, checksum khi warm engine, loại đường chạy benchmark Gemma gắn nhãn sai và yêu cầu xác minh khi tái dùng dữ liệu từ namespace khác. Không thêm model, semantic retrieval hay dependency.
- Gate: locked sync, compileall, **831 pytest passed**, `git diff --check`. Sau chỉnh metadata benchmark, 23 targeted tests pass. Cocoa smoke **28 PASS**. Replay M1 Pro **8/8 VI final**, 25 CT2 batches, n=1 preliminary. Chi tiết, lệnh, raw artifact và các mục NOT RUN trong `reports/phase07/INT_gate.md`.
- Rollback bằng `git revert` commit Phase 07. Dừng trước Phase 08 để independent review.

## Phase 08 log — Cleanup, model integrity, memory race fixes và final gate

- HEAD đầu vào `d2a22e4` (WIP `f12571d`), nhánh `refactor/hybrid-translator`, 2026-11-30.
- Scope: xóa đường Copilot/Context/Knowledge/Meeting không dùng, adapter cũ và dependency thừa; xác minh SHA-256 cho EnViT5 (4 file) và Whisper (2 file) + nâng cấp manifest offline cho bản EnViT5 hiện có; fence commit/edit/delete/import SQLite; Debug ghi mẫu Whisper P50/P95 thật; sửa `benchmarks/replay_check.py` bắt artifact chưa kết thúc, event `incomplete`/`skipped` và sai số final từng pass.
- Gate & tests: clean env `uv sync --locked` (42 dists), `compileall`, **833 pytest passed** (tái dùng từ `f12571d`, không sửa production code sau đó), targeted regression `tests/test_replay_check.py` + `tests/test_phase03_replay_check.py` **16 passed**, `ui_imports_check` PASS, Cocoa smoke **31 PASS**, `git diff --check` PASS, mọi file `.py` <= 200 dòng.
- Hardware replay (M1 Pro, AC, offline `HF_HUB_OFFLINE=1`):
  - Unseen 1-pass (`replay_20261130_165126_a94ffbca.jsonl`, `43.40 s`): Whisper P50/P95 `191.6/224.7 ms`, EnViT5 P50/P95 `131.5/177.0 ms`, `speech_end(at)→final_vi` P50/P95 `166.6/194.8 ms`, `0/33` cache hit, `25` engine calls (`16` spec, `9` frag), replay RSS đỉnh `1086.28 MiB`, backlog max `7/0`, `0` missing/incomplete/cancelled/dropped.
  - Repeated-cache 24-pass soak (`replay_20261130_165212_e4c22361.jsonl`, `936.09 s` / `15m36s`, `ended=True`): Whisper P50/P95 `190.3/221.7 ms`, EnViT5 P50/P95 `123.1/169.4 ms`, `speech_end(at)→final_vi` P50/P95 `0.7/1.6 ms` (184/192 `session_exact` hit), `399` engine calls (`390` spec, `9` frag), replay RSS đỉnh `1377.42 MiB` (không phải RSS của app PySide6), backlog max `50/0`, `0` missing/incomplete/cancelled/dropped.
- NOT RUN / BLOCKED: BlackHole live capture & cuộc gọi Teams thật (NOT RUN); live PySide6 app RSS (NOT RUN); `--speak` tiếng Việt (BLOCKED, máy chưa cài giọng VI); duyệt tiếng Việt bởi người bản ngữ (NOT RUN).
- Rollback: `git revert` commit Phase 08 trên `refactor/hybrid-translator` hoặc worktree tại `d2a22e4`; bản backup EnViT5 cũ giữ tại `~/Library/Application Support/mac-live-translator/models/envit5-ct2-int8.backup-t737zlf0/model`. Dừng sau Phase 08 chờ independent review.

## Phase 06.2 log — A correctness, B logging, C ASR tuning, INT gate

- HEAD đầu vào `8975ee4`, nhánh `refactor/hybrid-translator`, 2026-12-02. Commit A `ba2972c`, B `8722879`, C `b1be0eb` `36c3f2d` `f9459dc` `10423f5` `4e7068c`. Báo cáo: `reports/phase062/{A_correctness,B_logging,C_asr_tuning,INT_gate}.md`.
- Thay đổi: A một VI partial cho mỗi text, caption draft ổn định, final dịch cả câu một lần, guard PMs, job id. B `session_end` luôn ghi cuối, `caption_applied`, id tương quan. C decode interval 0.75->0.5 s GIỮ, min audio 0.7->0.5 s GIỮ, cắt segment dài sau 4 s khi lặng 0.3 s GIỮ, nhãn `boundary` natural/forced trên speech_end và english_final; punct silence 0.55->0.35 và normal silence 0.85->0.6 HOÀN TÁC.
- Đo (n=1 mỗi bên, PRELIMINARY, meeting_01.wav, memory ON, 1 pass, 8975ee4 vs 4e7068c): VI partial trùng 25/50 -> 0/29; first VI P50 2.01 -> 1.49 s; voiced end->final VI P50/max 0.96/1.23 -> 0.94/1.21 s; Whisper decode 30 -> 39 lần (P50 193 -> 192 ms); EnViT5 25 -> 32 call; RSS 850 -> 983 MiB. 8/8 câu, 0 incomplete.
- Gate: sync, compileall, 858 pytest passed, diff --check 0, không file .py > 200 dòng, không gọi cloud.
- NOT RUN/NOT MEASURED: soak, replay thật với SessionLogger, caption_applied trong replay, tách draft/fragment/final, audio họp thật (fixture là TTS).
- Giới hạn còn lại: final hai câu có thể mất một câu và hiện incomplete; code fragment reconcile* còn nhưng không dùng (đề xuất xóa); SIGKILL không có session_end; memory lookup event thiếu segment id; thay đổi cùng lúc nên không quy riêng từng phần.
- Rollback: `git revert` ba2972c..4e7068c và commit INT.
- Next: Phase tiếp theo chỉ sau review độc lập và user duyệt.
