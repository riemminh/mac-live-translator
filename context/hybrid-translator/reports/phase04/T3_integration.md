# P04-T3 Integration: Exact -> Preloaded -> Template -> LLM

Branch `refactor/hybrid-translator`, base 8212794. Commit: see end. Not pushed.

## Status per item
| # | Item | Status |
|---|---|---|
| 1 | Lookup chain with short-circuit, all consumers | DONE (limits below) |
| 2 | Domain settings + namespace versioning + Settings UI | DONE |
| 3 | Tier metrics (events, snapshot, drawer) | DONE (english_final has no tier, see limits) |
| 4 | Safety carry-over | DONE |
| 5 | Existing tests green | DONE: 520 passed |

## Lookup chain
```
TranslationMemory.lookup(text, ctx, kinds, chain=None)
  1 exact (session/persistent) rank >= guard_checked (user_verified, imports) -> return
  2 preloaded  (Chain.lookup)  tier preloaded_exact   [curated scope "*", any length]
  3 template   (match_template + check_quality)  tier template  [NOT ambiguous text only]
  4 exact model_generated (weak)                  -> return
  5 None -> caller calls the LLM
```
Chain (2,3) runs only when `chain` is true. Default: `kinds == ("full",)` (finalize, reconcile_job). Fragment job: `chain = fragment text == final_english` (whole sentence only; mid-sentence fragments stay exact-only). Speculative draft: `chain = text ends with . ? !`. Chain hits are read-only: never `commit`ted, never persisted, not cached in session RAM. `commit` already requires tier == llm, so stitched/hit finals never become "full".

## Namespace / versioning (`memory/versioning.py`)
`Key.policy` (int) = `namespace_policy(template_version:domains, preloaded.version)`. Both tiers off = `POLICY_VERSION` (1, legacy, old tests/DB unchanged). Otherwise sha256 of `POLICY_VERSION|t=..|p=..`, 48 bits. `preloaded.version` already lists enabled domains and pack versions. A change of template set version, a domain toggle, a pack bump or POLICY_VERSION gives a new number: old session/persistent entries miss. `PersistentMemory(policy=...)` loads only rows of its namespace; other rows stay on disk (test: kept, and reachable again with the old chain). `exchange` import uses `memory.policy`.

## Config (`config.py`)
`memory_domains: tuple = (daily, interview, workplace, software)`, `memory_templates: bool = True`, `memory_preloaded: bool = True`. `memory_persistent` stays False. Settings: `gui/domain_prefs.py` (4 domain checkboxes + templates + preloaded), values `memory_domains/memory_templates/memory_preloaded`, saved as QSettings UI prefs, locked via `set_running` (staged for next Start), mapped in `run_config.build_config`. Load failure of a pack or the template file disables only that tier and emits a non-fatal `error`.

## Tier metrics
`vietnamese_partial/final` carry `tier` in {session_exact, persistent_exact, preloaded_exact, template, llm} plus `template_id` / `pack_domain` for chain hits. `MetricsModel.tier_stats()`: per-tier finals, `total`, `llm_calls`, `hit_rate = non-llm / finals` (None = N/A). Debug drawer line "Nguồn dịch: ...". Stitched fragments: `combine_tiers` (any llm -> llm).

## Files (lines)
New: `memory/chain.py` 83, `memory/versioning.py` 19, `gui/domain_prefs.py` 50, tests `test_phase04_int_{chain 151,jobs 72,ui 80}.py`.
Edited: `memory/engine.py` 189, `persistent.py`, `exchange.py`, `config.py`, `translation/{worker_jobs 168,reconcile,speculative_worker,models}.py`, `gui/{settings_panel 184,run_config,debug_drawer}.py`, `gui/state/metrics.py`. No legacy test edited. All files <= 200 lines.

## Commands
| command | result |
|---|---|
| `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q tests/test_memory_*.py tests/test_phase021_*.py tests/test_preflight_*.py tests/test_phase03_*.py tests/test_phase04_*.py` | exit 0, 520 passed |
| `uv run --locked python -m compileall -q <AGENTS.md list>` | exit 0 |
| `git diff --check` | exit 0 |
Not run: full suite, benchmarks, inference, hardware.

## Tests (28 new) and pre-change check
With `mac_live_translator/` stashed to 8212794: 24 of 28 fail (4 negative cases pass: they correctly expect None). Covers: preloaded/template tiers; 3 AM vs 3 PM, 15 vs 50, negation and subject near-misses (`I can't hear you` vs `I can hear you`, `We can't deploy today`) never return a neighbour; ambiguous 4-word `We need 15 days.` goes to LLM; user_verified beats preloaded and template; weak model output loses to template; switches/domains off and on; old namespace misses but rows kept, old chain hits again; chain hits never in SQLite and survive `clear_persistent`; fragment job whole vs mid-sentence; finalize once; cancelled segment emits nothing; speculative only for finished-looking text; metrics/drawer/settings/run_config.

## Limits
- Templates skip texts the scope rule marks ambiguous (<= 4 words or reply start), as asked. This disables short templates such as `We need {number} {unit}.` (4 words). Decision for conductor: allow templates for short non-reply texts.
- Preloaded applies to short phrases too (curated scope `*`, T2 design); this departs from the brief's blanket "ambiguous" wording. User_verified still wins.
- `reconcile_job` path loses `template_id/pack_domain` (not my file); tier is right.
- `english_final` is emitted before translation, so it has no tier; the tier is on the Vietnamese events.
- A version bump also hides user_verified rows of the old namespace (by design; they stay on disk).
- Hit rate counts finals, not LLM request attempts (fragments); `llm_calls` = finals sourced by llm.
- Real Qt run, Ollama, hardware: not run.
Commit: 4d4622d
