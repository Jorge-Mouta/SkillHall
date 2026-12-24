---
name: visual-trend-triangulator
description: "Evaluates claimed visual or aesthetic trends (colors, styles, UI looks, fashion motifs) by triangulating adoption evidence across independent sources and exposing trend-forecast echo chains Use when a stakeholder claims a look is dominant right now and you need to verify whether real adoption data supports the claim across regions, channels, and time windows Do not use for comparing commercial product features or pricing tiers (route to research/competitor-landscape-auditor), planning project art direction from taste, or scraping gated social platforms."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "visual-trends,trend-triangulation,echo-chains,adoption-evidence,aesthetic-research"
  status: "VERIFIED"
---

# Visual Trend Triangulator

Trend reports cite each other in loops, so ten articles can trace back to one press release. Separate independent adoption signals (sell-through, shipment, storefront, search volume over time) from commentary that merely repeats a forecast. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Claimed trend statement with named style/color and claimed scope (global, region, category)
- Supplied trend articles, runway/market reports, retailer listings, or search/social exports with dates
- Freshness window (e.g., last 6, 12, or 24 months) and target audience/market
- Original upstream forecast or study ID if known

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate exact dates, sample sizes, and upstream report titles cited inside trend articles.
- - `check_ref` to compare time windows and geographic scopes before aligning metrics.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Normalize the trend claim into testable bounds: exact visual feature (not vague 'minimalism'), target category, geographic scope, and claimed time window.
2. Trace every supplied article back to its earliest cited upstream report or dataset using source locators; group articles citing the same upstream report or press release into one Echo Cluster and count each cluster as 1 independent source.
3. Classify evidence channels per independent cluster: Adoption data (retail sell-through, SKU assortment share, shipment mix), Observation data (runway count, editorial shelf share), or Commentary (opinion pieces without underlying count).
4. Record sample size `n` and window for each quantitative figure; flag runway-to-retail leaps (e.g., 12 runway looks cited as proof of mainstream consumer adoption) as SCOPE_LEAP.
5. Compare metrics across sources only when unit and window match: classify divergences as ALIGNED, TIME_PERIOD_MISMATCH, GEO_MISMATCH, or DEFINITION_MISMATCH (SKU share vs unit sell-through share).
6. Assign trend maturity verdict on evidence only: VERIFIED_ADOPTION (>=2 independent adoption clusters with matching region/window and >=6 months persistence), EMERGING_SIGNAL (adoption evidence present in 1 cluster or <6 months window), or FORECAST_ECHO_ONLY (no independent adoption data beyond commentary/runway forecasts).
7. Emit the contradiction/echo matrix and explicit confidence boundaries so creative leads know whether to bet a whole line or run a small capsule test.

## STOP and escalation
- STOP if only one Echo Cluster of sources exists after deduplication — report trend as FORECAST_ECHO_ONLY or [UNRESOLVED] rather than claiming multi-source consensus.
- Do not fabricate sell-through percentages, search volumes, or dates; mark missing numbers [UNVERIFIED].
- STOP before declaring a global trend from single-country data without labeling region scope explicitly.
- ESCALATE high-stakes production bets (large inventory commitments) to business stakeholders with the evidence gaps stated, never guaranteeing trend longevity.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Normalized trend claim with feature, category, region, and time bounds
- Echo-cluster source table (cluster ID, upstream origin, channel type, sample/window, URL/locator)
- Adoption verdict tag (VERIFIED_ADOPTION / EMERGING_SIGNAL / FORECAST_ECHO_ONLY) with justification
- Discrepancy and scope-leap notes plus recommended low-risk test option
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If dates or sample sizes are missing on secondary articles, classify their claims as [UNRESOLVED] for freshness and avoid merging them into time series.
- When only images without sell-through or count data exist, label evidence type Visual observation (qualitative) and cap maturity verdict at EMERGING_SIGNAL.
- If geographic market is unspecified by user, report per-region evidence separately and mark global generalization [UNRESOLVED].
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
