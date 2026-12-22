# SkillHall Design System (`site/DESIGN.md`)

> **Visual Thesis:** *The illustrated catalogue* — The Night Archivist introduces the Hall; its arched companion prints, broad display type, ruled contract slips and the warm day/night paper system carry the archive through browsing and reading. Dense controls, tabular measurements and receipt-backed evidence remain legible.

---

## 1. Brand Identity & Voice Contract

- **Canonical Name:** `SkillHall`
- **Short Descriptor:** `Contract-Tested Agent Skills`
- **Positioning Sentence:** `Open registry of contract-tested, portable agent skills — linted, benchmarked against no-skill baselines, and vendor-free.`
- **Three Voice Attributes:**
  1. **Empirical:** Prefer measured quantities (`~1.6k tok`, `pass^3`, `5.17:1`, `SHA-256`) over vague claims.
  2. **Architectural:** Structured, terse, scannable prose with clear hierarchy and explicit boundaries.
  3. **Honest:** Never disguise static `Layer 1` drafts as live `Verified 2×2` benchmarks or hide sponsorship disclosures.
- **Three Anti-Attributes (Strictly Banned):**
  1. **No AI hype lexicon:** Never use *delve*, *unlock*, *seamless*, *supercharge*, *revolutionize*, *elevate*, *game-changing*, or *effortlessly*.
  2. **No neon-slop chrome:** Never use purple/cyan neon drop-shadow glows, rainbow tag soup, thick `2px` card borders, or `translateY(-6px)` bounce effects.
  3. **No unverified trust theater:** Never mix monetization slots with Gate 7 verification badges or emit placeholder `Lorem` / `TBD` copy.

---

## 2. Mode Separation: Brand Mode vs. Product Mode

| Mode | Surfaces | Visual Character & Layout Rules |
| :--- | :--- | :--- |
| **Brand Mode** | Hero band, `#guide` introduction, `verification.html`, `about.html`, OpenGraph cards (`1200×630`), pre-rendered domain/pack landing headers | Editorial authority: original foreground prints, the **Folded S** emblem, display serif titles, solid paper surfaces and ruled sections; calm reading measure of approximately 68–78 characters. |
| **Product Mode** | Sticky `56px` navbar, Spotlight search, Domain tabs, Copy Mode utility strip, Grid cards, Ruled dense ledger, Selected Pack Dock, 5-Tab Inspector Modal, `API / Agents` drawer, Suggest Skill modal | High-density catalogue: thin sheet keylines, a second foot rule, tabular measurements, one foreground print per illustrated result, clear Copy and Inspect actions, and compact secondary tools with safe tooltips. The table keeps only the small domain icons. |

---

## 3. Color Token Architecture (Dark-First + Light Polarity)

Dark mode (`:root`) is the default polarity; Light mode (`:root[data-theme="light"]`) activates via `localStorage("skillhall-theme")` or first-visit `prefers-color-scheme: light` with an inline no-flash `<head>` script.

### Core Surfaces & Ink Tokens

| Token | Dark (`:root`) | Light (`[data-theme="light"]`) | Role |
| :--- | :--- | :--- | :--- |
| `--bg` | `#0d1527` | `#f1eadb` | Page canvas |
| `--bg-subtle` | `#111d31` | `#e9dfcb` | Recessed chrome / code wells |
| `--card` | `#17233b` | `#fffaf0` | Elevated cards, modals, drawers |
| `--card-hover` | `#202f49` | `#f8efdc` | Interactive hover surface |
| `--text` | `#fff0d0` | `#14203b` | Primary ink |
| `--text-secondary` | `#d0dbe6` | `#354057` | Body summaries & descriptions |
| `--text-muted` | `#a4b5cb` | `#566078` | Metadata, labels, timestamps |
| `--border-strong` | `#8192ac` | `#8e806b` | Meaningful rules and control boundaries |
| `--brand` | `#95bcff` | `#244fab` | Cobalt Precision signature accent |
| `--btn-primary-bg` | `#2563eb` | `#2563eb` | Primary CTA background (`>= 5.1:1` with white ink) |
| `--emerald` | `#10b981` | `#10b981` | Contract verification, copy checkmarks, and receipt-backed lift |
| `--amber-dot` | `#f59e0b` | `#d97706` | Unknown or unverified status and deprecation notices |
| `--sponsor` | `#f43f5e` | `#e11d48` | Top-bar `Support` heart & sponsor disclosure tint |

