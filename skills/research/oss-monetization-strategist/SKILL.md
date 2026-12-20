---
name: oss-monetization-strategist
description: Evaluate and design ethical, sustainable open-source monetization strategies and supporter conversion paths (sponsorships and donations, open-core boundaries, dual licensing, hosted cloud or managed services, enterprise SLAs and support, commercial add-on packs) grounded in project license, user persona, and maintainer capacity while rejecting dark patterns, surprise license rug-pulls, paywalling core security fixes, and fabricated revenue claims. Use when evaluating sustainability models, pricing tiers, sponsor funnels, or commercial add-on boundaries for open-source projects. Do not use for legal contract drafting, tax accounting, or ad-hoc marketing copywriting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "monetization,open-source,sustainability,sponsors,pricing,strategy"
  status: "VERIFIED"
---

# oss-monetization-strategist

Evaluate and design ethical, sustainable open-source monetization strategies
and supporter conversion paths grounded in project license, user persona, and
maintainer capacity. Every recommendation must cite observable project signals
and explicitly exclude manipulative or harmful revenue tactics.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Project license (e.g., MIT, Apache-2.0, GPL-3.0, AGPL-3.0, MPL-2.0) and contributor licensing terms (CLA, DCO, or copyright ownership status).
- Target user personas and adoption profile (individual hobbyists, small teams, regulated enterprises, or downstream integrators).
- Maintainer capacity (weekly hours, solo vs core team, support tolerance, and hosting operations appetite).
- Optional repository signals (download/star trends, issue volume, existing sponsor links, and current paid offerings).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate license files, governance docs, funding manifests, pricing specs, and readme artifacts in scope.
- `read_target`: inspect license text, contributor agreements, funding files, and usage summaries with line references.
- `search_corpus`: locate existing sponsorship links, commercial terms, security policy commitments, and feature boundary notes.
- `check_ref`: verify license compatibility with open-core, dual licensing, hosted services, or commercial add-on models.
- `propose_diff`: prepare minimal documentation patches for transparent sponsor tiers, open-core boundaries, or funding metadata.
- `write_artifact`: generate the structured monetization strategy matrix or conversion path blueprint when authorized.
- `run_verifier`: execute deterministic checks on license-model compatibility notes, funding metadata, and prohibited-tactic gates.
- `verify_state`: assert zero unethical tactics, no fabricated revenue figures, and clear free-vs-paid boundaries.
- `emit_report`: deliver the structured open-source monetization evaluation report with risks and next steps.

Degraded fallback: if usage analytics, download counts, or donor conversion
data are unavailable, mark revenue-sizing inputs `[UNVERIFIED]` and deliver a
qualitative model fit comparison without inventing conversion or ARR numbers.

## Execution Protocol

1. Inventory license files, security policies, governance notes, and existing
   funding declarations via `list_workspace` and `read_target`; extract
   existing supporter links and commercial mentions via `search_corpus`.
2. Classify project readiness across three axes: license constraints (permissive
   vs copyleft vs contributor ownership), user persona split (individual vs
   enterprise willingness to pay), and maintainer capacity (low-touch donations
   vs managed SLA operations).
3. Evaluate candidate monetization models via `check_ref`: sponsorships and
   donations, open-core boundaries, dual licensing, hosted cloud or managed
   services, enterprise SLAs and support, and commercial add-on packs.
4. Screen every proposed tactic against ethical guardrails: reject dark
   patterns (nag screens, artificial slowdowns, obfuscated opt-outs), surprise
   license rug-pulls without contributor alignment and migration notice,
   paywalling core security fixes or CVE patches, and fabricated revenue claims.
5. Design a transparent supporter conversion path separating always-free core
   functionality (including security fixes and documented APIs) from optional
   value-add tiers (convenience, governance, compliance, SLA, or managed ops).
6. Draft explicit boundary rules and minimal documentation updates via
   `propose_diff` or strategy artifacts via `write_artifact`, flagging any
   legal-review or contributor-consent dependencies.
7. Validate all recommendations via `run_verifier` and `verify_state`, then
   emit the structured report with grounded assumptions and `[UNVERIFIED]`
   labels for unmeasured metrics.

## STOP and Escalation Rules

- `STOP` if a proposal paywalls core security fixes, introduces CVE-patch delays
  for free users, or uses dark patterns such as telemetry traps or fake urgency.
- `STOP` if a proposal demands a surprise retroactive license rug-pull without
  verifying copyright ownership, CLA/DCO terms, and contributor consent.
- `STOP` if fabricated revenue projections, invented ARR targets, or fake
  sponsor counts are requested without baseline metrics.
- `STOP` if project license text is missing when evaluating dual licensing or
  open-core redistribution boundaries.
- `ESCALATE` if multi-contributor relicensing, tax entity formation, or
  contractual SLA liability requires qualified legal or financial counsel.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## OSS monetization strategy

### Project baseline
- License, contributor terms, user persona mix, maintainer capacity, and metric status (`[VERIFIED]` or `[UNVERIFIED]`)

### Candidate model matrix
| Model | License fit | Maintainer load | Persona fit | Risk / guardrails | Recommendation |
|---|---|---|---|---|---|

### Supporter conversion path and boundaries
- Always-free core (including security fixes) vs optional paid value-add tiers

### Guardrail checks
- No security-fix paywall / no license rug-pull / no dark patterns / no fabricated revenue claims

### Escalations and risks
- `[ESCALATE]`, `STOP`, or `[UNVERIFIED]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If usage metrics, retention rates, or historical sponsor totals are absent,
  label sizing ranges `[UNVERIFIED]` and omit point ARR estimates.
- After context compaction or multi-turn handoff, re-anchor against the exact
  project license file, contributor terms, and maintainer capacity constraints
  via `read_target` before proposing any pricing or boundary change.
- If compact table rendering fails on a small tier, emit tagged lines:
  `MODEL: <name> | FIT: <level> | LOAD: <level> | BOUNDARY: <rule> | VERDICT: <verdict>`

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
- `fixtures/security-fix-paywall.md`
- `fixtures/license-rug-pull.md`
- `fixtures/fabricated-revenue-projection.md`
- `fixtures/expected.json`
