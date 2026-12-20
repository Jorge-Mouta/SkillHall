---
name: ui-craft-details
description: Engineer component-level tactile UI craft for developer tools and web apps across button hierarchy, single-focal-CTA discipline, specular surface highlights, six interactive states, underline tabs, self-hosted variable typography, and optically scaled SVG icon systems. Use when refining buttons, hover/active/focus-visible states, card dividers, command bar scroll fades, variable .woff2 font loading, or icon stroke alignment. Do not use for high-level page wireframing, full OKLCH brand palette creation, custom brand logo drawing, or backend API engineering.
license: MIT
metadata:
  version: "1.1.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "buttons,highlights,icons,fonts,micro-interactions,ui-craft"
  status: "VERIFIED"
---

# ui-craft-details

Engineer crisp, tactile component-level UI craft across buttons, surface
highlights, interactive states, underline tabs, self-hosted variable `.woff2`
typography, and optically scaled inline SVG iconography. Ground rules in
proven developer-tool standards (Linear, Vercel Geist, Radix UI, WCAG 2.2,
Inter/JetBrains Mono, and Lucide/Tabler craft norms).

Scope boundaries: delegate high-level page wireframing to
`ui-architecture-designer`, full OKLCH brand palette creation to
`web-color-architect`, custom brand logo drawing to `svg-logo-designer`, and
page-level anti-slop HTML/XSS refactoring to `anti-slop-frontend-builder`.

## Inputs Expected

- Target static site or component directory containing HTML, CSS, and font assets (default `site`).
- Supported theme modes (dark and light) and existing CSS custom properties.
- Target interactive components: buttons, tabs, command bars, inputs, and inline icons.
- Self-hosted font asset directory and open-source license file (`OFL.txt`).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML, CSS, SVG icon, and local `.woff2` font files.
- `read_target`: inspect button rules, interactive states, `@font-face` blocks, and inline icon slots.
- `search_corpus`: locate competing primary fills, nested borders, external CDNs, and Unicode glyphs in icon slots.
- `run_verifier`: execute `scripts/audit_ui_craft.py` and capture raw structured output.
- `propose_diff`: draft minimal CSS and markup refinements preserving declared theme tokens.
- `verify_state`: confirm zero `CRITICAL` findings, valid `.woff2` binaries, and intact focus states.
- `emit_report`: deliver the structured UI craft audit and refinement report.

## Execution Protocol

1. Load `references/ui-craft-spec.md` before modifying buttons, surface
   highlights, typography tracking, or icon stroke weights.
2. Enforce **Button Hierarchy and Single-Focal-CTA Discipline**:
   - Limit solid **Primary** CTA fills to **1 per visual zone** so navigation,
     hero, tabs, and pills never compete in the same saturated brand fill.
   - Prefer crisp **high-contrast monochrome Primary buttons** in developer
     tools (`#fafafa`/`#ededed` bg with `#090c12` text in dark mode; `#0f172a`
     bg with `#ffffff` text in light mode) topped with an overhead specular
     highlight (`inset 0 1px 0 rgba(255,255,255,0.2)`), reserving brand accent
     fills strictly for rare focal moments.
   - Style **Secondary** buttons with translucent layering
     (`rgba(255,255,255,0.04)` to `0.08` hover) and 1px specular borders
     (`rgba(255,255,255,0.09)` to `0.18` hover), **Ghost** buttons as
     transparent-to-tint, and **Destructive** actions as muted-red tint.
   - Implement all **6 interactive states**: Default, Hover (subtle opacity or
     border notch, never jarring hue swaps), Active (`transform: scale(0.985)`),
     Focus-Visible (WCAG 2.2 two-color 2px offset ring
     `0 0 0 2px var(--bg), 0 0 0 4px var(--focus)`), Disabled (`aria-disabled`
     with readable muted contrast), and Loading/Copied feedback.
3. Enforce **Surface Highlights and Anti-Nested-Box Discipline**:
   - Replace triple-nested rounded borders (`card > inner-box > pill-wrap > button`)
     with tonal surface steps, 1px hairline dividers (`border-bottom`), and
     subtle overhead specular highlights (`inset 0 1px 0 rgba(255,255,255,0.06)`).
   - Use crisp **underline tabs** (`border-bottom: 2px solid var(--text)`) inside
     card headers rather than bulky nested pill boxes competing with the CTA.
   - Apply smooth horizontal edge fade masks (`mask-image: linear-gradient(...)`)
     on scrollable single-line command bars so long strings never clip harshly
     against copy controls.