### Per-Domain Accent Signatures (`[data-domain]`)

Domain text and the selected arch/tick, tab icon/underline and ledger dots retain their semantic accents. Bookplates use independent midnight, bone, cobalt and persimmon image inks. One original vector file per subject lives in `site/art/` and is resolved by the shared stylesheet from trusted local paths. Every plate is decorative and has separate visible domain text. The default is a folded sheet; bundles use bound leaves and empty results use an open arch.

| Domain | `--domain-accent` (Night) | `--domain-text` (Day) | Bookplate subject |
| :--- | :--- | :--- | :--- |
| `code` | `#38bdf8` | `#03578a` | Brackets and diagonal cut |
| `core` | `#a78bfa` | `#6d28d9` | Open compass and arc |
| `design` | `#fb7185` | `#be123c` | Paper shears |
| `ops` | `#34d399` | `#066442` | Lever press |
| `research` | `#fbbf24` | `#8e440b` | Beam-splitting prism |
| `security` | `#f87171` | `#b91c1c` | Key and keyhole |
| `writing` | `#2dd4bf` | `#0d6258` | Heron quill and nib |
| `data` | `#22d3ee` | `#075e70` | Three offset index leaves |

### WCAG 2.1 Contrast Pairs

Normal text targets 4.5:1. Large text, focus indicators and meaningful control boundaries target 3:1. Slip title, body and metadata ratios are 13.90, 11.16 and 7.50 at night, and 15.53, 9.98 and 6.04 by day. White ink on the cobalt primary action is 5.17:1. The slip Copy button inverts the display ink against the opposing paper color.

---

## 4. Typography & Self-Hosted Font Contract (`site/fonts/`)

- **Zero external font CDNs:** Never load Google Fonts, Bunny Fonts, or third-party CSS `@import`s.
- **No fake `.woff2` stubs:** Never commit zero-byte or placeholder `.woff2` files. Real self-hosted font binaries (`inter-latin-wght-normal.woff2` / `jetbrains-mono-latin-wght-normal.woff2`) are shipped under `site/fonts/` following `site/fonts/README.md` with `font-display: swap`; when absent, clean local fallback stacks apply without broken `@font-face` requests:
  - `--sans`: `"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`
  - `--mono`: `"JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`
- **Modular Type Scale:**
  - `H1` (Brand hero): registry heading uses bold Georgia at 42/44 px, compact 28/30 px, with italics for agent skills. Document titles use the same local `--display` face at 34/38 px wide and 28/31 px compact.
  - Section and inspector titles: bold display serif 26/30 px, compact inspector 22/25 px.
  - Slip name: bold display serif 20/22 px; bundle title 22/25 px; compact ledger names remain Inter. Tracking approximately −0.02em.
  - Body: Inter 14/21 px with selectable text and original identifiers intact.
  - `Meta / Telemetry`: `12px`, `--mono`, `font-variant-numeric: tabular-nums`

---

## 5. Spacing Rhythm, Elevation & Component Rules

- **Base grid:** `4px` micro-unit (`4 / 8 / 12 / 16 / 20 / 24 / 32 / 48`).
- **Max container width:** `1200px` (registry), `860px` (long-form documentation pages & Inspector modal).
- **Sticky Navbar:** `56px` height, solid page-sized paper band, tooltips open **downward** (`top: calc(100% + 8px)`) and right-align on `:last-child`.
- **Above-the-fold rule:** At `1440×900`, the hero, Spotlight search (`48px`), domain toolbar, and first 2 rows of skill cards are visible without scrolling.
- **Border radii:** chiefly 4 px on slips, controls, dock and modal. Semantic verification pills retain their pill silhouette.
- **Monetization Slot Invariant (Stage 4):** One fixed-height (`min-height: 52px`, `CLS = 0`) clearly disclosed `Sponsored` / `Supported by` slot separated visually and structurally from Gate 7 verification badges and rankings.
- **Motion:** Transitions `<= 160ms` opacity/border/background only; full `prefers-reduced-motion: reduce` disablement.

