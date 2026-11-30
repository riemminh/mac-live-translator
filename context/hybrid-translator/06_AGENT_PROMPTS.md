# Prompts dùng với Claude Code / Codex / Kiro

Đặt folder tại `context/hybrid-translator/`. Dùng từng prompt riêng, không paste cả spec vào mỗi lượt nếu agent có thể đọc file. Nếu đổi vị trí folder, sửa path trong prompt.

## START — chạy 1 lần
```text
Đọc toàn bộ context/hybrid-translator/00_START_HERE.md và các file được dẫn, AGENTS.md, 07_PROGRESS.md. Review toàn bộ source code thật tại HEAD hiện tại, đối chiếu baseline SHA, cập nhật các giả định sai trong context với evidence file:line. Không reset code của tôi. Tạo feature branch riêng nếu working tree sạch. Mục tiêu local-only EN→VI, Focus UI cho meeting 1-1, correctness trước latency. Chỉ thực hiện Phase 01 trong phases/, chạy verification thật, ghi kết quả/command/blocker vào 07_PROGRESS.md. Không tự chuyển phase. Không bịa benchmark, không dùng cloud, không xóa file khi chưa qua cleanup gate.
```

## IMPLEMENT NEXT — sau khi phase trước pass
```text
Đọc AGENTS.md, context/hybrid-translator/00_START_HERE.md, 02_ARCHITECTURE.md, 03_UI_SPEC.md, 04_CLEANUP.md, 05_BENCHMARK.md và 07_PROGRESS.md. Chọn đúng phase đầu tiên chưa hoàn tất; đọc file phase tương ứng. Review code và diff hiện tại trước khi implement. Chỉ làm scope của phase này; reuse code hiện có, ≤200 dòng/file Python viết tay, Python 3.12 + uv. Viết test theo gate, chạy test thật, compileall và git diff --check. Ghi file changes, commands/results, limitations, rollback và status vào 07_PROGRESS.md. Dừng sau phase để tôi review. Nếu gate fail, sửa trong scope hoặc báo BLOCKED; không đánh dấu pass, không chuyển phase.
```

## REVIEW — dùng agent/lượt khác nếu có thể
```text
Review diff phase vừa implement dựa trên context/hybrid-translator/ và actual source. Đọc 07_PROGRESS.md, phase spec, AGENTS.md; kiểm tra git diff và test thực tế. Tập trung P0 correctness, privacy, stale revision/session, cancellation, queue/backpressure, final-only persist, regression audio/ASR/CLI và UI. Với mỗi finding ghi severity P0/P1/P2, file:line, reproduction, expected vs actual, suggested fix. Kiểm tra số liệu benchmark có cùng workload và không giả lập. Chạy lại test/gate liên quan. Kết luận PASS/FAIL/BLOCKED-HARDWARE có lý do. Không sửa code khi đang review; không tự chuyển phase.
```

## FIX FINDINGS
```text
Chỉ sửa findings đã xác nhận của phase hiện tại, ưu tiên P0 rồi P1. Không mở rộng scope hoặc thay model tùy ý. Thêm regression test cho từng lỗi; chạy lại gate và cập nhật 07_PROGRESS.md với bằng chứng. Nếu không thể test hardware, ghi BLOCKED-HARDWARE. Dừng để review lại.
```

## CLEANUP REVIEW — trước khi xóa file
```text
Đọc 04_CLEANUP.md. Đối chiếu từng candidate với tree thật, imports, __init__, dynamic imports, CLI, docs, dependency lock và test. Chỉ xóa file đã có replacement hoặc confirmed dead code; giữ audio/device diagnostics. Không xóa .env hoặc dữ liệu user. Liệt kê file xóa và lý do; chạy import smoke, full tests, compileall, uv sync --locked, git diff --check và macOS smoke nếu có. Cập nhật README/AGENTS để chỉ còn scope mới, không giữ spec mâu thuẫn. Không merge main.
```

## FINAL REVIEW
```text
Review toàn bộ feature branch so với baseline. Chạy full correctness suite và benchmark matrix trên cùng hardware/input; tách cold/warm, repeated/unseen, text/audio. Báo từng phase PASS/FAIL/BLOCKED, list file thêm/sửa/xóa, evidence test, metrics P50/P95 và quality/coverage, privacy check, remaining risks, cách run, rollback. Không claim nhanh hơn nếu chưa đo; không merge main trước khi tôi đồng ý. Nếu hardware không có, cung cấp lệnh runner chính xác và ghi kết quả NOT RUN.
```
