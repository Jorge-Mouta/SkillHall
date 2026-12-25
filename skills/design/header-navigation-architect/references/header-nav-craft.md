# Header Navigation & Disclosure Popover Craft Reference

## 1. Information Architecture Rules (Nielsen Norman Group)

- **Top-level ceiling:** Keep primary navigation to **3–7 items** (ideal 4–5).
  Exceeding 7 items degrades scannability into linear search.
- **Primary nav vs. utility actions:** Keep site destinations (`Guide`,
  `Verification`, `Contribute ▾`, `About`) in `<nav class="nav-links">` and
  utility controls (`API`, `Star`, `Support`, `More`, `Theme`) in
  `.navbar-actions`. Avoid placing two separate dropdown triggers side-by-side
  in `.navbar-actions`.
- **Information scent:** Every dropdown row pairs a **front-loaded title**
  (2–4 words) with a **single-line muted description** (4–8 words) explaining
  the exact outcome of clicking.
- **Single-tier popovers only:** Never build multi-level cascading hover
  fly-outs; keep every dropdown strictly 1 tier deep.

## 2. W3C WAI-ARIA APG Disclosure Navigation Pattern

- **Trigger:** Native `<button type="button" aria-expanded="false" aria-controls="panelId">`
  (NOT `<a href="#">`, NOT `role="menuitem"`, NOT raw `<details>` for primary
  nav triggers where smooth chevron rotation + programmatic `aria-expanded`
  clarity is required).
- **Avoid `role="menu"` for site navigation:** W3C APG explicitly warns that
  `role="menu"` implies desktop-application roving-arrow focus expectations and
  hides standard link navigation semantics from screen readers. Use standard
  links/buttons inside a disclosed container (`hidden` when closed).
- **Keyboard model:**
  - `Enter` / `Space` toggles the panel and flips `aria-expanded`.
  - `Tab` / `Shift+Tab` moves naturally into and out of the disclosed items.
  - `Escape` closes the open panel and returns focus directly to the trigger
    `<button>`.
  - Outside click closes the panel; opening one header menu closes any other
    open header menu.

## 3. Developer-Tool Popover Craft (Linear / Stripe / Vercel / GitHub)

- **Concentric radii:** Outer popover `border-radius: 12px` with `6px` padding;
  inner interactive rows `border-radius: 8px` (`outer - padding + 2px` optical
  match); inner icon tiles `border-radius: 7px`.
- **Layered elevation:** Combine a crisp 1px outer ring with a subtle inner
  highlight and soft ambient shadow (`0 12px 32px rgba(...), 0 0 0 1px var(--border-hover)`).
- **Zero double-boxing:** Menu rows MUST have `border: 1px solid transparent`
  and `background: transparent` at rest, transitioning to a subtle surface fill
  on hover/focus-visible (`140ms ease`).
- **Icon tile + trailing cue:** Pair a `32-34px` softly tinted icon box on the
  left with a subtle `→` chevron/arrow on the right that nudges `2px` on hover
  (disabled under `prefers-reduced-motion: reduce`).
- **Inline SVG chevron:** Replace Unicode `▾` with a `12-14px` stroke SVG
  chevron that rotates `180deg` when `[aria-expanded="true"]`.

## 4. Responsive Mobile Clamping (`390px`)

- Never let an open popover extend left of `x = 8px` or right of
  `viewportWidth - 8px`.
- On narrow viewports (`<= 600px`), use `position: fixed; left: 12px; right: 12px; width: auto;`
  (or viewport-clamped positioning) below the sticky header so the popover
  never clips off-screen regardless of trigger X position.
