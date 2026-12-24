---
name: roi-claim-auditor
description: "Checks public ROI, cost-savings, and payback claims on landing pages and sales decks against the underlying financial model's formulas, assumptions, and sensitivity ranges Use when marketing or sales copy states a specific percentage saving, dollar ROI, or months-to-payback figure and you need to verify the model supports that number Do not use for auditing internal spreadsheet formulas for broken cell references (route to data/spreadsheet-formula-auditor), designing pricing tiers, or giving investment advice."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "roi-claims,savings-claims,financial-models,marketing-claims,sensitivity-analysis"
  status: "VERIFIED"
---

# ROI Claim Auditor

A landing page headline 'Save 45%' is often the single best-case point estimate out of a distribution. Recompute ROI from explicit inputs and compare headline strength against base and downside scenarios. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Draft public claim text with URL/page location and exact percentage, dollar, or timeframe figure
- Underlying model inputs: customer baseline cost, proposed tool total cost (license, implementation, onboarding, ongoing admin), time horizon, discount rate if used
- Model formula definitions (ROI formula used: (benefit - cost)/cost vs benefit/cost — net ROI vs return multiple confusion)
- Sensitivity table, scenario assumptions, or customer cohort sample size supporting benefit estimates

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `check_ref` to recompute net ROI, payback months, and ratio differences from stated inputs.
- - `propose_diff` to emit narrowed public claim wording that preserves the verified scenario and sample bounds.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract every numeric claim pair (claim locator, headline figure, units, time horizon, population — e.g., 'cut invoice processing costs by 40% in year 1').
2. Recompute from model inputs using explicit arithmetic: Net ROI % = ((total quantified benefit - total cost) / total cost) x 100 (state formula explicitly — distinguish from benefit/cost multiple and payback months = upfront + Year-1 cost / monthly net savings only when monthly cash flow is stable).
3. Check Total Cost of Ownership completeness: verify total cost includes license/subscription, one-time implementation/integration, data migration, training/onboarding, and expected internal admin hours — flag omitted cost categories as COST_OMISSION with dollar impact.
4. Check baseline scope match: model computes cost savings on a 50,000-invoices/year enterprise baseline while landing page headline generalizes to all small businesses -> flag POPULATION_OVEREXTRAPOLATION with exact baseline parameters (employees, volume, hourly rate).
5. Compare headline point estimate against model's scenario/sensitivity range: if headline cites best-case upside (e.g., 95th percentile or optimistic volume assumption) without labeling 'up to', classify OVERSTATED_PRECISION or CHERRY_PICKED_SCENARIO; if headline says 'up to X%' verify X is actually the maximum modeled case and conditions are stated.
6. Check double-counting of benefits: flag if model counts full hours saved as both 'labor cost reduction' and 'extra revenue capacity' for the same hours without revenue realization evidence -> tag BENEFIT_DOUBLE_COUNT with overstatement dollars.
7. Deliver verdict per claim (`SUPPORTED`, `OVERSTATED`, `UNSUPPORTED_MISSING_COST`, `BASIS_UNVERIFIED`) and narrowed replacement copy with explicit baseline, horizon, net/gross basis, and scenario qualifier.

## STOP and escalation
- STOP if financial model inputs or formulas are missing — never reverse-engineer a plausible model to justify the headline; tag claim `BASIS_UNVERIFIED` with `[SOURCE-MISSING]` model.
- Do not give investment, tax, or accounting advice — this is internal claim-to-model consistency review, not financial guidance.
- Never round a downside net loss (e.g., -12% ROI) into a positive savings claim under 'up to' without stating loss scenario.
- ESCALATE to finance/legal review when unqualified ROI claims appear on regulated industry offers (healthcare savings guarantees, investor materials).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Claim-to-Model Verification table (claim locator, headline value, recomputed base value, scenario range, verdict tag)
- Formula & TCO breakdown showing explicit arithmetic steps, cost inclusions/exclusions, and benefit assumptions
- Sensitivity comparison (downside / base / upside) vs headline wording
- Narrowed `propose_diff` public copy rewrites with baseline, horizon, and 'up to'/scenario qualifiers
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If model file is unavailable and only slide bullets are given, compute arithmetic on the stated bullets and mark unverified external inputs `[ASSUMED-FROM-BULLETS]`.
- If hourly labor rate or headcount baseline is missing, express savings in hours first and mark dollar conversion [UNRESOLVED] until rate supplied.
- When discount rate is omitted for multi-year ROI, report undiscounted cumulative net benefit and note discounting not applied (state horizon explicitly).
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
