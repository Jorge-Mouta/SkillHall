---
name: list-pagination-ux-architect
description: Design and audit web catalog list-loading patterns (Load More / Show More buttons, numbered pagination, vs. infinite scroll) with research-backed batch sizes, quantified progress indicators, WCAG 2.2 focus and live-region accessibility, and crawlable SEO fallbacks. Use when shortening long card grids or tables, implementing a Show More / Load More button, sizing desktop vs. mobile page batches, fixing unreachable footers, or auditing list pagination accessibility and SEO. Do not use for collapsing filter toolbars or side drawers, designing OKLCH color palettes, auditing backend SQL OFFSET/LIMIT queries, or generating static sitemaps from scratch.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "ux,pagination,load-more,show-more,lists,accessibility,seo"
  status: "VERIFIED"
---

# list-pagination-ux-architect

Keep long catalogs fast, scannable, and footer-reachable by choosing the right
list-loading pattern (`Show More`, numbered pagination, or bounded virtual list)
with explicit counts, accessible focus handoff, and crawlable SEO paths.

## Inputs Expected

- Target HTML templates, client scripts, and stylesheets rendering a list,
  card grid, or table.
- Approximate total item count, item complexity (visual vs. specification-heavy),
  and whether content sits below the list (guides, FAQs, footer).
- Optional target batch sizes (defaults: desktop `24` for spec-heavy cards or
  `18-48`; mobile `12-15`).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML, JS, and CSS files rendering lists or grids.
- `read_target`: inspect list rendering loops, load-more controls, and live
  regions.
- `search_corpus`: locate pagination controls, `aria-live`, `role="status"`,
  `tabindex="-1"`, `.focus(`, `IntersectionObserver`, and `<noscript>` links.
- `run_verifier`: run deterministic list-pagination checks via bundled script.
- `propose_diff`: apply minimal HTML, CSS, and JS diffs for bounded loading.
- `verify_state`: confirm zero `CRITICAL` findings and clean rendered counts.
- `emit_report`: deliver the structured list-pagination audit and patch plan.

## Execution Protocol

1. **Select the loading pattern.** Load `references/list-loading-patterns.md`.
   - Use a **quantified `Show More` button** for small-to-medium browsable
     catalogs (`30-500` items), mixed-intent directories, or any page with
     valuable content/footer below the list.
   - Use **numbered pagination** for massive datasets (`500+` items) or strict
     goal-oriented lookup where users jump to specific pages.
   - Avoid **pure infinite scroll** whenever a footer, guide section, or
     Back-button scroll restoration matters.
2. **Audit existing list rendering deterministically.** Execute via `run_verifier`:
   - `python scripts/audit_list_pagination.py <target-dir> --dry-run --format json`
   - `python scripts/audit_list_pagination.py <target-dir> --format json`
   Flag missing count quantification, missing `role="status"`/`aria-live="polite"`,
   missing focus handoff (`tabindex="-1"` + `.focus`), unguarded infinite scroll
   observers, and missing SEO crawl paths.
3. **Set responsive batch sizes.**
   - Desktop (`> 768px`): `24` (or `18-36` aligned to grid column multiples) for
     spec-heavy cards; up to `50-100` for ultra-compact table rows.
   - Mobile (`<= 768px`): `12-15` items to avoid thumb-scroll fatigue and heavy
     mobile DOM layout.
   - Hide the `Show More` control automatically whenever filtered results fit
     within the current visible limit.
4. **Quantify progress and offer a power-user escape hatch.**
   - Render explicit progress copy (`Showing 24 of 123 items`) and a visual
     progress bar.
   - Label the action with the exact batch count (`Show 24 more`), and for
     in-memory catalogs (`<= 300` items) pair a secondary `Show all` control so
     keyboard/find-in-page users can reveal everything in one click.
5. **Enforce WCAG 2.2 focus and status announcements.**
   - Keep a pre-existing `role="status" aria-live="polite"` region in the DOM on
     initial load; announce newly loaded counts (`Loaded 24 more. Showing 48 of 123.`).
   - On `Show More` activation, set `tabindex="-1"` on the first newly revealed
     item (or batch heading) and call `.focus({ preventScroll: true })` so
     keyboard and screen-reader users resume directly on the new content.
   - Reset the visible limit cleanly when search query, category, tag, or sort
     order changes; preserve it when opening/closing an item detail modal.
6. **Preserve SEO crawlability.**
   - Remember crawlers do not click JS `Show More` buttons. Ensure every deep
     item remains reachable via `<noscript>` links, pre-rendered directory
     routes, or crawlable `<a href="?page=2">` links and `sitemap.xml`.
7. **Re-run verification.** Re-run `scripts/audit_list_pagination.py` via
   `verify_state` and confirm zero `CRITICAL` findings.

## STOP and Escalation Rules

- `STOP` if no list, grid, or table template/script exists in the provided input
  (emit `[ESCALATE]` requesting target files).
- `STOP` if replacing server-rendered `<a href>` pagination with a JS-only
  `Show More` button would orphan deep pages from crawlers without a
  `<noscript>`, static directory, or `sitemap.xml` fallback (`[SEO-ORPHAN-RISK]`).
- `STOP` if a `Show More` button removes itself on final batch without moving
  focus to the first newly revealed item (`[FOCUS-LOSS-RISK]`).
- `ESCALATE` if total dataset size exceeds `1,000` items and requires backend
  cursor/keyset pagination API changes outside frontend scope.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No script runner (`run_verifier` unavailable):** Audit batch sizing,
  progress count copy, `aria-live="polite"`/`role="status"`, `tabindex="-1"`
  focus handoff, and crawlable `<a href>`/`<noscript>` fallbacks manually from
  source; tag `[UNVERIFIED-LOCAL-RUN]` and print the exact
  `python scripts/audit_list_pagination.py <target-dir> --format json` command.
- **No JS runtime / static HTML only:** Recommend server/build-time `<a href>`
  pagination with self-referencing canonicals (`rel="canonical"`).

## Output Contract

Use exactly these headings, in order:

```markdown
## List Pagination UX Report

### Pattern Decision
- Chosen pattern (`Show More` / `Numbered Pagination` / `Bounded List`), rationale, and desktop vs. mobile batch sizes

### Findings
| Severity | Check | Location | Evidence | Minimal Fix |
|---|---|---|---|---|

### Accessibility & SEO Checks
- Focus handoff (`tabindex="-1"`), pre-existing `aria-live="polite"` status region, filter-reset behavior, and crawler link path

### Verification Evidence
- Verifier command, exit code, and blocker/warning counts (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations
- `[ESCALATE]` / `[STOP]` items or `none`
```

## Gotchas

- **Unquantified "Load More" buttons:** A bare `Load More` button with no
  `Showing X of Y` context increases abandonment and hides catalog size.
- **Resetting scroll or losing expansion on modal close:** Preserve visible
  batch count when inspecting an item and returning to the list.
- **Misaligned grid rows:** In a 3-column desktop grid, pick multiples of `3`
  (or `6`, e.g., `24`) so the last visible row before `Show More` is full rather
  than leaving awkward orphan cells.
- **Wrong skill boundary:** Hand off filter-toolbar progressive disclosure to
  `progressive-ux-architect`, SQL `LIMIT`/`OFFSET` tuning to
  `sql-query-optimizer`, and full static directory generation to
  `programmatic-seo-architect`.
