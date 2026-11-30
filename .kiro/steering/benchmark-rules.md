---
inclusion: always
---
# Benchmark Rules

Metric definitions, matrix and gate template: `context/hybrid-translator/05_BENCHMARK.md`.

- Target hardware: Apple M1 Pro, 16GB RAM.
- Run only one inference benchmark at a time across all workers.
- Preserve existing raw artifacts in `benchmarks/out/`. Never delete them.
- Compare using the same dataset and configuration.
- Separate cold and warm runs. Separate repeated and unseen inputs.
- Measure real latency, not simulated results.
- Benchmark only when relevant to the current phase. Do not run the 15-minute stress test in every phase.
- Reviewers reuse existing artifacts unless the code under test changed.
- Record unavailable measurements as NOT RUN with the reason.
- Never claim performance gains without evidence.
