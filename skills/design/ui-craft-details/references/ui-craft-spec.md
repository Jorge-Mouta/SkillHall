# UI Craft Details Specification

Reference contract for component-level tactile UI craft across buttons, surface
highlights, interactive states, underline tabs, self-hosted variable typography,
and optical icon alignment. Grounded in developer-tool craft standards (Linear,
Vercel Geist, Radix UI, WCAG 2.2, Inter/JetBrains Mono, and Lucide/Tabler).

## Table of Contents

1. [Button Hierarchy Specification](#1-button-hierarchy-specification)
2. [Six-State Interactive Matrix](#2-six-state-interactive-matrix)
3. [Surface Highlights and Anti-Nested-Box Patterns](#3-surface-highlights-and-anti-nested-box-patterns)
4. [View Switchers, Segmented Controls & Active-State Signaling](#4-view-switchers-segmented-controls--active-state-signaling)
5. [Self-Hosted Variable `.woff2` Typography](#5-self-hosted-variable-woff2-typography)
6. [Iconography and Optical Alignment](#6-iconography-and-optical-alignment)
7. [Reduced Motion and Verification Checklist](#7-reduced-motion-and-verification-checklist)

---

## 1. Button Hierarchy Specification

Restrict solid **Primary** CTA fills to **1 per visual zone** (header/nav,
hero, card footer, modal footer). Stacking saturated brand fills across
navbar, hero, tabs, and filter pills destroys focal hierarchy.

| Role | Dark mode recipe | Light mode recipe | Usage limit |
|---|---|---|---|
| **Primary (monochrome default)** | `bg: #fafafa` (or `#ededed`), `text: #090c12`, `border: 1px solid rgba(255,255,255,0.2)`, `box-shadow: inset 0 1px 0 rgba(255,255,255,0.2)` | `bg: #0f172a`, `text: #ffffff`, `border: 1px solid rgba(15,23,42,0.9)`, `box-shadow: inset 0 1px 0 rgba(255,255,255,0.16)` | Max 1 per visual zone |
| **Primary (rare accent)** | Semantic brand accent fill meeting `>= 4.5:1` label contrast with `inset 0 1px 0 rgba(255,255,255,0.2)` | Same contrast floor and top-edge highlight | Only for singular conversion or confirmation moments |
| **Secondary (layered)** | `bg: rgba(255,255,255,0.04)` (hover `0.08`), `border: 1px solid rgba(255,255,255,0.09)` (hover `0.18`), `text: var(--text)` | `bg: rgba(15,23,42,0.03)` (hover `0.06`), `border: 1px solid rgba(15,23,42,0.12)` (hover `0.24`), `text: var(--text)` | Peer actions beside Primary |
| **Ghost** | `bg: transparent` (hover `rgba(255,255,255,0.06)`), `border: 1px solid transparent`, `text: var(--text-muted)` (hover `var(--text)`) | `bg: transparent` (hover `rgba(15,23,42,0.05)`), `border: 1px solid transparent`, `text: var(--text-muted)` (hover `var(--text)`) | Toolbars, row actions, nav links |
| **Destructive** | `bg: rgba(239,68,68,0.12)` (hover `0.2`), `border: 1px solid rgba(239,68,68,0.28)`, `text: #fca5a5` | `bg: rgba(220,38,38,0.08)` (hover `0.14`), `border: 1px solid rgba(220,38,38,0.24)`, `text: #991b1b` | Irreversible remove/delete actions only |

---

## 2. Six-State Interactive Matrix

Every interactive button and trigger control must specify all six states:

| State | Visual behavior | CSS / ARIA rule |
|---|---|---|
| **Default** | Crisp static elevation, top-edge specular highlight on solid/secondary controls | `font-weight: 500` (or `510` in dark mode), `transition: background-color 140ms ease, border-color 140ms ease, transform 90ms ease` |
| **Hover** | Subtle opacity or border luminance notch; never swap hue harshly | Secondary bg `0.04 -> 0.08`, border `0.09 -> 0.18`; Primary subtle opacity shift (`0.92`) |
| **Active (pressed)** | Immediate tactile micro-depression | `transform: scale(0.985)` |
| **Focus-Visible** | WCAG 2.2 two-color offset ring visible on keyboard focus across light and dark surfaces | `outline: none; box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--focus);` |
| **Disabled** | Muted contrast that remains legible; blocks activation without looking invisible | `aria-disabled="true"` (prefer over native `disabled` when preserving focus explanation), `opacity: 0.52`, `pointer-events: none` |
| **Loading / Copied** | Preserves button width to prevent layout shift; swaps icon/label concisely | `aria-busy="true"` or `aria-live="polite"` micro-status (`Copied` + check SVG for `1800ms`) |

Reference CSS snippet:

```css
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  font-weight: 500;
  font-synthesis: none;
  border-radius: 0.5rem;
  transition: background-color 140ms ease, border-color 140ms ease, transform 90ms ease, opacity 140ms ease;
}

.btn-primary {
  background: var(--btn-primary-bg, #fafafa);
  color: var(--btn-primary-ink, #090c12);
  border: 1px solid rgba(255, 255, 255, 0.2);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.2);
}

.btn-primary:hover {
  opacity: 0.92;
}

.btn-secondary {
  background: rgba(255, 255, 255, 0.04);
  color: var(--text);
  border: 1px solid rgba(255, 255, 255, 0.09);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.btn-secondary:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.18);
}

.btn:active {
  transform: scale(0.985);
}

.btn:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--focus);
}

.btn[aria-disabled="true"] {
  opacity: 0.52;
  pointer-events: none;
}

@media (prefers-reduced-motion: reduce) {
  .btn {
    transition: none;
  }
  .btn:active {
    transform: none;
  }
}
```

---

## 3. Surface Highlights and Anti-Nested-Box Patterns

### Replace triple-nested boxes with tonal steps and hairlines

- **Anti-pattern**: `card (rounded border)` > `inner-panel (rounded border)` > `tab-pill-wrap (rounded border)` > `button (rounded border)`.
- **Preferred pattern**:
  - Outer surface uses a tonal step plus subtle overhead specular edge:
    `box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);`
  - Internal sections divide via single `1px` hairline rules (`border-bottom: 1px solid var(--border)`).
  - Reserve rounded border enclosures for actual interactive controls and primary surface containers.

### Underline tabs over nested pill boxes

Inside card headers or toolbar rows, prefer underline tabs so tab chrome never competes with buttons:

```css
.tab-list {
  display: flex;
  gap: 1.25rem;
  border-bottom: 1px solid var(--border);
}

.tab-btn {
  position: relative;
  padding: 0.625rem 0;
  background: transparent;
  border: 0;
  border-bottom: 2px solid transparent;
  color: var(--text-muted);
  font-weight: 500;
}

.tab-btn[aria-selected="true"] {
  color: var(--text);
  border-bottom-color: var(--text);
}
```

### Horizontal edge fade mask for single-line command bars

Long CLI snippets must never terminate abruptly behind a copy button:

```css
.command-scroll {
  overflow-x: auto;
  white-space: nowrap;
  padding-right: 2.5rem;
  -webkit-mask-image: linear-gradient(to right, #000 0%, #000 calc(100% - 2.5rem), transparent 100%);
  mask-image: linear-gradient(to right, #000 0%, #000 calc(100% - 2.5rem), transparent 100%);
}
```

---

## 4. View Switchers, Segmented Controls & Active-State Signaling

Grounded in primary UX and accessibility standards (**Nielsen Norman Group**
tabs/navigation heuristics, **Apple HIG** segmented controls, **Material 3**
segmented buttons, and **WCAG 2.2 SC 1.4.11 Non-Text Contrast** `>= 3:1` for UI
component states), mode switchers and segmented controls must stay spatially
locked and communicate selection unmistakably without glare or muddy contrast.

### Spatial Stability (Zero-Shift Anchor Rule)

- Anchor primary view/mode switchers (`Skills | Bundles`, `Grid | Table`) on the
  **left** edge of their toolbar or inside a fixed-origin slot (`flex-shrink: 0`)
  so toggling conditionally visible controls on the opposite side causes **0px
  horizontal or vertical jump** (`|dx| <= 1px`, `|dy| <= 1px`).
- Keep segment `font-weight` and horizontal `padding` identical between
  inactive and active states (`font-weight: 500` in both) so switching tabs
  never reflows adjacent segment widths or shifts neighboring icons.
- Reserve explicit dimensions or `tabular-nums` on inline tab counts so dynamic
  badges never push controls sideways.

### Unambiguous Active-State Color & Dual Cues

- **Ban muddy gray-on-gray active segments** and `opacity`-only selection
  states. Selected tabs and segments MUST combine **at least two visual cues**:
  1. **Contrast/accent surface or border cue**: clear perceptual separation
     (`>= 3:1` non-text contrast against the track) via a brand-tinted surface,
     accent border, elevated card contrast fill, or `::after` indicator bar.
  2. **Structural or typographic cue**: high-contrast label ink paired with an
     accent icon tint, leading checkmark, or subtle elevated capsule shadow
     (`inset 0 1px 0` specular highlight / hairline border).
- Verify active state legibility in **both** dark and light themes; a subtle
  `#1f242d` pill inside a `#181c24` track fails instant scannability.

```css
.browse-mode-switch {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0; /* Lock left-edge origin against opposite-side toolbar changes */
  padding: 2px;
  border: 1px solid var(--control-border);
  background: var(--control-bg);
}

.browse-mode-switch .seg-btn {
  font-weight: 500; /* Constant weight prevents horizontal reflow */
  color: var(--text-muted);
  border: 1px solid transparent;
  background: transparent;
}

.browse-mode-switch .seg-btn.active,
.browse-mode-switch [role="tab"][aria-selected="true"] {
  background: var(--brand-soft);
  color: var(--brand-text);
  border-color: var(--brand-border);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
}
```

### Cohesive Card-Level Action Signaling (4-Tier Hierarchy)

When the hero holds the single solid brand CTA (`var(--brand)`), secondary-primary
card actions must use a cohesive **brand-tinted surface** (`var(--brand-soft)` +
`var(--brand-border)` + `var(--brand-text)`) or refined specular secondary
button rather than jarring glare or flat invisible gray buttons:

| Tier | Role | Surface & border treatment |
|---|---|---|
| **1. Solid Hero Primary** | Singular page conversion CTA | Solid `var(--brand)` (or monochrome primary) + overhead specular highlight |
| **2. Brand-Tinted Card Primary** | Main action inside repeated cards / active toggle pills | `var(--brand-soft)` bg + `var(--brand-border)` + `var(--brand-text)` |
| **3. Specular Secondary** | Peer card / toolbar controls | Translucent fill (`0.04 -> 0.08`) + `1px` specular hairline border |
| **4. Ghost Icon** | Compact utility / dismiss / overflow actions | Transparent default, subtle tint on hover |

---

## 5. Self-Hosted Variable `.woff2` Typography

Ship variable fonts locally with relative URLs and an open-source `OFL.txt`
license file. Never reference `fonts.googleapis.com`, `fonts.gstatic.com`,
`cdnjs`, `unpkg`, or `jsdelivr`.

### Recommended pairing

- **UI Sans**: `Inter` variable (`InterVariable.woff2`) or `Geist` variable
- **Monospace**: `JetBrains Mono` variable (`JetBrainsMonoVariable.woff2`)

```css
@font-face {
  font-family: "Inter Variable";
  src: url("./fonts/InterVariable.woff2") format("woff2");
  font-weight: 100 900;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "JetBrains Mono Variable";
  src: url("./fonts/JetBrainsMonoVariable.woff2") format("woff2");
  font-weight: 100 800;
  font-style: normal;
  font-display: swap;
}
```

### Fluid optical tracking and weight table

| Element role | Letter spacing | Weight guidance | Extra rule |
|---|---|---|---|
| Display `H1` | `-0.03em` | `600` (dark) / `650` (light) | `font-synthesis: none` |
| Body copy | `-0.006em` | `400` | `line-height: 1.55–1.65` |
| Dark-mode buttons | `-0.006em` | `500–510` | Prevents optical bloom |
| Monospace code / CLI | `-0.015em` | `400–450` | `font-variant-numeric: tabular-nums` |
| Micro labels / eyebrows | `+0.02em` | `500` | Never rely on color alone |
| Metrics / counters | `0` | `500` | `font-variant-numeric: tabular-nums` |

Binary integrity rule: every relative `.woff2` referenced by `@font-face` must
exist on disk and exceed `1000` bytes (rejecting empty or placeholder stubs).

---

## 6. Iconography and Optical Alignment

Commit to **one** `24x24` SVG icon family (e.g., Lucide or Tabler style) using
consistent rounded geometry (`stroke-linecap="round"`, `stroke-linejoin="round"`).

### Proportional stroke scaling table

| Rendered size | Recommended `stroke-width` | Typical slot |
|---|---|---|
| `16px x 16px` | `1.5px – 1.65px` | Inline buttons, input adornments, table chips |
| `20px x 20px` | `1.75px` | Card headers, navigation rows, callouts |
| `24px x 24px` | `2.0px` | Empty states, standalone toolbar triggers |

### Forbidden mixed glyphs and optical alignment

- Never place raw Unicode decorative symbols (`✦`, `★`, `♥`, `⚙`, `⚡`, `🔍`) inside button, tab, or input icon slots alongside inline `<svg>` icons.
- Align icons optically with label text using `display: inline-flex; align-items: center; gap: 0.375rem–0.5rem;` and `flex-shrink: 0` on `<svg>`.
- For pure decorative icons beside visible text, set `aria-hidden="true"`. For icon-only buttons, require an explicit `aria-label`.

---

## 7. Reduced Motion and Verification Checklist

1. Wrap transform-based micro-interactions (`scale(0.985)`, hover shifts) in `@media (prefers-reduced-motion: reduce)` fallbacks.
2. Run the automated verifier before finalizing changes:
   - `python scripts/audit_ui_craft.py site --dry-run --format json`
   - `python scripts/audit_ui_craft.py site --format text`
   - `python scripts/audit_ui_craft.py site --format json`
3. Confirm exit code `0` (zero `CRITICAL` findings) and resolve `MODERATE` findings unless explicitly escalated.
