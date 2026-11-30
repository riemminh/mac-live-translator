---
trigger: model_decision
description: Benchmark metric definitions, warm/cold run rules, artifact handling, and progress/phase report requirements.
---

# Benchmarks and reports

- Use `context/hybrid-translator/05_BENCHMARK.md` for metric definitions. Run one inference benchmark at a time. Reuse comparable baseline evidence and run soak only where required. Keep cold and warm results, and repeated and unseen input, separate. Use at least three warm runs for performance qualification and label single runs preliminary.
- Print progress and write partial output incrementally. Preserve raw artifacts in git-ignored `benchmarks/out/`. Use measured values and name the timing boundaries. Report unsupported or unrun checks as NOT RUN or BLOCKED with the reason.
- Update `07_PROGRESS.md` and the phase report with scope, files, commands, measured results, limitations and rollback. Hardware claims require an actual macOS run. Keep historical reports with their original provenance.
