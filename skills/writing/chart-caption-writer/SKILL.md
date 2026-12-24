---
name: chart-caption-writer
description: "Writes accurate, data-grounded chart captions and takeaway sentences that state units, time windows, denominators, and correlation-versus-causation limits Use when you have table or chart data values and need concise caption prose that states what the numbers show without overstating causality or extrapolating trends Do not use for auditing whether existing report numbers match SQL query IDs (route to data/chart-report-binding-auditor), checking chart visual perception distortions (route to data/perceptual-encoding-auditor), or running statistical hypothesis tests from scratch."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "chart-captions,data-storytelling,denominators,causation-guardrails,technical-writing"
  status: "VERIFIED"
---

# Chart Caption Writer

Good captions tell readers exactly what changed, relative to what denominator, over what dates, and what the chart cannot prove. Never upgrade association into causation. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Chart title/type and underlying data values with column headers and units
- Population/sample size or denominator per category or time point
- Exact date/time range covered by the data and data collection method (survey, telemetry, controlled experiment)
- Caption length budget and required takeaway angle from author

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to rewrite overclaiming draft captions into bounded factual captions.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Identify the exact quantity and unit on each axis (e.g., median response time in ms, monthly active subscribers in thousands, percent of respondents who answered 'yes') and confirm numerator/denominator definition.
2. Write the Lead Takeaway Sentence with exact before/after or group comparison numbers: compute absolute difference in native units and relative/percentage-point change separately — never confuse 'up 2 percentage points' with 'up 2%' (compute relative % change explicitly and state which one is reported).
3. Add Denominator & Population qualifier: include sample size `n` or population covered (e.g., `n = 412 surveyed customers`, `across 38 US warehouses`, `paid plans only — excludes free tier`) and flag tiny-n categories that show large percentage swings.
4. Bind Time & Window bounds verbatim (start date to end date, seasonality note if comparing partial year against full prior year): never write 'has been rising steadily' if intermediate periods dipped — describe actual trajectory (net change plus volatility/peaks if relevant).
5. Classify causal license from data method supplied: Controlled randomized experiment -> causal language permitted only for tested metric and population; Observational/survey/cross-sectional data -> use descriptive verbs (`was associated with`, `coincided with`, `was higher among`), never `drove`, `caused`, or `because`.
6. Add Limitations note for what the chart does NOT show (non-representative sample, survivorship bias, excluded regions, short follow-up window) in one concise sentence.
7. Verify every number in caption text matches supplied table cell value and computed arithmetic via `verify_state`; output both Caption (within word budget) and Data-Check Line.

## STOP and escalation
- STOP before asserting causation from observational data — rewrite with association language and note confounding unobserved.
- Never interpolate or extrapolate beyond supplied time points (for example projecting 2027 from a 2025-2026 chart unless clearly labeled separate model forecast — and then delegate forecast to model owner).
- Do not confuse percentage-point difference with percent relative change; show both formulas when stating percent change.
- ESCALATE to analyst when chart labels lack units, denominator, or time window — caption cannot be finalized without unit provenance.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Final Caption (within stated word budget) containing Lead Takeaway, Denominator/Population, Time Window, and causal-limit framing
- Computed Differences block (absolute difference, percentage-point delta where applicable, relative % change)
- Limitations sentence (sample/window/scope bounds)
- Data-Check Line confirming every caption figure matches supplied cells [VERIFIED]
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If chart lacks sample size `n`, omit numeric `n` and state denominator label as `[SAMPLE SIZE NOT SUPPLIED]` in Data-Check note (omit from public caption rather than printing placeholder inside published prose — use generic population label from axis).
- When units are given only in chart title, reuse title unit verbatim and mark unit ambiguity if two columns share unlabeled units.
- For tables with >20 rows, pick 2-3 largest/requested comparisons explicitly named in takeaway angle rather than summarizing every row.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