---

## 6. Iconography & OpenGraph Contract

- **Signature Emblem:** `32×32` architectural **Folded S** (`site/favicon.svg`, inline navbar SVG) — rounded `rx="8"` midnight frame, two opposing diagonal cuts in the cobalt roof and pale floor strips.
- **Icon Language:** `24×24` viewBox, `1.65px`–`1.85px` stroke, round linecaps/joins, inline SVG only via `createElementNS` (zero `innerHTML`, zero icon font CDNs).
- **OpenGraph & Social Cards:**
  - Default site card: `1200×630` PNG (`og-image.png`) + vector source (`og-image.svg`).
  - All generated pages use the shared social image pair with their own canonical and descriptive metadata.

## 7. The Night Archivist, registry and evidence

The registry masthead uses an original, hand-drawn SVG editorial frieze, The Night Archivist (MIT, authored in this repository). A heron holds a folded contract in its beak against a persimmon moon and receding cobalt arcade. The bird and moon use shared vector paths in the two compositions. The display heading uses bold Georgia with italic agent skills. Inter and JetBrains Mono remain the product typefaces. The illustration's midnight, cobalt, bone and persimmon inks are independent of semantic status tokens. On desktop the 504 × 100 composition sits beside the copy. At widths of 1160 px or less, a distinct 96 × 88 close portrait preserves the paper and curved neck at compact widths, with the arcade omitted and metadata across the full width. At widths of 340 px or less the art yields to content. Search retains full width and height, and the agent setup prompt is a compact disclosure.

The central 288 units of the arcade divide evenly into sorted domain bays, mirrored by sill ticks in the portrait. The selected arch and tick receive the domain accent; All and Bundles clear the marker. Empty data or more than 12 domains suppress subdivisions while preserving the original drawing. Domain buttons own interaction and both compositions are decorative and non-focusable. The social source and PNG carry the same portrait.

The agent setup area is an open editorial handoff beneath search. A small cut-paper folder receives the folded contract using the same four art inks. The display heading and a single outcome sentence explain what pasting does. The actual opening sentence appears in monospace beside a text disclosure, with the primary Copy prompt action on the right. The full seven-step prompt stays collapsed until requested. On narrow screens the explanation comes first, then the excerpt, preview and Copy action. Below 360 px the decorative print yields to space for the text. Missing or invalid resolver pins disable copying and expose the reason in the preview.

Setup handoff review covered 14 viewport/theme pairs at 320, 360, 375, 390, 800, 981 and 1440 CSS pixels. At 1440 × 900 the setup row measured 63 px and two rows of results remained visible; at 390 × 844 the setup row measured 116 px and the first result ended at y=836. Browser checks passed keyboard preview-to-copy navigation, exact excerpt and clipboard parity, stable button width after copying, invalid digest and failed-registry recovery. The onboarding, UI craft and progressive disclosure verifiers reported no critical findings. A separate visual review compared the rendered desktop and mobile layouts against the design study.

Browse shows search, catalog tabs, domain buttons, results, Tools & Filters and active choices. Refine exposes tag, copy format, sort and view; every non-default choice has its own removal action. Inspect retains all five tabs, visible mode-specific copy labels and explicit Inspect actions. Each card reserves a 44 × 48 plate beside domain, version, status and a wrapping title. The summary begins at the full left margin. Topics are quiet underlined buttons, metadata is separate, and a ruled foot holds the inverted Copy action, Inspect, download and pack selection. Keyboard outline is independent of pack membership. At 340 px or less the card/inspector illustration yields to text. Bundle cards use bound leaves and stacked foot rules. The inspector reserves a 56 × 61 plate and facing Use when/Do not use paragraphs, with a compact single-column arrangement and scrollable full summary where necessary. Contract boundaries and the public sample link precede raw text; input and output share the same ruled margin. Guide, About, Verification, and generated skill/domain/pack pages use the same title hierarchy, shared print assets and separated sections.

