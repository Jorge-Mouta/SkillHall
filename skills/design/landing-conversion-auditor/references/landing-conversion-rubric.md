# Landing Conversion Audit Rubric

## Table of Contents

1. [Above-the-Fold Value Proposition and H1 Rules](#1-above-the-fold-value-proposition-and-h1-rules)
2. [Primary CTA Wiring and Hierarchy](#2-primary-cta-wiring-and-hierarchy)
3. [Concrete Proof Elements and Trust Signals](#3-concrete-proof-elements-and-trust-signals)
4. [Form Friction and Field Budgets](#4-form-friction-and-field-budgets)
5. [Metadata, Imagery, and Placeholder Copy](#5-metadata-imagery-and-placeholder-copy)
6. [Anti-Dark-Pattern Integrity Rules](#6-anti-dark-pattern-integrity-rules)
7. [Severity Taxonomy and Verifier Codes](#7-severity-taxonomy-and-verifier-codes)
8. [Qualitative Conversion Checklist](#8-qualitative-conversion-checklist)

## 1. Above-the-Fold Value Proposition and H1 Rules

A first-time visitor decides whether to stay or bounce within seconds. The hero section must establish three facts immediately:

1. **What it is:** Concrete category and mechanism (not abstract slogans).
2. **Who it helps:** Specific audience or workflow pain.
3. **What happens next:** One primary action matching page intent.

Heading structure rules:

- **Single `<h1>` (`MISSING_H1` / `MULTIPLE_H1`, `CRITICAL`):** Every landing page must contain exactly one `<h1>` stating the primary value proposition. Do not wrap the navbar logo in `<h1>`.
- Keep the `<h1>` scannable (roughly 5–12 concrete words) paired with a short supporting subheadline.

## 2. Primary CTA Wiring and Hierarchy

- **Actionable hero CTA (`MISSING_HERO_CTA`, `CRITICAL`):** The hero or above-the-fold region (outside `<nav>` and `<footer>`) must contain at least one actionable `<a href="...">` with a real target or an enabled `<button>`.
- **No dead links (`BROKEN_OR_PLACEHOLDER_CTA_HREF`, `CRITICAL`):** Links using `href=""`, bare `href="#"`, or `javascript:void(0)` break user trust, analytics tracking, and keyboard navigation.
- **Permitted in-page anchors:** Targeted anchors such as `href="#pricing"`, `href="#demo"`, or `href="#waitlist"` are valid when the target section exists.
- **Single focal action:** Favor one dominant primary CTA (e.g., "Start free trial", "Join the waitlist") and at most one subordinate secondary action (e.g., "View live demo").

## 3. Concrete Proof Elements and Trust Signals

Unbacked promises convert poorly compared with verifiable artifacts. Look for at least one concrete proof signal directly below or beside the hero:

- Interactive sandbox, runnable CLI snippet, or short product walkthrough.
- Real, annotated product screenshot or architecture diagram with descriptive `alt` text.
- Specific, verifiable metric or customer outcome tied to a named source or methodology.
- Clear pricing, open-source license, privacy commitment, or transparent cancellation/refund terms.

Reject empty hype markers: unattributed "10x faster" claims, generic logo bars with fake icons, and anonymous 5-star badges.

## 4. Form Friction and Field Budgets

Every required input increases drop-off probability:

- **Waitlist / newsletter ideal:** `1–2` fields (email, optional first name).
- **Lead / free-trial ideal:** `<= 4` fields total.
- **Static blocker threshold (`BLOATED_FORM_FIELDS`, `MODERATE`):** Any `<form>` containing more than `5` required user-facing inputs (`<input>` excluding `hidden`/`submit`/`button`/`reset`/`image`, plus `<select>` and `<textarea>`).
- **Progressive profiling:** Collect role, team size, phone number, and company address after signup rather than gating initial entry.

## 5. Metadata, Imagery, and Placeholder Copy

Search snippets, social shares, and assistive tools depend on complete metadata and clean copy:

- **Page `<title>` (`MISSING_TITLE`, `MODERATE`):** Present and non-empty, stating product name and core value.
- **Meta description (`MISSING_META_DESCRIPTION`, `MODERATE`):** Present and non-empty `<meta name="description" content="...">`, summarizing the offer concretely.
- **Hero / proof `<img>` `alt` text (`HERO_IMG_MISSING_ALT`, `MODERATE`):** Product screenshots and proof visuals must include meaningful `alt` attributes. Mark purely decorative assets with `alt=""` plus `aria-hidden="true"` or `role="presentation"`.
- **Placeholder copy (`PLACEHOLDER_COPY`, `CRITICAL`):** Shipping `Lorem ipsum`, `TBD`, `Coming soon`, or unfinished stub sentences destroys buyer credibility.

## 6. Anti-Dark-Pattern Integrity Rules

Flag and refuse deceptive conversion tactics:

- Fake countdown timers or reset-on-reload "only 2 seats left" scarcity banners.
- Pre-checked marketing consent or upsell checkboxes.
- Confirmshaming decline copy ("No thanks, I prefer losing revenue").
- Hidden pricing tiers, disguised ads, or buried cancellation links.
- Fabricated testimonials, stock avatars labeled as real customers, or invented metrics.

## 7. Severity Taxonomy and Verifier Codes

| Severity | Code | Trigger Condition |
| :--- | :--- | :--- |
| `CRITICAL` | `MISSING_H1` | Page contains zero `<h1>` elements |
| `CRITICAL` | `MULTIPLE_H1` | Page contains more than one `<h1>` element |
| `CRITICAL` | `MISSING_HERO_CTA` | No actionable link or enabled button in hero/above-the-fold scope |
| `CRITICAL` | `BROKEN_OR_PLACEHOLDER_CTA_HREF` | `<a>` uses empty `""`, bare `#`, or `javascript:` href |
| `CRITICAL` | `PLACEHOLDER_COPY` | Visible text contains `Lorem ipsum`, `TBD`, `Coming soon`, or stub markers |
| `MODERATE` | `BLOATED_FORM_FIELDS` | `<form>` contains `> 5` required user-facing inputs (`--max-form-fields`) |
| `MODERATE` | `MISSING_TITLE` | Missing or empty `<title>` tag |
| `MODERATE` | `MISSING_META_DESCRIPTION` | Missing or empty `<meta name="description">` |
| `MODERATE` | `HERO_IMG_MISSING_ALT` | Hero/proof `<img>` missing `alt` text (unless `aria-hidden`/`role="presentation"`) |

## 8. Qualitative Conversion Checklist

Verify manually alongside deterministic parser findings:

1. Does the primary CTA label use a concrete verb and expected outcome (not "Submit" or "Learn more")?
2. Is the primary CTA visually distinct and reachable before scrolling on both desktop and mobile viewports?
3. Are key objections addressed near the signup form (pricing, trial card requirement, data privacy, setup time)?
4. Do external CTA links open safely without trapping or dead-ending the visitor?
5. Is the page free of competing secondary banners that steal focus from the single conversion goal?
