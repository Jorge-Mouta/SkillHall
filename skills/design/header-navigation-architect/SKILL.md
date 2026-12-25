---
name: header-navigation-architect
description: "Design and audit website top navigation bars and W3C APG disclosure navigation dropdown menus with NN/g 5-7 item information architecture discipline, native button aria-expanded/aria-controls semantics, concentric-radius borderless popover rows with icon tiles, animated SVG chevrons, and viewport-clamped responsive alignment. Use when designing or refactoring a top header bar, building a navigation dropdown or popover menu, fixing double-boxed menu items or colliding utility dropdowns, or auditing header menu accessibility and mobile clipping. Do not use for collapsing filter toolbars below the header, designing OKLCH color token ramps, building card-grid Show More pagination, or full-page WCAG contrast certification."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "navigation,header,dropdown,disclosure,popover,ux,aria"
  status: "VERIFIED"
---

# header-navigation-architect

Architect calm, high-craft top navigation bars and W3C WAI-ARIA APG disclosure
menus grounded in Nielsen Norman Group IA budgets and modern developer-tool
popover craft (Linear, Stripe, Vercel, GitHub).

## Inputs Expected

- Target HTML header templates, CSS rules, and JS menu controllers.
- Primary navigation destinations versus right-side utility actions.
- Supported viewports (default desktop `1440px`, tablet `1024px`, mobile
  `390px`) and theme modes (dark and light).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML templates, stylesheets, and nav scripts.
- `read_target`: inspect `<header>`, `<nav>`, disclosure triggers, and popover
  panel markup/styles.
- `search_corpus`: locate `aria-expanded`, `aria-controls`, `role="menu"`,
  Unicode `▾` glyphs, `<details>` nav hacks, and nested item borders.
- `run_verifier`: run deterministic header-nav checks via
  `scripts/audit_header_nav.py`.
- `propose_diff`: apply minimal semantic HTML, CSS, and JS refinements.
- `verify_state`: confirm zero `CRITICAL` findings and clean viewport bounds.
- `emit_report`: deliver the structured header-navigation audit and fix plan.

## Execution Protocol

1. **Apply NN/g Information Architecture discipline.** Load
   `references/header-nav-craft.md`.
   - Keep primary top-level navigation to **3–7 items** (hard ceiling `7`) with
     front-loaded plain-English labels.
   - Keep primary destinations inside `<nav class="nav-links">` and separate
     utility actions (`Star`, `Support`, `Theme`, overflow `More`) cleanly.
   - Avoid stacking two boxed dropdown triggers directly adjacent inside the
     utility action bar; place multi-path site destinations (such as a
     `Contribute` menu) inside the primary navigation flow or a single unified
     menu.
2. **Audit existing header markup deterministically.** Execute via
   `run_verifier`:
   - `python scripts/audit_header_nav.py <target-dir> --dry-run --format json`
   - `python scripts/audit_header_nav.py <target-dir> --format json`
3. **Enforce W3C WAI-ARIA APG Disclosure Navigation semantics.**
   - Use a native `<button type="button" aria-expanded="false" aria-controls="<panel-id>">`
     for every navigation dropdown trigger (never `<a href="#">` or `<div>`,
     and avoid `role="menu"` / `role="menuitem"` for standard site navigation).
   - Use a crisp `12-14px` inline SVG chevron that rotates smoothly (`180deg`)
     when `aria-expanded="true"` (never raw Unicode `▾` triangles via
     `::after`).
   - Support click, `Enter`/`Space`, `Escape` (closes panel and returns focus
     to the trigger button), outside-click dismissal, and mutual exclusion when
     multiple header popovers exist.
4. **Enforce Linear/Stripe/Vercel Popover Craft (Zero Double-Boxing).**
   - Style the outer popover container with an elevated surface, concentric
     outer radius (`12px`), layered ambient + tight ring shadow, and `6px`
     inner padding.
   - Style inner menu rows as **borderless** hit targets (`border: 1px solid transparent`,
     transparent background, concentric `8px` radius) with subtle hover/focus
     tint, a `32-34px` tinted icon tile, crisp bold title, 1-line muted scent
     description, and optional trailing arrow cue (`44px+` minimum height).
   - Never reuse bordered utility button classes (`.nav-btn`) directly as
     menu rows inside a bordered popover.
   - Optional section caption (`10.5px` uppercase muted) + hairline divider
     gives instant grouping without nested boxes.
5. **Enforce Viewport-Safe Responsive Alignment.**
   - Anchor primary-nav popovers to `left: 0` on desktop (`>= 768px`) and clamp
     mobile (`<= 600px`) popovers inside the viewport (`max-width: calc(100vw - 24px)`)
     with `0px` horizontal overflow and zero off-screen clipping.
6. **Re-verify.** Re-run `scripts/audit_header_nav.py` via `verify_state` and
   confirm zero `CRITICAL` findings.

## STOP and Escalation Rules

- `STOP` if no `<header>` or `<nav>` markup exists in the provided input
  (emit `[ESCALATE]` requesting header templates).
- `STOP` if a navigation dropdown uses `role="menu"` / `role="menuitem"` for
  standard site hyperlinks (W3C APG anti-pattern that breaks screen-reader
  link navigation; flag `[ARIA-MENU-ANTIPATTERN]`).
- `STOP` if a disclosure button's `aria-controls` references a missing panel
  `id` or lacks `aria-expanded` (`[BROKEN-DISCLOSURE-WIRING]`).
- `ESCALATE` if removing top-level nav items to meet the 7-item ceiling
  requires deprecating a stakeholder-committed route.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No script runner (`run_verifier` unavailable):** Audit `<header>` link
  counts, `aria-expanded` / `aria-controls` pairing, `role="menu"` misuse,
  popover item borders, and `Escape` focus return manually from source; tag
  `[UNVERIFIED-LOCAL-RUN]` and print
  `python scripts/audit_header_nav.py <target-dir> --format json`.
- **No-JS environment:** Keep top-level destination fallback links reachable
  in `<noscript>` or footer links so every route remains accessible.

## Output Contract

Use exactly these headings, in order:

```markdown
## Header Navigation Architecture Report

### IA & Top-Bar Budget
- Primary nav item count, utility action count, and dropdown placement decision

### Findings
| Severity | Check | Location | Evidence | Minimal Fix |
|---|---|---|---|---|

### Disclosure & Popover Craft
- W3C APG `<button aria-expanded aria-controls>` wiring, SVG chevron state, borderless concentric rows, and mobile clamping

### Verification Evidence
- Verifier command, exit code, and finding counts (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations
- `[ESCALATE]` / `[STOP]` items or `none`
```

## Gotchas

- **Double-boxed menu items:** Reusing `.nav-btn` borders inside a bordered
  popover creates visual noise; menu rows must be borderless with hover fill.
- **Unicode `▾` carets:** Font-dependent triangles misalign vertically and
  cannot smoothly rotate on open; always use an inline `<svg>` chevron.
- **Dual adjacent dropdowns in utility bars:** Putting `Contribute ▾` right
  next to `More ▾` crowds small laptops and mobile headers; anchor site-flow
  menus in the primary nav instead.
- **Wrong skill boundary:** Hand off below-header filter drawers to
  `progressive-ux-architect`, list pagination to `list-pagination-ux-architect`,
  and palette contrast math to `web-color-architect`.