Publication contract verification requires `verification.lint_status == PASS`; missing evidence is unknown. Extended `VERIFIED_2X2` receipts are independent and only receipt-backed lift fields may be displayed. Bundle verification requires evidence from its constituent skills.

### Implementation verification

Local design review (2026-12-21) retained before/after screenshots in ignored `scratch/hall-before/` and `scratch/hall-audit/`. The disposable site build verified 72 skills, 8 domains, 318 tags, 16 curated packs, 96 static directory pages, 403 JSON files and 99 sitemap URLs. `build_catalog.py` completed successfully. Design token and progressive UX checks passed (zero blockers and zero critical/moderate findings). Frontend lint passed with 16 pre-existing warnings for dark domain custom-property declarations, reduced from 22.

Chromium captures and receipt verification passed at 1440 × 900 and 390 × 844 in both themes. The first desktop card began at y=354 and the second row ended at y=862; the first mobile card ended at y=800. The captures reported no page or console errors, overflow, broken images, failed fonts or missing accessible labels. Additional loopback checks exercised grid/table and advanced override reset, domain selection and keyboard focus, copy mode and pack lockfile export, five inspector tabs, exact sample input/output, manifest absence/failure, isolated lint pass/fail/unknown, direct links, blocked storage, 320 px reduced-motion layout, and JavaScript-disabled static domain/bundle navigation. The shared social PNG is 1200 × 630. Actual browser zoom, screen-reader use and complete WCAG state contrast audit were outside this evidence; a 720 CSS-pixel viewport provided a narrow-layout proxy for 200% zoom.


### Night Archivist implementation review (2026-12-21)

The observed baseline and capability gap are recorded in [the art direction brief](../SKILLHALL-ART-DIRECTION.md). That baseline is the earlier rendered page, where the 60 × 18 px mobile fold lost its meaning; no controlled no-skill model trace or comparative preference evidence was collected. The new `design/responsive-illustration-director` v1.0.0 is a Layer 1 static contract with a pending empirical Gate 7. Its authoring contract and archive matched the pinned registry SHA-256 digests, its disjoint trigger suite and five eval oracles passed static lint, and five geometry fixtures passed their CLI assertions (edge contact, one-pixel intersection, undersized, clipped and invalid geometry). The rebuilt index resolves the previously uncovered need “responsive illustration composition” to the new skill at match score 0.95. This score measures resolver matching alone.

The catalog and integrity build verified 73 skills, 8 domains, 322 tags, 16 packs, 97 static directory pages, 408 JSON files and 100 sitemap URLs. Full skill lint and the authoring linter self-tests passed. Site design tokens and progressive UX checks passed; frontend lint has 0 blockers and 16 existing per-domain token warnings. The visual browser audit and receipt verification passed all four captures in ignored `scratch/archivist-audit/`. At 1440 × 900 in both themes the art frame measured 504 × 100, the first card started at y=353 and the second row ended at y=861.22. At 390 × 844 art measured 96 × 88 and the first actionable card ended at y=784.86. Additional Chromium checks exercised domain selection and keyboard focus, All/Bundles clearing, exact search for the new long skill name, copy-to-clipboard, inspector tabs and Escape, art visibility/containment, reduced motion and blocked font loads at narrow widths. No horizontal overflow or art intersection with copy, metadata, search or bootstrap strip was observed in the tested frames. The 1161/1160 breakpoint was checked on both sides. At 1440, both All and Code show all eight domain tabs without horizontal clipping; the Code capture retains the full writing label and count.

Manual review of the masthead captures at actual size: the carried sheet and blue folded corner are visible in both themes, the compact neck remains distinct against the moon, and the wide frieze leads left toward the title and full-width search. Selecting Code illuminates its first arch and corresponding compact tick; the tab's text and selected state remain authoritative. The light theme uses ink feathers and the dark theme uses bone feathers. The social preview is a 1200 × 630 local render of the shared vector illustration. These observations are an internal design review. No recognition/recall, blind comparison, complete WCAG state audit or screen-reader study was conducted.


