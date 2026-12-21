# List Loading & Pagination UX Patterns (Primary-Source Reference)

## 1. Pattern Selection Matrix (Baymard Institute + NN/g)

| Catalog Profile | Recommended Pattern | Rationale |
| :--- | :--- | :--- |
| Small-to-medium browsable catalog (`30-500` items), footer/guide below grid | **Quantified `Show More` button** (+ optional `Show all` for in-memory catalogs `<= 300`) | Preserves user control, keeps footer/below-list sections reachable, avoids pagination page-1 tunnel vision, and avoids infinite-scroll disorientation. |
| Large dataset (`500+` items) or deep jump-to-page lookup | **Numbered pagination** with crawlable `<a href>` links | Allows jumping to arbitrary offsets, bookmarking pages, and predictable mental landmarks. |
| Endless chronological social/media feed with no footer | **Infinite scroll** (with explicit landmark/back-position preservation) | Lowers interaction cost only when users have no goal-oriented endpoint and no footer content. |

## 2. Measurable Batch Sizing (Baymard Benchmarks)

- **Desktop specification-driven cards (developer tools, skills, electronics):** `18-36` cards initially (default **`24`** = 8 full rows in a 3-column grid, 6 full rows in a 4-column grid).
- **Desktop compact table rows:** `25-50` rows initially.
- **Mobile (`<= 768px`):** **`12-15`** items initially (Baymard recommends `15-30` max on mobile; `12` keeps mobile DOM light and prevents thumb fatigue).
- **Grid column alignment:** Choose batch increments divisible by the desktop column count (e.g., `12` or `24` divides cleanly by `2`, `3`, and `4` columns) so rows never end with orphan empty slots before the button.

## 3. Required UI Signals

1. **Progress indicator:** Display `Showing X of Y <items>` above the button (with a subtle determinate progress bar `width: (X/Y)*100%`).
2. **Quantified CTA label:** State how many items load next, e.g., `Show 24 more` (or `Show 9 remaining` on the final batch).
3. **Power-user `Show all` option:** When all items are already loaded in client memory (`<= 300` items), offer a quiet secondary `Show all Y` action so users who rely on browser Find (`Ctrl+F`) can expand in one click.
4. **Smart reset vs. preserve:**
   - **Reset** visible count back to initial batch size whenever search query, category, tag, sort mode, or top-level tab changes.
   - **Preserve** visible count when opening/closing an item modal, copying an item, or adding an item to a selection tray.

## 4. WCAG 2.2 Accessibility Requirements

- **2.4.3 Focus Order:** On `Show More` click, assign `tabindex="-1"` to the first newly revealed item and invoke `.focus({ preventScroll: true })` so keyboard and screen-reader users land directly on new content (never stranded on a disappeared final-batch button).
- **4.1.3 Status Messages:** Keep an existing `role="status" aria-live="polite"` element mounted at page load and write concise status text (`Loaded 24 more skills. Showing 48 of 123.`).
- **Avoid native `disabled` while focused:** Prefer `aria-disabled="true"` during async fetches so screen-reader focus does not drop to `<body>`.

## 5. Google Search Central SEO Requirements

- Googlebot does **not** click JavaScript `Show More` buttons.
- Every item behind a client-side `Show More` control MUST remain discoverable through at least one crawlable path:
  - Pre-rendered static item/category pages linked from `<noscript>` and `sitemap.xml`, OR
  - Progressive-enhancement `<a href="?page=2">` links with self-referencing `<link rel="canonical">` tags on each paginated URL (never canonicalize Page 2+ back to Page 1).
