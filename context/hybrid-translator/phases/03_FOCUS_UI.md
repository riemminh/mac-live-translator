# Phase 03 — Focus/Mini/History UI
**Goal:** Usable meeting 1-1 UI early; no large dashboard.

Tasks:
- Use 03_UI_SPEC, retain PySide6. Replace composition in gui/window.py, top_bar, translation_panel/vietsub_view as appropriate. Focus default, Mini floating, History, basic settings (audio, EN, font, pin, opacity, engine, persistent opt-in). No context/Copilot visible or initialized in new path. Do not delete old packages yet.
- Refactor subtitle_state and translation_events keyed by generation/segment/revision. Pair EN/VI; stable region; old final updates history only; draft never marked confirmed. Freeze/Resume without pausing pipeline; incremental history, follow bottom unless user scrolled away.
- Display real loading/listening/stopping/error, start/stop, selected audio devices, actual source tier only when debug enabled. Coalesce drafts and bound drain; final events reliable. Keep UI view switching independent of session.

Gate checklist:
- [ ] Focus UI opens default, min/resize, VI/EN font, hide EN, Mini/Pin, opacity, history search/copy.
- [ ] Freeze/resume and auto-scroll work; no focus stealing or restart on view changes.
- [ ] Unit state tests: stale generation/revision, out-of-order final, correct EN/VI pair, error survives stopped.
- [ ] Mac actual UI smoke with playback + meeting side-by-side, no cloud traffic; NOT RUN if unavailable.
- [ ] No orphan widgets accessed by events, no dependency deletions yet; compile/test/diff check.
- [ ] Update progress + capture screenshots on Mac if possible, no mock represented as screenshot.

Prompt: Implement Phase 03 UI only using actual pipeline events. Focus and Mini first, History second. Keep existing audio/engine contract, no Copilot or simulated metrics.
