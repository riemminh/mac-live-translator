---
trigger: always_on
---

# Coding and privacy

- Simple → Correct → Maintainable → Optimize Later. Read the relevant source and reuse code and verified findings from `context/hybrid-translator/07_PROGRESS.md`. Preserve audio/ASR behavior. Check the import graph before deleting code.
- Use CPython 3.12 and `uv.lock`. Keep handwritten Python files within 200 physical lines. Use clear type annotations, small functions and dataclasses where appropriate.
- Keep inference offline. Persist translation memory only after explicit opt-in. Production persistence requires user verification. No automatic transcript or audio files. Preserve all user data, settings and model caches during source cleanup. Never print secrets.
- Work within the accepted phase on `refactor/hybrid-translator`. Stage files by name. Keep local user changes intact and wait for independent review before moving phases or merging.
