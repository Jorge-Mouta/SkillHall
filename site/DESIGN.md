# SkillHall Design System (`site/DESIGN.md`)

> **Visual Thesis:** *Archival Technical Specimen & Proving-Ground Index* — calm, high-contrast engineering instrumentation pairing deliberate dark midnight-slate / cool-ivory surfaces, Cobalt Precision interactive chrome, per-domain architectural geometry, and tabular monospace telemetry.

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
| **Brand Mode** | Hero band, `#guide` introduction, `verification.html`, `about.html`, OpenGraph cards (`1200×630`), pre-rendered domain/pack landing headers | Editorial authority: generous vertical rhythm, atmospheric cobalt+emerald radial wash over masked `24px` dot grid (`opacity <= 0.35`), custom **Colonnade & Apex Seal** SVG emblem, tight display tracking (`-0.03em`), calm reading measure (`68ch`–`78ch`). |
| **Product Mode** | Sticky `56px` navbar, Spotlight search, Domain tabs, Copy Mode utility strip, Grid cards, SteamDB-style Dense Table, Floating Glass Pack Dock, 4-Tab Inspector Modal, `API / Agents` drawer, Suggest Skill modal | High-density instrumentation: `1px` hairline borders, `tabular-nums` alignment on all counts/tokens/versions, instant scanability, one clear primary action per card (`Copy`), compact icon-only secondary tools with downward-safe tooltips, zero decorative bloat. |

---

## 3. OKLCH Color Token Architecture (Dark-First + Light Polarity)

Dark mode (`:root`) is the default polarity; Light mode (`:root[data-theme="light"]`) activates via `localStorage("skillhall-theme")` or first-visit `prefers-color-scheme: light` with an inline no-flash `<head>` script.

### Core Surfaces & Ink Tokens

| Token | Dark (`:root`) | Light (`[data-theme="light"]`) | Role |
| :--- | :--- | :--- | :--- |
| `--bg` | `oklch(0.155 0.015 260)` | `oklch(0.985 0.004 248)` | Page canvas |
| `--bg-subtle` | `oklch(0.185 0.018 260)` | `oklch(0.962 0.007 248)` | Recessed chrome / code wells |
| `--card` | `oklch(0.210 0.022 260)` | `oklch(1.000 0.000 0)` | Elevated cards, modals, drawers |
| `--card-hover` | `oklch(0.245 0.026 260)` | `oklch(0.945 0.010 248)` | Interactive hover surface |
| `--text` | `oklch(0.980 0.004 248)` | `oklch(0.205 0.028 260)` | Primary ink |
| `--text-secondary` | `oklch(0.865 0.016 250)` | `oklch(0.365 0.032 256)` | Body summaries & descriptions |
| `--text-muted` | `oklch(0.680 0.028 255)` | `oklch(0.495 0.028 255)` | Metadata, labels, timestamps |
| `--brand` | `oklch(0.623 0.214 259)` | `oklch(0.546 0.245 263)` | Cobalt Precision signature accent |
| `--btn-primary-bg` | `oklch(0.546 0.245 263)` | `oklch(0.546 0.245 263)` | Primary CTA background (`>= 5.1:1` with white ink) |
| `--emerald` | `oklch(0.696 0.170 162)` | `oklch(0.550 0.155 162)` | Strictly `Verified 2×2`, copy checkmarks, positive lift |
| `--amber-dot` | `oklch(0.769 0.188 70)` | `oklch(0.600 0.165 65)` | Strictly `Layer 1` status dot & deprecation notices |
| `--sponsor` | `oklch(0.645 0.246 16)` | `oklch(0.586 0.253 17)` | Top-bar `Support` heart & sponsor disclosure tint |

### Per-Domain Accent Signatures (`[data-domain]`)

Applied exclusively to domain tab icons/underlines, card top `2px` hairline accent, `domain /` label, and subtle masked geometric SVG motifs (`opacity: 0.11` rest → `0.22` hover):

| Domain | `--domain-accent` (Dark) | `--domain-text` (Light, `>= 5:1`) | Geometric Motif |
| :--- | :--- | :--- | :--- |
| `code` | `oklch(0.746 0.160 232)` | `oklch(0.470 0.135 235)` | Diagonal AST bracket & node lattice |
| `core` | `oklch(0.714 0.180 293)` | `oklch(0.455 0.215 292)` | Concentric compass arcs & seal crosshairs |
| `design` | `oklch(0.712 0.194 13)` | `oklch(0.505 0.210 15)` | Golden-ratio wireframe grid & ticks |
| `ops` | `oklch(0.765 0.177 163)` | `oklch(0.475 0.135 162)` | Telemetry dot matrix & terminal pulse |
| `research` | `oklch(0.828 0.189 84)` | `oklch(0.495 0.140 68)` | Optical focal rings & prism lines |
| `security` | `oklch(0.704 0.191 22)` | `oklch(0.505 0.205 25)` | Hexagonal cryptographic shield mesh |
| `writing` | `oklch(0.777 0.152 181)` | `oklch(0.475 0.115 182)` | Editorial baseline rules & margin ticks |
| `data` | `oklch(0.789 0.154 211)` | `oklch(0.475 0.125 215)` | Precision matrix grid & column bars |

