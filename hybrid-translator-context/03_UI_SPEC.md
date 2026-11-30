# UI spec — Meeting 1-1 first

Keep native PySide6. Focus mode default, dark neutral theme, high contrast, Vietnamese primary, EN secondary. No Claude, document cards, summarization or answer suggestions in target UI. All numbers below are design defaults, not measurements.

## Focus (default 680×440; aim min 420×250, verify actual Qt size hints)
```
┌─────────────────────────────────────────────────────────┐
│ Mac Live Translator                 [Mini] [Pin] [⚙]   │
│ ● Đang nghe · EN → VI · Local         [Start / Stop]   │
├─────────────────────────────────────────────────────────┤
│                                                        │
│  Bạn có thể giải thích cách bạn xử lý                    │
│  vấn đề này trong dự án gần đây không?                   │
│                                                        │
│  Could you explain how you handled this issue          │
│  in your recent project?                               │
│                                    Stable / Final      │
├─────────────────────────────────────────────────────────┤
│ CÂU TRƯỚC                                               │
│ Bây giờ chúng ta sẽ nói về kinh nghiệm của bạn.          │
│ ...                                                    │
├─────────────────────────────────────────────────────────┤
│ [Freeze] [Ẩn EN] [History]               [Debug ▸]     │
└─────────────────────────────────────────────────────────┘
```
24–28px VI, 14–15px EN, 13–16px recent. Fixed sensible caption region / word-wrap / scroll for long utterances (never crop critical words); no resize flicker. Default hide debug and source badges; when Debug enabled show actual tier and metrics, not synthetic data. Provisional label and subtle color, stable label, final label; accessible without color. Status states idle/loading/listening/stopping/stopped/error; error remains visible until acknowledged/restart, no hidden error.

## Mini (floating)
```
┌──────────────────────────────────────────┐
│ ● Local                     [Pin] [↗]   │
│ Bạn có thể giải thích vấn đề này không?    │
│ Could you explain this issue?            │
└──────────────────────────────────────────┘
```
Target ~420×130 adjustable, larger if needed. Always-on-top toggle, opacity with readable minimum, optional EN, drag/resize, return Focus. No new capture instance, no audio restart. Avoid covering video call controls; no forced always-on-top, do not steal keyboard focus on updates. macOS fullscreen behavior verify manually; no promise overlay across Spaces.

## History
```
[‹ Focus]  History             [Search…] [EN|VI|Both]
00:10  Bạn có thể giới thiệu bản thân không?   [Copy]
       Could you introduce yourself?
00:24  Bây giờ chúng ta sẽ nói về kinh nghiệm…
       Now let's talk about your experience…
                                [Jump to latest]
```
Chronological rows, incremental append/update by segment. No whole transcript `setPlainText` per event. Auto-scroll only if near bottom; when reading old content show new count + jump. Freeze freezes visual selection only; processing continues, on resume jump to newest consistent pair. History final only (optional clearly labeled pending row). Bounded RAM history; if limit reached show oldest removed. Clear on session reset; optional explicit export separate from memory, not default persistence.

## Memory view (not hot path)
Tabs Session/Persistent/Preloaded; count + search; EN/VI, provenance, hit count, verified status, scope. Actions edit/delete (mark user-verified only when user confirms edit), import/export, clear with confirmation. Preloaded read-only, allow copy override as user entry. Persistent toggle OFF by default, explain what data saved; DB deletion button. Settings for domains and caps. Loading/search asynchronous; no per-token refresh.

## Settings
- Audio Input (BlackHole), Output (physical headphones), routing diagnostics; actual system Multi-Output requirement. Start disabled if invalid; visible errors. Preserve device names/identity, not stale indices. Disable model/device edits during active run or stage changes for next run.
- Translation: Hybrid, LLM-only baseline, Fast-only diagnostic only if installed. Model name/version and availability, warm-up state. Preloaded domain switches. Persistent opt-in. Fast preview.
- Font size, EN visible, always-on-top, opacity (Mini), Debug; preferences may persist separately, no transcript.
- Advanced model/latency tuning hidden, no arbitrary unsupported sliders on main window.

## Debug drawer (default closed)
Actual source tier, last ASR decode ms, first VI received/rendered, final latency, queue age/backlog, hit counts/rates, LLM calls, cancellation/drops, P50/P95 sample counts. Missing = `—`, never `0`. CPU/GPU/RAM only if measurable; label scope. Refresh at 2–4 Hz, not token rate.

## Event/state correctness
One session generation; state keyed by segment ID + revision, no global `current_id` shared across EN and VI. Pair EN to VI's source segment/revision (if current EN newer, show it separately as pending, never as translation source). Draft replace same row, confirmed only on final. Old final enters history if still valid but must not replace newer live; stale same-ID revision discarded. On cancel clear only matching provisional; leave latest valid final. On Stop clear transient status, preserve last history until next Start. Mark actual UI application/render callback (approx paint if measured; name metric accurately). Bounded UI drain, coalesce drafts, reliable terminal events. Do not trigger cloud actions or threads from UI.

## UI acceptance
- Resize small/large, text legible, no clipping or scroll jitter; actual Teams/Meet window side-by-side on Mac.
- Start/Stop/restart, invalid routing/model, error retention; 15-min playback no freeze.
- EN toggle, font, Mini/Focus transition, Pin, Freeze/Resume, history follow behavior all work without pipeline restart.
- Old generation/revision test; old final doesn't replace latest live; history pair correct.
- Debug off by default; no fake data. No Claude API key, no cloud network calls.
