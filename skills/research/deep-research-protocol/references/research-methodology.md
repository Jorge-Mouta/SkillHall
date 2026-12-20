# Research Methodology Reference

## Table of Contents

1. [Source Reliability Ladder](#1-source-reliability-ladder)
2. [4-Angle Query Decomposition Matrix](#2-4-angle-query-decomposition-matrix)
3. [Quantitative Spec Extraction Checklist](#3-quantitative-spec-extraction-checklist)
4. [Triangulation and Tradeoff Template](#4-triangulation-and-tradeoff-template)
5. [Action Map and Verification Handoff](#5-action-map-and-verification-handoff)
6. [Audit Gate Checklist](#6-audit-gate-checklist)

---

## 1. Source Reliability Ladder

Evaluate every candidate source before citing it. Never mix unverified
commentary into normative specs without an explicit uncertainty tag.

| Tier | Source Class | Examples | Default Handling |
|---|---|---|---|
| **Tier 1 (Primary)** | Normative specifications, official docs, standards, reference source code, reproducible benchmarks | RFC 9110, WCAG 2.2, ECMA-262, W3C specs, MDN reference pages, official library API docs, tagged upstream source code, published benchmark repos with methodology | Preferred basis for concrete specs; record exact version, section, or release date. |
| **Tier 2 (Practitioner)** | Engineering postmortems, architecture writeups, design-system engineering blogs with measurements | Production incident reports, browser engine blog posts, design-system migration notes publishing exact tokens or before/after latency | Acceptable to corroborate Tier 1 or reveal real-world failure modes; cite alongside a second independent source. |
| **Tier 3 (Commentary)** | SEO listicles, undated tutorials, recycled summaries, vendor marketing pages without methodology | Top-10 roundups, AI-rewritten docs summaries, unsourced social threads, vague best-practice posts | **Avoid** for normative claims; if no Tier 1/2 source exists, downgrade the finding to `[UNVERIFIED]`. |

### Independence Test

Two sources are **independent** only when they do not share the same upstream
citation, press release, or copied example. Two blog posts quoting the same
benchmark count as **1 source**, not 2. Trace every statistic back to its
earliest primary document.

---

## 2. 4-Angle Query Decomposition Matrix

Before issuing broad searches, split the research topic into 3-5 orthogonal
sub-questions covering all four angles. Formulate specific technical queries
per angle instead of a single generic prompt.

| Angle | Goal | Query Pattern | Evidence Required |
|---|---|---|---|
| **(a) Authoritative Specs & Standards** | Capture normative rules, defaults, limits, and deprecations | `<topic> specification RFC OR W3C OR official docs <version>` | Exact standard ID, section, URL, required behavior, and version pin |
| **(b) Practitioner Implementations** | Inspect how mature teams actually build it | `<design-system-or-library> <component> source code implementation` | Concrete token names, state machines, API shapes, or repo paths |
| **(c) Measurable Tokens & Tradeoffs** | Quantify constraints, budgets, and competing options | `<topic> benchmark latency OR size OR contrast ratio threshold` | Numeric values (`px`, `rem`, `ms`, `%`, `:1`, `#hex`, `>=`, `<=`, `vX.Y`) and environment scope |
| **(d) Failure Modes & Anti-Patterns** | Catch regressions, edge cases, and over-engineering traps | `<topic> pitfalls regression anti-pattern accessibility OR performance bug` | Specific symptom, trigger condition, and corrective constraint |

### Example Decomposition: Interactive UI Buttons and Focus Highlights

- **Q1 (Spec):** WCAG 2.2 AA contrast (`4.5:1` text, `3:1` UI boundaries/focus indicators) and target size (`>= 24px` minimum, `44px` touch target guidance).
- **Q2 (Practitioner Impl):** Major open design systems' token naming for rest, hover, active, disabled, and `:focus-visible` states without layout shift.
- **Q3 (Thresholds/Tradeoffs):** Focus ring offset (`2px`), ring thickness (`2px`), transition duration (`<= 150ms`), and `prefers-reduced-motion` override tradeoff.
- **Q4 (Failure Modes):** Removing `outline: none` without a `>= 3:1` replacement, relying on color alone for active state, or sub-`24px` hit targets causing touch mis-taps.

---

## 3. Quantitative Spec Extraction Checklist

Every extracted takeaway inside `Extracted Specs / Findings` must pass all
checks below before it enters the final brief:

- **Exact value present:** Includes a measurable parameter (for example, `>= 4.5:1`, `<= 120ms`, `0.875rem`, `2px`, `#0f172a`, `rgba(15, 23, 42, 0.08)`, `v2.2`, `99th percentile`).
- **Unit and scope stated:** Specifies viewport, device, runtime version, dataset size, or user tier where the number holds.
- **Zero vague adjectives:** Replaces filler phrases like "fast", "clean", "nice spacing", "accessible", or "modern" with numeric thresholds or verifiable states.
- **Source locator recorded:** Links the parameter to at least one source ID (`[S1]`) plus section, line, or release version.
- **Uncertainty tagged:** Any parameter lacking primary verification carries `[UNVERIFIED]` or (in offline mode) `[UNVERIFIED-NO-WEB]`.

### Weak vs. Decision-Grade Comparison

| Weak Statement (Reject) | Decision-Grade Spec (Accept) |
|---|---|
| "Ensure buttons have good contrast." | Button label text maintains `>= 4.5:1` contrast against background; non-text focus ring and border maintain `>= 3:1` (WCAG 2.2 SC 1.4.3, 1.4.11). |
| "Keep cache responses fast and fresh." | Serve stale-while-revalidate up to `60s`, hard max-age `300s`, p95 cache-hit latency `<= 15ms` under `1000 rps` (RFC 9111 Section 4.2, benchmark note). |
| "Use comfortable padding and transitions." | Interactive target `>= 44px` height on touch viewports, padding `0.5rem 1rem`, hover transition `120ms ease-out`, disabled under `prefers-reduced-motion: reduce`. |

---

## 4. Triangulation and Tradeoff Template

Use this structure when reconciling two or more independent sources. Never
silently average conflicting numbers or hide version drift.

```markdown
### Claim / Rule: <short label>
- **Source A ([S1], Tier 1, version/date):** <exact quote or numeric spec>
- **Source B ([S2], Tier 1/2, version/date):** <exact quote or numeric spec>
- **Agreement status:** `ALIGNED` | `TRADEOFF` | `VERSION_DRIFT` | `UNVERIFIED`
- **Decision rule:** <chosen parameter + condition when alternate applies>
- **Do:** <concrete positive requirement with numeric token>
- **Avoid / Anti-Pattern:** <concrete failure mode or practice to reject>
```

---

## 5. Action Map and Verification Handoff

Every research brief must close by wiring extracted specs directly to target
files or components and deterministic checks so builders do not reinterpret
requirements during implementation:

| Target File / Component | Spec ID | Change Required | Deterministic Check |
|---|---|---|---|
| `path/to/component.css` | `SPEC-01` | Apply token/value constraint | Contrast audit >= `4.5:1` and `>= 3:1` boundary |
| `path/to/module.py` | `SPEC-02` | Enforce timeout / threshold | Unit test asserting boundary at exact limit |
| `path/to/doc.md` | `SPEC-03` | Pin API version / caveat | Static grep or schema check against version string |

---

## 6. Audit Gate Checklist

Run `scripts/audit_research_brief.py <brief-path> --min-sources 3 --format json`
before marking a brief complete. The script deterministically checks:

1. Required section coverage (`Queries` / `Sub-questions`, `Sources` / `References`, `Extracted Specs` / `Findings`, `Anti-Patterns` / `Tradeoffs`, `Action Map` / `Verification`).
2. Minimum distinct cited sources (`>= --min-sources` URLs or named primary standards).
3. Quantitative token density inside the extracted specs section (`px`, `rem`, `em`, `ms`, `%`, `:1`, `#hex`, `rgba`, `>=`, `<=`, `v[0-9]`).
4. Absence of unresolved placeholder markers and empty citation stubs.

When operating offline without live search access, preserve honest epistemic
status with `[UNVERIFIED-NO-WEB]` and record the exact follow-up queries to run
once primary documents become reachable.
