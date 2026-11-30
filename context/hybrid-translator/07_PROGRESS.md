# Progress tracker — cập nhật mỗi phase

Baseline tham chiếu: `fcf33102a6878f55739e6f90eb31e4db97766f6d`. Current HEAD: chưa xác nhận local. Feature branch: chưa tạo bởi bộ context. Tất cả status bên dưới là **NOT STARTED**, chưa có test/benchmark thực tế.

| Phase | Scope | Status | Evidence / commit | Review |
|---|---|---|---|---|
| 01 | Audit + baseline benchmark | NOT STARTED | — | — |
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
