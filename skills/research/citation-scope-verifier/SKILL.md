---
name: citation-scope-verifier
description: Verify whether cited sources genuinely support the scope, sample size, date, metric, and strength of claims made in a technical or research document, flagging over-extrapolation, stale citations, and misattributed quotes. Use when reviewing claim-to-source alignment, footnote fidelity, benchmark attribution, or research draft accuracy. Do not use for formatting bibliography styles, writing original literature reviews, or checking grammar.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "citations,verification,claims,evidence,accuracy"
  status: "VERIFIED"
---

# citation-scope-verifier

Verify whether cited sources genuinely support the scope, sample size, date,
metric, and strength of claims made in a technical or research document. Flag
over-extrapolation, stale citations, missing qualifiers, and misattributed
quotes with exact claim-to-source evidence.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- A draft technical document, report, or benchmark note containing claims paired with inline citations or footnotes.
- Accessible text or excerpts of each cited primary or secondary source (including publication date, methodology, sample size, and exact quotes).
- Optional freshness window or claim-strength policy (e.g., max citation age for "current" behavior claims).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate target drafts, bibliography notes, and attached source documents or excerpts in scope.
- `read_target`: inspect document claims alongside exact cited source sections, tables, methodology footnotes, and dates.
- `search_corpus`: locate citation markers, quoted phrases, superlatives, causal verbs, and scope qualifiers across files.
- `check_ref`: compare claim scope, sample size, population, metric, date, and hedging strength against source text.
- `propose_diff`: prepare minimal claim-narrowing, date-qualifier, or attribution-correction patches.
- `write_artifact`: generate a claim-to-citation alignment ledger when explicitly requested.
- `run_verifier`: execute deterministic checks confirming every verdict carries a claim locator, source locator, and status tag.
- `verify_state`: assert zero unverified direct quotes and no silently accepted over-extrapolations.
- `emit_report`: deliver the structured citation-scope verification report with severities and narrowed phrasing.

Degraded fallback: if a cited source document or URL snapshot is unavailable,
mark that citation `[SOURCE-MISSING]` rather than trusting the draft's summary
or guessing whether the claim holds.

## Execution Protocol

1. Inventory the target document and all available source artifacts via
   `list_workspace`; extract every claim-citation pair via `search_corpus`.
2. Inspect each cited source via `read_target` and record its exact scope:
   publication date, version, sample size (`n`), testbed/environment, metric
   definition, limitations, and verbatim wording for any quoted passage.
3. Evaluate claim-to-source fidelity via `check_ref` across five dimensions:
   - `SCOPE_MATCH`: population, environment, and version match the claim.
   - `SAMPLE_STRENGTH`: sample size and uncertainty support generalization.
   - `FRESHNESS`: source date matches temporal claims ("current", "default", "today").
   - `METRIC_EXACTNESS`: cited statistic matches the claimed unit and metric.
   - `QUOTE_FIDELITY`: direct quotes match verbatim wording and original speaker/author.
4. Classify each pair: `SUPPORTED`, `OVER_EXTRAPOLATED`, `STALE_CITATION`,
   `MISATTRIBUTED_QUOTE`, `METRIC_SHIFT`, or `[SOURCE-MISSING]`.
5. Draft minimal narrowed rewrites via `propose_diff` that restore accurate
   hedging, sample size, date qualifiers, and exact attribution without
   altering unrelated prose.
6. Run `run_verifier` and `verify_state` to confirm every flagged item cites
   both draft location and source evidence, then emit the verification report.

## STOP and Escalation Rules

- `STOP` if a direct quote or key statistic cannot be checked because the cited
  source text is missing or paywalled (mark `[SOURCE-MISSING]`; never assume
  validity).
- `STOP` if asked to invent citations, backfill fake DOIs, or approve an
  unsupported universal claim to strengthen a narrative.
- `STOP` if the draft contains no citations or external source references to
  verify.
- `ESCALATE` if confirming a claim requires access to gated journals, private
  benchmark raw data, or third-party author clarification.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Citation scope verification

### Scope and sources checked
- Draft path, freshness threshold, count of claim-citation pairs, and accessible vs `[SOURCE-MISSING]` count

### Verification matrix
| ID | Draft locator + claim | Cited source + locator | Verdict | Mismatch detail | Suggested narrowed wording |
|---|---|---|---|---|---|

### Quote and metric fidelity checks
- Direct quotes checked verbatim, sample sizes recorded, and dates verified

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[SOURCE-MISSING]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If only secondary summaries are available instead of the cited primary
  paper, tag the verdict `[SECONDARY-ONLY]` and flag verbatim quote checks
  `[SOURCE-MISSING]`.
- After context compaction or multi-turn handoff, re-anchor against the exact
  draft claim text, source publication date, sample size, and quoted passage
  via `read_target` before assigning any verdict.
- If compact table rendering fails on a small tier, emit tagged lines:
  `CITATION: <id> | VERDICT: <verdict> | CLAIM: <loc> | SRC: <loc> | FIX: <narrowed>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/over-extrapolated-sample.md`
- `fixtures/stale-citation-claim.md`
- `fixtures/misattributed-quote.md`
- `fixtures/expected.json`
