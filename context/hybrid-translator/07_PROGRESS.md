# Progress tracker — cập nhật mỗi phase

Baseline tham chiếu: `fcf33102a6878f55739e6f90eb31e4db97766f6d`. Current HEAD: `ca42764` lúc bắt đầu Phase 02 Step 1 (xem `git rev-parse HEAD`). Feature branch: `refactor/hybrid-translator`. Phase 01 vẫn **BLOCKED-HARDWARE**; Phase 02+ NOT STARTED. Chưa chạy (Phase 01): 15 phút replay/soak, CPU/GPU/RSS, kiểm tra route BlackHole→Multi-Output thật, UI smoke. Đã chạy ở Step 1: text baseline cold n=5, 1 smoke replay 35 s (xem `reports/phase02/S1_close_gaps.md`).

| Phase | Scope | Status | Evidence / commit | Review |
|---|---|---|---|---|
| 01 | Audit + baseline benchmark | BLOCKED-HARDWARE | `context/hybrid-translator/reports/phase01/W1_source_audit.md`, `W2_perf_baseline.md`, `W3_ui_arch_audit.md`, `W4_verification.md` | W4 verdict BLOCKED-HARDWARE; chờ user |
| 02 | Lifecycle safety + exact memory | NOT STARTED | — | — |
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