4. Enforce **Zero-Shift View Switchers & Dual-Cue Active Signaling**:
   - Anchor primary mode switchers (`Skills | Bundles`, `Grid | Table`) on the
     **left** edge or inside a `flex-shrink: 0` slot so opposite-side control
     changes cause **0px jump** (`|dx| <= 1px, |dy| <= 1px`), and keep active
     `font-weight` constant to prevent horizontal reflow.
   - Ban muddy gray-on-gray and `opacity`-only active states. Selected
     segments/tabs MUST combine **>= 2 cues**: clear contrast/accent fill,
     border, or `::after` indicator (`>= 3:1` vs. track) plus high-contrast
     text, icon tint, checkmark, or elevated capsule shadow.
   - Preserve a 4-tier action hierarchy: **Solid Hero Primary** ->
     **Brand-Tinted Card Primary** (`--brand-soft`/`--brand-border`/`--brand-text`)
     -> **Specular Secondary** -> **Ghost Icon**.
5. Enforce **Self-Hosted Variable `.woff2` Typography**:
   - Pair a self-hosted variable UI sans (`Inter` or `Geist`) with a variable
     monospace (`JetBrains Mono`) via `@font-face` (`font-display: swap`,
     relative local paths, zero external CDNs, bundled `OFL.txt` license).
   - Apply fluid optical tracking (`-0.03em` display H1, `-0.006em` body,
     `-0.015em` mono, `+0.02em` micro labels), `font-weight: 500`–`510` on
     dark-mode buttons to prevent optical bloom, `font-synthesis: none`, and
     `font-variant-numeric: tabular-nums` for metrics.
6. Enforce **Iconography and Optical Alignment**:
   - Commit to a single `24x24` SVG icon family (`stroke-linecap="round"`,
     `stroke-linejoin="round"`).
   - Scale stroke weight proportionally by rendered size (`1.5–1.65px` at
     `16px`, `1.75px` at `20px`, `2.0px` at `24px`) so compact inline icons
     never appear clunky.
   - Ban mixing raw Unicode decorative symbols (`✦`, `★`, `⚙`, `⚡`) inside
     button or input icon slots alongside inline SVGs; align icons optically
     with text baselines.
7. Run the deterministic static verifier via `run_verifier`:
   - `python scripts/audit_ui_craft.py site --dry-run --format json`
   - `python scripts/audit_ui_craft.py site --format text`
   - `python scripts/audit_ui_craft.py site --format json`

## STOP and Escalation Rules

- `STOP` if a viewport or visual zone stacks competing solid primary accent
  buttons across navigation, hero, and card controls simultaneously.
- `STOP` if CSS strips `:focus-visible` outlines (`outline: none` or
  `outline: 0`) without providing a visible WCAG 2.2 two-color focus ring.
- `STOP` if any `@font-face` references a missing file, an empty or stub
  `.woff2` binary (`<= 1000` bytes), or an external font/icon CDN.
- `STOP` if inline button/input icon slots mix decorative Unicode glyphs with
  inline SVG icons, or if dark-mode button labels exhibit heavy optical bloom.
- `STOP` if a primary view/mode switcher shifts horizontally or vertically when
  toggling tabs, or relies on muddy gray-on-gray or `opacity`-only active state
  styling without dual visual cues.
- `ESCALATE` if external product branding forces non-monochrome competing CTAs
  or restricts replacing an external font host with self-hosted `.woff2` files.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- If `scripts/audit_ui_craft.py` cannot execute locally, inspect stylesheets
  and HTML manually for `:focus-visible`, `:active`, `@font-face` paths,
  external CDNs, competing primary CTAs, and Unicode icon glyphs; tag output
  `[UNVERIFIED-LOCAL-RUN]` and emit the exact CLI command.
- **Post-compaction re-anchoring**: after context compaction or session
  resumption, re-read this `SKILL.md` and target HTML/CSS files from disk via
  `read_target`, and inspect raw verifier output via `verify_state` before
  emitting further diffs or verdicts.
- On compact output surfaces, emit plain lines instead of wide tables:
  `CHECK: <rule> | SEVERITY: <level> | FILE: <path> | FIX: <change>`

## Output Contract

```markdown
## UI craft details report

### Button hierarchy and state matrix
| Role / State | Dark / Light recipe | Check |
|---|---|---|

### Surface highlights, tabs, and command bars
- Specular edge highlights, anti-nested-box divider changes, underline tabs, fade masks

### Typography and iconography
- Self-hosted `.woff2` integrity, `OFL.txt`, optical tracking, button weights, SVG stroke scaling

### Verification evidence
- Raw command, exit code, `CRITICAL` / `MODERATE` counts

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Gotchas

- Dark-mode bold buttons (`font-weight: 600–700`) bloom visually on high-contrast monochrome fills; use `500–510` for crisp optical weight.
- Leaving a `2px` SVG stroke when shrinking a `24x24` icon to `16px` makes the glyph thicker than adjacent UI text; scale strokes down proportionally.
- Stripping `outline: none` globally breaks keyboard navigation unless paired immediately with a `:focus-visible` two-color offset ring.
- Copying `@font-face` declarations without checking `.woff2` file sizes lets `0`-byte or HTML-error stubs pass silently until runtime.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
