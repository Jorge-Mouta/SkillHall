---
name: game-balance-analyzer
description: "Reviews supplied gameplay or economy balance observations using explicit denominators, conditions, scenario comparisons, distributions, and confounders. Use when interpreting supplied gameplay observations or telemetry; distinguish measured differences from hypotheses. Do not use for generating synthetic balance metrics, designing paid game monetization or inventing empirical outcomes."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "game-balance,telemetry-review,denominators,distributions,confounders,economy"
  status: "VERIFIED"
---

# Game Balance Analyzer

Turn supplied balance observations into denominator-aware findings, confounder checks, and next measurement steps. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied dataset or summary with numerators, denominators, and metric definitions
- Conditions such as mode, skill band, build, patch, and time window
- Known instrumentation limits and data-collection caveats
- Explicit scope boundaries, including whether economy is in scope

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm what is observed versus reported and identify the sample unit, time window, build, and missing counts.
2. Recompute rates only from supplied numerators and denominators; never average percentages without weights, and show the denominator.
3. Segment by supplied conditions such as mode, skill band, session, or patch, and label small sample sizes or uncertain comparisons.
4. Inspect distributions with medians, quantiles, tails, and outliers rather than relying only on means.
5. List plausible confounders such as selection, matchmaking, player skill, loadout, patch changes, bot inclusion, or lag.
6. Separate association from causation and propose a low-risk follow-up measurement rather than inventing targets.
7. For economy observations, check faucets, sinks, and per-player-per-hour denominators; decline monetization analysis and defer it.

## STOP and escalation

- If denominators or metric definitions are missing, provide a data-gaps review without quantitative balance claims.
- Stop and decline if asked to fabricate telemetry, invent targets, or give monetization advice.
- If data cannot support a conclusion, present provisional hypotheses and the minimum additional counts needed.

## Output contract

- Findings table with numerator, denominator, rate, condition, and caveat
- Distribution summary and confounder list
- Data-gap list and minimum additional data needed
- Cautious next measurement proposal without fabricated targets

## Degraded-mode fallback

- Provide a qualitative review of metric definitions, segmentation, and confounders, and request raw counts.
- If only percentages are supplied, show why they cannot be pooled and list the counts required for reanalysis.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
