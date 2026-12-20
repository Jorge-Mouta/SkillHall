# Scannable Product Copy Reference

Reference contract for `writing/product-microcopy-architect`. Load this guide
before rewriting feature banners, hero value propositions, or product callouts.

## Table of Contents

1. [NN/g Scan Research and Word-Budget Table](#1-nng-scan-research-and-word-budget-table)
2. [F-Pattern and Z-Pattern Scan Layout Rules](#2-f-pattern-and-z-pattern-scan-layout-rules)
3. [Before/After Run-On to Triad Rewrite Patterns](#3-beforeafter-run-on-to-triad-rewrite-patterns)
4. [CTA Specificity Rules](#4-cta-specificity-rules)
5. [Visual Hierarchy and Proximity Ratio Table](#5-visual-hierarchy-and-proximity-ratio-table)
6. [Developer Product Truth Lexicon](#6-developer-product-truth-lexicon)

---

## 1. NN/g Scan Research and Word-Budget Table

Nielsen Norman Group (NN/g) eye-tracking and usability studies consistently
show that roughly **79% of web visitors scan** a page while only **16% read
word-for-word**. Product banners win or lose comprehension in under three
seconds, so every layer carries a strict word and character budget:

| Element | Ideal Target | Audit Warning (`MODERATE`) | Hard Blocker (`CRITICAL`) | Role in Scan |
|---|---|---|---|---|
| Banner / Hero Headline | `3-6` words, `<= 60` chars | `> 65` chars | — | Names the outcome or capability immediately |
| Single-Breath Subhead | `<= 16` words (`45-70ch`) | `> 18` words (default cap) | `> 28` words | One plain-English sentence explaining how or why |
| 3-Beat Benefit Triad item | `2-5` words each (3 items) | — | — | Splits compound clauses into parallel verb-first beats |
| Primary / Secondary CTA | `2-4` words, `<= 30` chars | `> 32` chars or vague label | — | States the exact action and next state |
| Placeholder / Stub Copy | `0` occurrences | — | Any match | Unfinished copy never ships to live pages |
| Empty Superlatives | `0` occurrences | Any match | — | Replaces hype with verifiable facts |

When a product banner tries to explain *who it is for*, *three distinct
capabilities*, and *the security guarantee* inside one sentence, move the
capabilities out of the subhead and into a 3-beat benefit triad.

---

## 2. F-Pattern and Z-Pattern Scan Layout Rules

Match copy structure to natural eye movement across desktop and mobile
viewports:

- **Z-Pattern (Hero & Feature Banners):** Place the strongest value claim on
  the top-left anchor (`Headline` -> `Subhead`), keep secondary proof aligned
  directly beneath (`Benefit Triad`), and terminate on the primary action
  (`Task-Specific CTA`).
- **F-Pattern (Catalogs, Split Banners, Comparison Rows):** Front-load the
  first two words of every headline and triad item with concrete nouns or
  verbs (`Ship`, `Copy`, `Inspect`, `Verify`, `Compare`, `Export`) rather than
  filler openings (`Our platform helps you...`, `Introducing a new way to...`).
- **Measure discipline:** Wrap prose subheads at `45-70ch`. Beyond `75ch`, eyes
  lose the start of the next line on desktop monitors.
- **No noisy pill soup:** Avoid wrapping every short benefit in a saturated
  rounded badge. A quiet inline list paired with monochrome checkmark icons
  preserves a single visual focal point on the primary CTA.

---

## 3. Before/After Run-On to Triad Rewrite Patterns

Draw on modern developer product marketing craft (Stripe, Linear, Vercel,
PostHog): state what the tool does in concrete, falsifiable language and let
structure carry rhythm.

### Pattern A: Developer Tool Banner

- **Before (27-word run-on subhead, generic CTA):**
  - Headline: `The All-in-One Next-Generation Skill Catalog Built for Modern Engineering Teams` (77 chars)
  - Subhead: `Discover, evaluate, and install verified agent skills across your repositories automatically while ensuring complete security hygiene and deterministic repeatability with zero external dependencies.` (23 words, 3 stacked clauses)
  - CTA: `Get Started`
- **After (scannable headline + single-breath subhead + 3-beat triad + specific CTA):**
  - Headline: `Verified skills, ready to install` (33 chars, 5 words)
  - Subhead: `Match repository needs to tested workflows without external dependencies.` (9 words)
  - Benefit Triad:
    - `✓ Match repo capabilities`
    - `✓ Inspect offline checks`
    - `✓ Install in one command`
  - CTA: `Copy Setup Prompt` (17 chars)

### Pattern B: Analytics / Observability Callout

- **Before:**
  - Headline: `Revolutionary Real-Time Event Analytics Platform` (48 chars, fluff)
  - Subhead: `Our seamless platform helps engineering and product teams effortlessly track user events, inspect funnels, and debug session errors across web and mobile apps.` (22 words)
  - CTA: `Learn More`
- **After:**
  - Headline: `Debug product drops faster` (26 chars, 4 words)
  - Subhead: `Tie every funnel drop directly to the session trace behind it.` (11 words)
  - Benefit Triad:
    - `✓ Query raw SQL events`
    - `✓ Replay failing sessions`
    - `✓ Alert on metric drift`
  - CTA: `View sample trace` (17 chars)

### Pattern C: Deployment / Preview Feature Strip

- **Before:**
  - Headline: `Seamless Preview Environments for Every Branch` (46 chars, fluff)
  - Subhead: `Automatically build, deploy, and share isolated preview URLs on every pull request so reviewers can test visual diffs, check logs, and approve changes faster.` (23 words)
  - CTA: `Click Here`
- **After:**
  - Headline: `Preview every pull request` (26 chars, 4 words)
  - Subhead: `Every branch pushes to an isolated URL with build logs attached.` (11 words)
  - Benefit Triad:
    - `✓ Build on every push`
    - `✓ Share isolated URLs`
    - `✓ Tail live deploy logs`
  - CTA: `Inspect live preview` (20 chars)

### Rewrite Checklist

1. Cut introductory throat-clearing (`Our tool lets you...`, `Now you can...`).
2. Keep one concrete idea per subhead sentence (`<= 16` words ideal).
3. Convert every `X, Y, and Z` compound promise into 3 parallel verb-first
   items (`2-5` words each).
4. Replace unverified modifiers with inspectable facts drawn strictly from the
   target project.

---

## 4. CTA Specificity Rules

Buttons answer one question: **"What happens the instant I click this?"**

| Avoid (Vague / Generic) | Prefer (Verb-First, Specific) |
|---|---|
| `Submit` | `Save banner copy` / `Send audit request` |
| `Click Here` | `Download CLI` / `Open spec` |
| `Learn More` | `View prompt` / `Read benchmark notes` |
| `Read More` | `Inspect full diff` / `See rule table` |
| `Get Started` | `Copy Setup Prompt` / `Run local check` |

Rules:
- Start with a concrete action verb (`Copy`, `View`, `Download`, `Inspect`,
  `Compare`, `Run`, `Open`, `Export`).
- Stay at or under `30` characters (`32` max in automated audit) so buttons
  never wrap awkwardly on `390px` mobile screens.
- Reserve high-contrast primary fill styling for a single primary CTA per
  banner; demote secondary actions to quiet outline or link styling.
- Keep `aria-label` aligned with the visible verb-first label so screen
  readers and sighted users hear the same commitment.

---

## 5. Visual Hierarchy and Proximity Ratio Table

Microcopy only scans fast when typography and spacing separate roles clearly:

| Property | Headline | Subhead | Benefit Triad Item | Primary CTA |
|---|---|---|---|---|
| Font Weight | `600-700` | `400` | `400-500` | `500-600` |
| Size Ratio | `>= 1.2x` subhead | `1.0x` baseline | `0.875-0.95x` subhead | `0.875-1.0x` subhead |
| Ink Contrast | Primary ink | Secondary ink (`>= 4.5:1`) | Secondary or primary ink | High-contrast button text |
| Max Measure | `<= 60` chars | `45-70ch` | `2-5` words (single line) | `<= 30` chars (`nowrap`) |
| Spacing Below | `4-6px` to subhead | `12-16px` to triad or `16-24px` to CTA | `16-24px` to CTA | Section padding |

Tight headline-to-subhead proximity (`4-6px`) binds the title and explanation
as one cognitive unit (Gestalt Law of Proximity). Generous separation
(`16-24px`) before the primary CTA gives the button clear breathing room so
the eye lands naturally at the end of the scan.

---

## 6. Developer Product Truth Lexicon

Replace unfalsifiable hype words with concrete engineering truths:

| Flagged Term | Why Cut It | Concrete Replacement Pattern |
|---|---|---|
| `revolutionary` | Claims novelty with zero proof | Name the specific mechanism or workflow change |
| `game-changing` | Editorial hype that erodes trust | State the measured before/after difference |
| `synergy` | Empty corporate filler | Name the two tools or steps that connect |
| `best-in-class` | Unverifiable superlative | Cite the benchmark, test suite, or exact limit |
| `seamless` | Overused promise | Describe the exact friction removed (e.g., `zero config`) |
| `Lorem ipsum` / `TBD` / `Coming soon` | Incomplete placeholder | Block release until real approved copy is supplied |

Never invent metrics, user counts, latency numbers, or test outcomes to make a
banner sound punchier. If a quantitative claim lacks verified backing in the
workspace, omit the number and state the verifiable capability directly.