### Verified WCAG 2.1 Contrast Pairs

- Dark primary body text: `oklch(0.980 0.004 248)` on `oklch(0.155 0.015 260)` (target `>= 4.5:1`)
- Dark secondary body text: `oklch(0.865 0.016 250)` on `oklch(0.210 0.022 260)` (target `>= 4.5:1`)
- Dark muted metadata text: `oklch(0.680 0.028 255)` on `oklch(0.210 0.022 260)` (target `>= 4.5:1`)
- Light primary body text: `oklch(0.205 0.028 260)` on `oklch(1.000 0.000 0)` (target `>= 4.5:1`)
- Light secondary body text: `oklch(0.365 0.032 256)` on `oklch(1.000 0.000 0)` (target `>= 4.5:1`)
- Light muted metadata text: `oklch(0.495 0.028 255)` on `oklch(0.945 0.010 248)` (target `>= 4.5:1`)
- Primary button ink: `#ffffff` on `#2563eb` (target `>= 4.5:1`)

---

## 4. Typography & Self-Hosted Font Contract (`site/fonts/`)

- **Zero external font CDNs:** Never load Google Fonts, Bunny Fonts, or third-party CSS `@import`s.
- **No fake `.woff2` stubs:** Never commit zero-byte or placeholder `.woff2` files. Real self-hosted font binaries (`InterVariable.woff2` / `JetBrainsMono-Regular.woff2`) may be dropped into `site/fonts/` following `site/fonts/README.md` with `font-display: swap`; when absent, clean local fallback stacks apply without broken `@font-face` requests:
  - `--sans`: `"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`
  - `--mono`: `"JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`
- **Modular Type Scale:**
  - `H1` (Brand hero): `clamp(26px, 3vw, 34px)`, weight `700`, tracking `-0.03em`, line-height `1.15`
  - `H2` (Section / Page title): `20px`–`24px`, weight `650`, tracking `-0.02em`
  - `Card Title`: `15px`, weight `600`, tracking `-0.02em`
  - `Body`: `14px`, line-height `1.55`
  - `Meta / Telemetry`: `12px`, `--mono`, `font-variant-numeric: tabular-nums`

---

## 5. Spacing Rhythm, Elevation & Component Rules

- **Base grid:** `4px` micro-unit (`4 / 8 / 12 / 16 / 20 / 24 / 32 / 48`).
- **Max container width:** `1200px` (registry), `860px` (long-form documentation pages & Inspector modal).
- **Sticky Navbar:** `56px` height, frosted `backdrop-filter: blur(12px)`, tooltips open **downward** (`top: calc(100% + 8px)`) and right-align on `:last-child`.
- **Above-the-fold rule:** At `1440×900`, the hero, Spotlight search (`48px`), domain toolbar, and first 2 rows of skill cards are visible without scrolling.
- **Border radii:** `6px` badges/keycaps (`--radius-sm`), `8px` buttons/inputs (`--radius-md`), `12px` cards (`--radius-lg`), `14px` floating dock & modal (`--radius-xl`).
- **Monetization Slot Invariant (Stage 4):** One fixed-height (`min-height: 52px`, `CLS = 0`) clearly disclosed `Sponsored` / `Supported by` slot separated visually and structurally from Gate 7 verification badges and rankings.
- **Motion:** Transitions `<= 160ms` opacity/border/background only; full `prefers-reduced-motion: reduce` disablement.

---

## 6. Iconography & OpenGraph Contract

- **Signature Emblem:** `32×32` architectural **Colonnade & Apex Seal** (`site/favicon.svg`, inline navbar SVG) — rounded `rx="8"` midnight frame, pediment + cobalt apex diamond, 3 vertical Hall pillars, grounded plinth.
- **Icon Language:** `24×24` viewBox, `1.65px`–`1.85px` stroke, round linecaps/joins, inline SVG only via `createElementNS` (zero `innerHTML`, zero icon font CDNs).
- **OpenGraph & Social Cards:**
  - Default site card: `1200×630` PNG (`og-image.png`) + vector source (`og-image.svg`).
  - Programmatic per-skill / per-domain / per-pack cards (Stage 2): build-time static `1200×630` SVGs under `_site/og/` with `64px` safe margins, `<= 60` char title, `<= 140` char subtitle, and required `og:title`, `og:description`, `og:image`, `twitter:card` keys.
