---
inclusion: always
---
# Coding Rules

Hard limits (200-line files, Python 3.12 + uv, privacy, branch) are defined in `AGENTS.md`. This file only adds working rules.

- Simple → Correct → Maintainable → Optimize Later.
- Read relevant source before modifying. Reuse existing logic and verified findings in `context/hybrid-translator/07_PROGRESS.md` instead of re-auditing.
- Avoid unnecessary abstractions.
- Preserve working audio and ASR behavior.
- Stay inside the current phase. Do not implement unapproved phases.
- No cloud APIs in the application.
- Do not delete legacy code before dependency review (`04_CLEANUP.md`).
- Never modify `main` directly. Work on `refactor/hybrid-translator`; stage files by name.
