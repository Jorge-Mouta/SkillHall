---
name: product-microcopy-architect
description: Design and audit scannable, high-converting product marketing microcopy and feature-banner messaging grounded in eye-tracking scan research and modern developer product craft. Enforces front-loaded headlines, single-breath subheads, 3-beat benefit triads, task-specific verb-first CTAs, falsifiable claims, and scannable line measure with tight proximity ratios. Use when rewriting dense run-on feature banners, vague button labels, hero value propositions, or product marketing callouts for instant scannability. Do not use for technical documentation restructuring, academic or philosophical prose editing, CSS color palette design, or full Show HN and release distribution plans.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "product-marketing,microcopy,scannability,feature-banners,conversion,ux-writing"
  status: "VERIFIED"
---

# product-microcopy-architect

Transform dense, multi-clause feature banners and vague marketing callouts
into scannable, falsifiable product microcopy that visitors grasp in a single
glance. Roughly four out of five readers scan instead of reading word-for-word,
so structure, word budgets, and specific verb-first CTAs drive comprehension.

## Inputs Expected

- Target directory containing `.html` pages or product banner fragments
  (default: `site`).
- Verified product capabilities and concrete outcomes available to cite (never
  invented benchmarks or unverified speedups).
- Optional overrides for subhead word budget (`--max-subhead-words`, default
  `18`) and CTA character ceiling (`--max-cta-chars`, default `32`).
- Verification runner access for deterministic HTML microcopy auditing.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate `.html` files containing hero banners, feature
  callouts, headlines, subheads, and CTA controls.
- `read_target`: inspect banner markup, headline/subhead pairings, button
  labels, and surrounding spacing context.
- `search_corpus`: locate run-on subheads, generic CTA labels, placeholder
  strings, and empty marketing superlatives.
- `run_verifier`: execute `scripts/audit_product_microcopy.py` and capture exit
  status and structured findings.
- `propose_diff`: draft scannable rewrites using front-loaded headlines,
  single-breath subheads, 3-beat benefit triads, and specific CTAs.
- `verify_state`: re-run the verifier after edits and confirm zero `CRITICAL`
  findings and passing word/character budgets.
- `emit_report`: deliver the structured microcopy audit, before/after rewrites,
  and hierarchy recommendations.

## Execution Protocol

1. **Load scan-first contracts.** Read `references/scannable-product-copy.md`
   before drafting rewrites so word budgets, F/Z scan layout rules, triad
   conversions, and visual hierarchy ratios stay consistent.
2. **Audit deterministically first.** Execute via `run_verifier`:
   - `python scripts/audit_product_microcopy.py <target-dir> --dry-run --format json`
   - `python scripts/audit_product_microcopy.py <target-dir> --format json`
   Pass `--max-subhead-words <n>` or `--max-cta-chars <n>` only when the owner
   specifies tighter budgets. Treat placeholders (`Lorem ipsum`, `TBD`,
   `Coming soon`) and extreme run-on subheads (`> 28` words) as `CRITICAL`.
3. **Front-load the headline (`3-6` words, `<= 60` chars target; `65` max).**
   State the concrete outcome or capability immediately. Recommend heaviest
   weight (`600-700`) and size `>= 1.2x` larger than the subhead.
4. **Write a single-breath subhead (`<= 16` words target; `18` default cap).**
   Keep one plain-English sentence explaining how it works or what friction it
   removes. Recommend regular weight (`400`), secondary ink, and `45-70ch` max
   measure.
5. **Split compound promises into a 3-beat benefit triad.** When a banner
   bundles three capabilities, break them into three short inline items (`2-5`
   words each, verb-first, paired with clean checkmark icons)—never stuffed into
   one 25+ word sentence or noisy colored pill soup.
6. **Sharpen every CTA label (`<= 30` chars target; `32` default cap).**
   Replace vague buttons (`Submit`, `Learn More`, `Read More`, `Click Here`,
   `Get Started`) with specific verb-first actions telling users what happens
   next (for example `Copy Setup Prompt`, `View prompt`, `Download CLI`).
