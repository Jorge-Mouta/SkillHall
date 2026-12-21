---
name: mobile-ux-ergonomics-auditor
description: Audit mobile web and responsive app UIs (.html, .css, .tsx, .jsx) for touch ergonomics including tap targets smaller than 44px, zoom-disabling viewport meta tags, missing safe-area insets on fixed bottom bars, sub-16px form inputs causing iOS auto-zoom, hover-only critical controls, and fixed-width containers causing 390px horizontal overflow. Use when reviewing responsive pages, mobile web apps, or touch interactions before launch. Do not use for auditing native Android/iOS manifest permissions or store rejection rules, designing OKLCH color token palettes, auditing desktop programmatic SEO sitemaps, or writing backend API routes.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "mobile,ux,touch,ergonomics,responsive,viewport,safe-area"
  status: "VERIFIED"
---

# mobile-ux-ergonomics-auditor

Audit mobile web and responsive UI source files (`.html`, `.css`, `.tsx`, `.jsx`) for concrete touch-ergonomics, viewport, zoom, safe-area, and narrow-viewport overflow defects. Produce deterministic findings anchored to exact `file:line` locations, separating statically verified issues from runtime device checks.

## Inputs Expected

- Target HTML, CSS, TSX, or JSX file(s) or directory (`<target>`).
- Optional target mobile viewport width (`--viewport-width`, default `390` px) and minimum explicit tap dimension (`--min-tap-px`, default `36` px).
- Optional runtime screenshots, computed styles, or device notes if available.

## Abstract Capability Contract

- `list_workspace`: enumerate target UI files while skipping build caches and dependencies.
- `read_target`: inspect HTML viewport metadata, CSS rules, inline styles, and component touch affordances read-only.
- `run_verifier`: execute `scripts/audit_mobile_ux.py` in `--dry-run` or strict mode for deterministic static checks.
- `verify_state`: confirm exact `file:line` citations, raw verifier JSON output, and exit codes before issuing a verdict.
- `emit_report`: emit a prioritized mobile UX audit verdict (`PASS`, `NEEDS-FIX`, `BLOCKED`) with minimal fixes and runtime device follow-ups.

## Execution Protocol

1. Load `references/mobile-ergonomics-spec.md` for threshold criteria (`44x44px` target ideal, `36px` explicit warning floor, `16px` iOS input font floor, `env(safe-area-inset-bottom)`, `390px` overflow rules, and hover-only control checks).
2. Run the deterministic static verifier first via `run_verifier`:
   - `python scripts/audit_mobile_ux.py <target> --dry-run --format json`
   - Pass `--viewport-width <int>` (default `390`), `--min-tap-px <int>` (default `36`), or `--ignore <csv>` only when project conventions require custom limits.
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_mobile_ux.py <target> --format json`.
3. Inspect findings and check `.tsx`/`.jsx`/CSS patterns that require semantic review beyond regex/parser rules:
   - **Viewport & zoom (`CRITICAL`)**: missing `<meta name="viewport">` in full HTML documents, or zoom locks (`user-scalable=no`, `maximum-scale=1`).
   - **Tap targets (`MODERATE`)**: explicit `width`/`height` below `36px` without compensating padding or `min-width`/`min-height`; note `44x44px` as the recommended ergonomic target.
   - **iOS input auto-zoom (`MODERATE`)**: `<input>`, `<select>`, or `<textarea>` with `font-size < 16px` (`< 1rem`).
   - **Safe-area insets (`MODERATE`)**: `position: fixed; bottom: 0` bars missing `env(safe-area-inset-bottom)`.
   - **Horizontal overflow (`MODERATE`)**: hardcoded `width` or `min-width` exceeding `390px` without `max-width: 100%` or horizontal scroll containment.
   - **Hover-only controls (manual review)**: critical actions revealed only on `:hover` or `onMouseEnter` without touch/focus activation.
4. Keep the audit read-only; emit minimal, copy-ready HTML/CSS/TSX replacements without modifying project files unless requested.
5. List dynamic behaviors that static inspection cannot prove (momentum scroll jank, real notch rendering, soft-keyboard occlusion, pinch-zoom fluidity) under `Needs Real-Device Check`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt fabricated conclusions instead of guessing when:

1. **No UI source supplied**: No `.html`, `.css`, `.tsx`, or `.jsx` files, directory path, or markup snippet is provided to inspect.
2. **Static vs. runtime boundary**: Never claim real-device tap accuracy, virtual-keyboard clearance, or computed layout pass rates from static files alone. Flag those explicitly under `Needs Real-Device Check`.
3. **Unrequested mutations**: Never modify source files during an audit-only request; emit minimal patch snippets instead.
4. **Native-app scope mismatch**: Requests targeting native Android/iOS manifest permissions, Xcode storyboards, or App Store / Play Store rejection policies fall outside mobile web ergonomics.
5. **Post-compaction drift**: After compaction or lost session state during a multi-file audit, stop before emitting a final verdict until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/mobile-ergonomics-spec.md` manually against the supplied files, print `python scripts/audit_mobile_ux.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or truncated CSS:** Audit one file or component per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file:line> | ISSUE: <short text> | FIX: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction during a multi-page audit, re-anchor via `read_target` on the target viewport metadata, stylesheet rules, and latest saved verifier JSON output on disk before summarizing final counts.

## Output Contract

```markdown
## Mobile UX Ergonomics Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Target viewport: `390px` (or configured width)
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Minimal Fix |
| :--- | :--- | :--- | :--- | :--- |

### Needs Real-Device Check
- Soft-keyboard overlap, safe-area inset hardware rendering, pinch-zoom fluidity, and gesture conflicts.

### Escalations & Gaps
- Any `[ESCALATE]` items, skipped files, or manual hover-only checks.
```

## Gotchas

- `maximum-scale=1` blocks pinch-to-zoom on Android and older Safari even without `user-scalable=no`; treat both as `CRITICAL` accessibility and ergonomics defects.
- Visually hidden (`sr-only`) helpers use `width: 1px; height: 1px` with `clip` or `overflow: hidden`; do not flag them as undersized tap targets.
- Desktop `@media (min-width: 768px)` rules commonly set `width: 960px` or `1200px`; only flag wide pixel widths that apply at narrow mobile widths.
- Setting `font-size: 16px` on form controls stops iOS Safari auto-zoom on focus without disabling user pinch zoom.
- Fixed bottom navigation bars need `padding-bottom: calc(var(--base-pad) + env(safe-area-inset-bottom))` paired with `viewport-fit=cover` in the viewport meta tag.