### Illustrated catalogue implementation review (2026-12-21)

The [site-wide supplement](../SKILLHALL-SITEWIDE-ART-DIRECTION.md) is the accepted brief. Eleven original, MIT-licensed local bookplates were drawn in the repository. The eight companion pieces share a 44 × 48 unit arch with two ink polarities and a folded sill, plus folded-sheet, bundle and empty-arch variants. The shared CSS maps known domains to local assets and defaults unknown domains to the sheet. No artwork is fetched from an external host. The site build verifies every required SVG, including assets used by generated pages. The existing Night Archivist, header grouping and social preview are retained.

The final browser receipt in ignored `scratch/catalogue-audit/` passed four default captures and the independent receipt validator. The first card begins at y=353 in both 1440 × 900 themes, the first row is 258.59 px high and the second row ends within the 900 px viewport. At 390 × 844 the first complete card runs from y=528 to y=759.59. Actual-size scrolled previews include mixed grids, six repeated design-domain results, and all eight bookplates in a contact sheet. The repeated subject still reads at actual size, while long identifiers wrap at hyphens and footer actions align below quiet topic links. The same silhouette appears at inspector and static document headings. Guide, About, Verification, bundle and generated directory screenshots in day and night use the same print vocabulary, paper surfaces and display type. Final guide and panel screenshots omit transient menus and copied toasts.

The four viewport/theme browser sweep exercised domain selection and markers, All/Bundles, tag filtering, grid/ledger, copy format switching and clipboard payloads, simultaneous keyboard highlight and pack membership, pack lock export, all five inspector tabs, keyboard return, bundle expansion, empty-state reset, API drawer, suggestion dialog, Guide, and built skill, domain and pack URLs. Additional viewport checks at 320, 720, 1160 and 1161 CSS px deliberately blocked fonts and art; content, search and copy remained usable, with no page overflow. The 720 CSS-pixel narrow-layout proxy covers responsive reflow and does not stand for actual browser zoom. Nested static navigation also passed with JavaScript disabled. Focused tag, all four copy formats, long-name and tooltip bounds tests passed across 1440, 390 and 320 px in 16.9 seconds.

Palette checks computed WCAG ratios against the actual opaque page, sheet and hover colors. Minimum domain text ratios were 4.85 night and 5.25 day. Domain accents were at least 4.85 night and 4.47 day, and text on composited verified/unknown status surfaces was at least 5.77 night and 5.41 day. Links/focus and strong control borders met their 3:1 floor on those checked surfaces. These are bounded color-pair calculations and browser observations; full WCAG state, screen-reader, and user-recognition/recall studies remain unperformed.

Static checks passed full skill lint (0 blockers, 0 warnings), design token coverage/contrast (0 blockers, 0 warnings), progressive UX (0 critical/moderate findings, five dynamic-tab information findings), and frontend lint (0 blockers, 16 existing light/dark domain token warnings). The catalog and local integrity build verified 73 skills, 8 domains, 322 tags, 16 packs, 97 static directory pages, 408 JSON files and 100 sitemap URLs; the build took approximately 3.6 seconds in this session. No deployment or external submission was performed.

## Project bundle themes (2026-12-22)

Bundles opens the project theme overview. Theme cards reuse the domain bookplates and editorial display type, with bundle counts and short descriptions. Inside a theme, preserve the existing bundle cards, group them by work type and offer section shortcuts and a clear return to all themes. Themes and group membership are declared in `spec/curated.json`; a bundle may appear in multiple themes while remaining a single canonical artifact. Global search from the overview searches bundles across themes, selected-theme search is scoped, and All bundles preserves the flat view. Direct theme links and pre-rendered theme pages provide shareable and no-JavaScript discovery. Browser checks at 1440, 390 and 320 px confirmed keyboard theme and section navigation, back/forward, search, bundle copy/inspection, static pages and no page overflow.