7. **Strip empty superlatives and tune proximity.** Remove unfalsifiable fluff
   (`revolutionary`, `seamless`, `game-changing`, `synergy`, `best-in-class`).
   Keep headline-to-subhead spacing tight (`4-6px`) and separate message copy
   from the primary CTA generously (`16-24px`).
8. **Re-verify after edits.** Apply approved changes via `propose_diff`, then
   re-run `python scripts/audit_product_microcopy.py <target-dir> --format json`
   via `verify_state` and confirm exit code `0`.

## STOP and Escalation Rules

- `STOP` if a requested banner claim relies on fabricated product metrics,
  invented adoption counts, or unverified performance comparisons.
- `STOP` if three or more feature clauses would be stuffed into a single 25+
  word subhead; split into a single-breath subhead plus a 3-beat benefit triad.
- `STOP` if a concrete action button would be replaced with a vague generic
  label (`Submit`, `Learn More`, `Read More`, `Click Here`, `Get Started`).
- `STOP` if placeholders (`Lorem ipsum`, `TBD`, `Coming soon`) remain in
  release-bound pages without approved replacement copy.
- `STOP` if resuming a multi-file banner rewrite after context compaction
  without re-reading the active HTML files and verifier report from disk.
- `ESCALATE` when messaging claims depend on unconfirmed positioning, pricing,
  or product capabilities requiring owner sign-off.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No script runner (`run_verifier` unavailable):** Manually scan `.html`
  files for subhead word counts (`> 18` moderate, `> 28` critical), headlines
  (`> 65` chars), vague or oversized CTAs (`> 32` chars), placeholders, and
  banned fluff; tag output `[UNVERIFIED-LOCAL-RUN]` and print
  `python scripts/audit_product_microcopy.py <target-dir> --format json`.
- **Compact output surface or table drift:** Emit tagged lines instead of
  Markdown tables:
  `COPY: <sev> | CHECK: <id> | LOC: <file:line> | FIX: <rewrite>`
- **Post-compaction re-anchoring:** After any context compaction or session
  reset, call `read_target` on the modified HTML files and inspect the latest
  verifier JSON output via `verify_state` before proposing further diffs or
  declaring pass status.

## Output Contract

```markdown
## Product microcopy audit

### Scope and budgets
- Target directory, HTML file count, `--max-subhead-words` (`18`), `--max-cta-chars` (`32`), headline ceiling (`65`)

### Findings and rewrites
| Severity | Check | File:Line | Before | After / Action |
|---|---|---|---|---|

### Hierarchy and proximity notes
- Headline (`3-6` words, `600-700`, `>= 1.2x` subhead), subhead (`400`, `45-70ch`), triad (`2-5` words x 3), gap (`4-6px` title/subhead, `16-24px` copy/CTA)

### Verification evidence
- Raw verifier command, exit code, and finding counts (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations and next step
- `[ESCALATE]` / `[STOP]` items or `none`, plus one concrete next action
```

## Gotchas

- **Multi-clause subheads fail the 2-second scan:** Visitors skip 27-word
  run-on sentences; breaking three promises into a short triad doubles
  scannability without dropping substance.
- **Vague CTAs kill conversion intent:** Buttons like `Learn More` or `Submit`
  hide the outcome; verb-first labels tell readers exactly what clicking does.
- **Pill soup competes with the headline:** Wrapping every benefit in a bright
  badge fragments eye flow; pair plain inline text with quiet checkmark icons.
- **Wrong skill boundary:** Hand off multi-page docs architecture to
  `writing/technical-document-architect`, academic or philosophical prose
  editing to `writing/technical-prose-editor`, CSS color palettes to
  `design/web-color-architect`, full Show HN or release launch plans to
  `ops/oss-launch-planner`, and quickstart command bars to
  `design/dev-onboarding-architect`.
