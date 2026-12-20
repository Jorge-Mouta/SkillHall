---
name: source-contradiction-checker
description: Cross-check claims across multiple primary or secondary sources to identify direct factual contradictions, incompatible time periods, conflicting definitions, and unresolved discrepancies with exact source citations. Use when synthesizing reports, reconciling conflicting datasets or filings, or auditing multi-source claims for disagreement. Do not use for checking internal consistency of a single manuscript, editing prose style, or web scraping.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "contradictions,fact-checking,synthesis,sources,evidence"
  status: "VERIFIED"
---

# source-contradiction-checker

Cross-check claims across multiple primary or secondary sources to identify
direct factual contradictions, incompatible time periods, conflicting
definitions, and unresolved discrepancies. Ground every finding in exact
source identifiers, locations, quoted values, and explicit uncertainty labels.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- At least two distinct primary or secondary sources (documents, filings, datasets, release notes, or transcripts) making overlapping claims.
- Target claims, metrics, entities, or time horizons to reconcile across sources.
- Source metadata where available (publication date, edition/version, reporting period, author/publisher, and authority tier).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate source documents, tables, transcripts, and prior synthesis notes in scope.
- `read_target`: inspect each source passage, footnote, methodology note, and timestamp with exact line or section refs.
- `search_corpus`: locate overlapping entity mentions, dates, numeric figures, and metric definitions across sources.
- `check_ref`: compare claim polarity, units, currencies, reporting windows, denominators, and source authority tiers.
- `propose_diff`: prepare minimal reconciliation annotations or caveat notes for downstream synthesis drafts.
- `write_artifact`: generate a structured contradiction matrix when explicitly requested.
- `run_verifier`: execute deterministic checks on source counts, citation pairings, and unresolved-discrepancy tags.
- `verify_state`: assert every reported contradiction cites at least two distinct sources with verbatim values.
- `emit_report`: deliver the structured multi-source contradiction report with classifications and citations.

Degraded fallback: if one or more cited sources lack methodology notes, dates,
or primary backing, mark the affected comparison `[UNRESOLVED]` or
`[UNCERTAIN]` and avoid declaring a winner without evidence.

## Execution Protocol

1. Inventory all distinct sources via `list_workspace` and verify at least two
   independent or attributable sources exist for cross-checking; record source
   type (primary vs secondary) and publication date via `read_target`.
2. Extract overlapping atomic claims (entity, attribute, value, unit, time
   period, population/denominator, and exact locator) via `search_corpus`.
3. Pair claims targeting the same entity and attribute via `check_ref`, then
   classify each divergence into one of four types:
   - `DIRECT_CONTRADICTION`: incompatible values or polarity for identical entity, definition, and period.
   - `TIME_PERIOD_MISMATCH`: figures from non-overlapping or differently sized reporting windows.
   - `DEFINITION_MISMATCH`: same label backed by different counting rules, denominators, or units.
   - `UNRESOLVED_DISCREPANCY`: differing secondary reports lacking primary methodology to adjudicate.
4. Distinguish independent primary corroboration from circular secondary
   echoes (multiple summaries citing the same upstream source).
5. Refuse to silently average, blend, or discard conflicting values; preserve
   both source statements side by side with exact citations and locators.
6. Draft minimal caveat annotations via `propose_diff` or a contradiction
   ledger via `write_artifact` when requested, then run `run_verifier` and
   `verify_state` to confirm every conflict carries dual citations and tags.

## STOP and Escalation Rules

- `STOP` if fewer than two distinct sources are supplied in scope (route
  single-document self-consistency checks elsewhere).
- `STOP` if asked to fabricate a reconciliation, silently pick a favored
  narrative, or average mutually exclusive factual claims.
- `STOP` if source passages are truncated such that dates, units, or negations
  cannot be verified.
- `ESCALATE` if resolving a high-stakes conflict requires access to gated
  primary records, raw audit logs, or domain-expert adjudication.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Source contradiction check

### Sources inspected
- Source ID, title/path, authority tier (primary/secondary), publication date, and reporting period

### Contradiction matrix
| ID | Claim / Metric | Source A (value + locator) | Source B (value + locator) | Classification | Resolution / Status |
|---|---|---|---|---|---|

### Circularity and coverage notes
- Duplicate/upstream echoes, missing methodology notes, or `[UNCERTAIN]` boundaries

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNRESOLVED]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If publication dates, reporting periods, or denominators are missing from a
  source, label the pair `[UNRESOLVED]` rather than forcing
  `DIRECT_CONTRADICTION`.
- After context compaction or multi-turn handoff, re-anchor against the exact
  source IDs, dates, definitions, and quoted lines via `read_target` before
  updating any classification or verdict.
- If compact table rendering fails on a small tier, emit tagged lines:
  `CONFLICT: <id> | TYPE: <class> | A: <src:loc=val> | B: <src:loc=val> | STATUS: <status>`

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
- `fixtures/direct-numeric-conflict.md`
- `fixtures/incompatible-time-periods.md`
- `fixtures/conflicting-definitions.md`
- `fixtures/expected.json`
