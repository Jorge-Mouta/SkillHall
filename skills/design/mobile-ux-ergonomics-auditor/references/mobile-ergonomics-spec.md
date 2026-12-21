# Mobile UX Ergonomics Specification

## Table of Contents

1. [Viewport and Pinch-Zoom Rules](#1-viewport-and-pinch-zoom-rules)
2. [Touch Target Sizing and Spacing](#2-touch-target-sizing-and-spacing)
3. [Form Input Sizing and iOS Auto-Zoom](#3-form-input-sizing-and-ios-auto-zoom)
4. [Safe-Area Insets on Fixed Bars](#4-safe-area-insets-on-fixed-bars)
5. [390px Overflow and Container Widths](#5-390px-overflow-and-container-widths)
6. [Hover-Only Controls and Touch Parity](#6-hover-only-controls-and-touch-parity)
7. [Severity Taxonomy and Verifier Codes](#7-severity-taxonomy-and-verifier-codes)
8. [Manual Review Checklist for TSX/JSX](#8-manual-review-checklist-for-tsxjsx)

## 1. Viewport and Pinch-Zoom Rules

Every standalone HTML document targeting mobile browsers must include a viewport meta tag in `<head>`:

```html
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
```

- **Missing viewport (`VIEWPORT_META_MISSING`, `CRITICAL`):** Without `width=device-width`, mobile browsers render at a virtual ~980px desktop canvas and shrink text and controls to unreadable sizes.
- **Zoom locking (`VIEWPORT_ZOOM_LOCKED`, `CRITICAL`):** Never ship `user-scalable=no`, `user-scalable=0`, or `maximum-scale=1` (or any `maximum-scale <= 1.0`). Preventing pinch-zoom violates WCAG 2.2 SC 1.4.4 (Resize Text) and severely harms ergonomics for low-vision users and small-screen inspection.
- **Permitted scale directives:** `initial-scale=1` alone is valid; if `maximum-scale` is present, keep it at `>= 5` or omit it entirely.

## 2. Touch Target Sizing and Spacing

Primary touch ergonomics benchmarks:

- **Recommended target:** `44 x 44 CSS px` (Apple HIG) and `48 x 48 dp` (Material Design).
- **Minimum static warning floor:** `36 CSS px` (`SMALL_TAP_TARGET`, `MODERATE`). Explicit `height` or `width` below `36px` on interactive selectors (`button`, `a`, `input`, `select`, `textarea`, `.btn`, `[role="button"]`) without compensating padding or `min-height`/`min-width` triggers a finding.
- **Spacing between adjacent targets:** Maintain at least `8px` gap between sibling tap targets to minimize fat-finger mis-taps.
- **Exceptions to ignore:**
  - Visually hidden utilities (`.sr-only`, `width: 1px; height: 1px` with `overflow: hidden` or `clip`).
  - `input[type="hidden"]`, pseudo-elements (`::before`, `::after`), and decorative borders/dividers.
  - Inline prose links inside running paragraphs (exempt from block tap-height checks under WCAG 2.2 SC 2.5.8).

Minimal fix pattern for compact icon buttons:

```css
.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 44px;
  min-height: 44px;
  padding: 10px;
}
```

## 3. Form Input Sizing and iOS Auto-Zoom

iOS Safari automatically zooms the viewport when a user focuses an `<input>`, `<select>`, or `<textarea>` whose computed `font-size` is smaller than `16px`. This disorients users and hides surrounding validation messages or submit buttons.

- **Defect (`INPUT_FONT_SIZE_IOS_ZOOM`, `MODERATE`):** Any `input`, `select`, or `textarea` rule with `font-size < 16px` (or `< 1rem` / `< 1em` under standard 16px root).
- **Recommended fix:** Enforce `font-size: 16px` (or `1rem`) on mobile form inputs. Do **not** "fix" auto-zoom by adding `maximum-scale=1` to the viewport meta tag.
- **Keyboard ergonomics:** Pair with appropriate `inputmode` and `type` attributes (`type="email"`, `inputmode="numeric"`, `autocomplete="one-time-code"`) to surface ergonomic virtual keyboards.

## 4. Safe-Area Insets on Fixed Bars

Devices with home indicators, rounded bottom corners, or bottom gesture bars overlap elements pinned flush to the bottom edge.

- **Defect (`FIXED_BOTTOM_NO_SAFE_AREA`, `MODERATE`):** Any rule combining `position: fixed` (or `sticky`) with `bottom: 0` that lacks `safe-area-inset-bottom` padding or offset.
- **Recommended fix:** Pair `viewport-fit=cover` in `<meta name="viewport">` with:

```css
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
}
```

- Also ensure page content (`main`, `body`) includes equivalent bottom padding so scrolled content is not hidden behind the fixed bar.

## 5. 390px Overflow and Container Widths

`390px` (standard modern portrait phone width) serves as the baseline mobile viewport ceiling.

- **Defect (`HARDCODED_WIDE_PX_WIDTH`, `MODERATE`):** Explicit `width` or `min-width` strictly greater than `390px` in global or mobile-scoped CSS (or inline `style=""` attributes) without `max-width: 100%`, `max-width: 100vw`, or scroll containment (`overflow-x: auto` / `scroll`).
- **Scoping rule:** Declarations inside desktop-only media queries such as `@media (min-width: 640px)` or `@media (min-width: 768px)` do not apply at `390px` and should not be flagged.
- **Preferred responsive patterns:** Use `width: 100%; max-width: 960px; margin-inline: auto;` instead of fixed `width: 960px`. Wrap wide data tables inside an `overflow-x: auto` scroll container.

## 6. Hover-Only Controls and Touch Parity

Touch devices lack persistent hover pointers. Critical actions (delete, edit, filter, share, expand details) that appear only on `:hover` or `onMouseEnter` become unreachable or require accidental discovery.

- Always keep critical controls visible on touch viewports (`@media (hover: none)` or unconditionally), or reveal them on `:focus-within` / explicit tap toggle.
- Never replace native `<button>`/`<a>` touch semantics with hover-only tooltip triggers containing interactive links.

## 7. Severity Taxonomy and Verifier Codes

| Severity | Code | Trigger Condition |
| :--- | :--- | :--- |
| `CRITICAL` | `VIEWPORT_META_MISSING` | Full HTML document lacks `<meta name="viewport">` |
| `CRITICAL` | `VIEWPORT_ZOOM_LOCKED` | Viewport meta sets `user-scalable=no`/`0`/`false` or `maximum-scale <= 1` |
| `MODERATE` | `SMALL_TAP_TARGET` | Interactive selector sets explicit `width`/`height < 36px` without safe padding/min-size |
| `MODERATE` | `INPUT_FONT_SIZE_IOS_ZOOM` | Form input (`input`, `select`, `textarea`) sets `font-size < 16px` (`< 1rem`) |
| `MODERATE` | `FIXED_BOTTOM_NO_SAFE_AREA` | `position: fixed`/`sticky` with `bottom: 0` omits `safe-area-inset-bottom` |
| `MODERATE` | `HARDCODED_WIDE_PX_WIDTH` | Mobile-scoped `width`/`min-width > 390px` lacks `max-width: 100%` or horizontal scroll |

## 8. Manual Review Checklist for TSX/JSX

Because Tailwind utility classes and CSS-in-JS props vary across frameworks, verify manually when inspecting `.tsx` / `.jsx`:

1. Compact icon buttons using `w-6 h-6` / `w-7 h-7` / `p-1` without an outer `min-w-11 min-h-11` (`44px`) hit box.
2. Text inputs using `text-xs` (`12px`) or `text-sm` (`14px`) instead of `text-base md:text-sm`.
3. Fixed bottom drawers or toolbars using `fixed bottom-0 inset-x-0` without `pb-[env(safe-area-inset-bottom)]`.
4. Critical controls hidden behind `opacity-0 group-hover:opacity-100` without `max-md:opacity-100` or tap state.
5. Hardcoded inline widths like `style={{ width: 520 }}` on cards, modals, or charts.
