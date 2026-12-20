---
name: competitor-landscape-auditor
description: Conduct structured, evidence-backed comparative analysis of competing open-source or commercial tools across architecture, capabilities, pricing or licensing, and adoption friction, tagging unverified claims `[UNVERIFIED]` and identifying concrete differentiation gaps. Use when benchmarking alternatives, building feature comparison matrices, or assessing competitive positioning from public docs and repositories. Do not use for writing marketing landing pages, scraping gated private data, or making legal IP assessments.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "competitive-analysis,market-research,benchmarks,positioning,comparison"
  status: "VERIFIED"
---

# competitor-landscape-auditor

Conduct structured, evidence-backed comparative analysis of competing
open-source or commercial tools across architecture, capabilities, pricing or
licensing, and adoption friction. Tag every unsubstantiated vendor claim
`[UNVERIFIED]` and surface concrete differentiation gaps without hype.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- A named target product or tool plus two or more competing open-source or commercial alternatives to compare.
- Accessible public documentation, repository manifests, pricing pages, release notes, or benchmark disclosures.
- Evaluation criteria and deployment context (self-hosted vs managed, team size, compliance needs, or target workload).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate competitor dossiers, public doc snapshots, benchmark logs, and product specs in scope.
- `read_target`: inspect architecture docs, license files, pricing tables, and setup guides with exact locators.
- `search_corpus`: locate capability flags, runtime dependencies, integration limits, pricing tiers, and marketing claims.
- `check_ref`: verify license class, deployment model, self-hosted parity, and apples-to-apples tier normalization.
- `propose_diff`: prepare minimal comparison-matrix corrections or `[UNVERIFIED]` tags for existing strategy docs.
- `write_artifact`: generate the structured competitor comparison matrix and gap summary when authorized.
- `run_verifier`: execute deterministic checks ensuring every cell cites a public source or carries `[UNVERIFIED]`.
- `verify_state`: assert zero unverified marketing slogans presented as fact and no apples-to-oranges tier masking.
- `emit_report`: deliver the structured competitive landscape audit with normalized trade-offs and gaps.

Degraded fallback: if a competitor omits pricing, architecture internals, or
benchmark methodology from public documentation, record `[UNVERIFIED]` and
avoid estimating private rates or undisclosed performance numbers.

## Execution Protocol

1. Inventory target and competitor artifacts via `list_workspace`; confirm
   every compared item has a public doc, repository, or snapshot in scope via
   `read_target`.
2. Normalize the comparison baseline before scoring: align deployment mode
   (self-hosted vs managed cloud), edition tier (free OSS vs enterprise SLA),
   and pricing unit (per-seat, per-node, or usage-based).
3. Extract structured evidence via `search_corpus` and `check_ref` across four
   axes: architecture (runtime, storage, extensibility), capabilities (core
   workflow coverage and limits), pricing or licensing (OSI license vs
   source-available vs commercial SLA), and adoption friction (install steps,
   migration cost, vendor lock-in).
4. Audit marketing claims: downgrade superlatives, undisclosed speed claims,
   and unsourced comparison badges to `[UNVERIFIED]` until backed by
   reproducible public benchmarks or primary documentation.
5. Identify concrete differentiation gaps—both underserved user workflows and
   missing capabilities on the target product—backed by cited evidence.
6. Draft minimal corrections via `propose_diff` or a normalized matrix via
   `write_artifact`, run `run_verifier` and `verify_state`, then emit the
   landscape report.

## STOP and Escalation Rules

- `STOP` if requested to scrape authenticated portals, bypass access controls,
  harvest private customer pricing sheets, or collect confidential competitor
  data.
- `STOP` if asked to fabricate competitor weaknesses, invent undisclosed prices,
  or present unverified marketing slogans as proven facts.
- `STOP` if asked to render legal IP, patent-infringement, or antitrust
  opinions.
- `ESCALATE` if a purchasing or positioning decision depends on non-public
  enterprise quotes, NDAs, or reproducible benchmark runs outside scope.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Competitor landscape audit

### Scope and normalization baseline
- Target product, competitors reviewed, deployment/tier normalization rule, and source snapshot dates

### Comparison matrix
| Tool | Architecture | Core capabilities | Pricing / License | Adoption friction | Source / Status |
|---|---|---|---|---|---|

### Unverified claims downgraded
- Vendor claim, source locator, reason downgraded, and `[UNVERIFIED]` status

### Differentiation gaps
- Underserved gaps and target product risks grounded in cited evidence

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNVERIFIED]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If public pricing pages hide enterprise tiers behind "contact sales", record
  `[UNVERIFIED] (custom quote)` rather than interpolating third-party rumors.
- After context compaction or multi-turn handoff, re-anchor against the exact
  normalization rule, competitor doc snapshot dates, and `[UNVERIFIED]` tags
  via `read_target` before updating rankings or gap claims.
- If compact table rendering fails on a small tier, emit tagged lines:
  `TOOL: <name> | ARCH: <summary> | PRICE_LIC: <info> | FRICTION: <level> | STATUS: <status>`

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
- `fixtures/unverified-vendor-claims.md`
- `fixtures/apples-to-oranges-pricing.md`
- `fixtures/gated-private-data-request.md`
- `fixtures/expected.json`
