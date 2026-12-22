---
name: campaign-experiment-planner
description: "Use when planning a measurable acquisition experiment with a testable hypothesis, audience and channel, isolated creative variables, budget cap, metric and attribution plan, and predeclared stop rules and guardrails. Do not use for launching or optimizing live paid campaigns, writing creative, implementing tracking, or running statistical analysis on completed tests; this skill produces a plan for a human to execute."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "acquisition-experiments,campaign-planning,budget-guardrails,attribution,stop-rules"
  status: "VERIFIED"
---

# Campaign Experiment Planner

Plan a bounded, measurable acquisition test without executing paid media. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Business goal, baseline conversion data if supplied, and the decision the test should inform
- Audience, channel options, and any access constraints such as no ad account or no customer list
- Available budget range and test window
- Tracking sources and known attribution gaps

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the decision and testable hypothesis, including the change, expected direction, and minimum meaningful effect; mark effect sizes as assumptions unless supplied.
2. Define audience and channel from supplied reach and constraints; state exclusions and do not assume access to lists or ad accounts.
3. Isolate creative variables so only one primary variable changes per comparison, and list held-constant elements to avoid confounded tests.
4. Set a budget cap, duration, and metric hierarchy: primary conversion, secondary quality or CAC, and attribution method using available tracking; flag unmatched or inferred conversions.
5. Predeclare stop rules and guardrails for spend, conversion floor, CAC, and complaint or refund thresholds before any spend; name who reviews and when.
6. Produce a launch-readiness checklist for tracking, audience, and budget settings; verify assumptions and do not execute campaigns or change ad accounts.

## STOP and escalation

- If budget, duration, or success metric is missing, use explicit provisional assumptions such as a stated cap and 14-day window and mark them for confirmation rather than blocking.
- Stop if asked to launch ads, spend money, access ad accounts, or bypass tracking or consent; provide a plan for a human instead.
- If attribution data is unavailable, downgrade to a proxy metric, label results directional, and note the tracking fix needed before scaling.

## Output contract

- Hypothesis, audience, channel, creative variable, budget cap, and duration
- Metric hierarchy with attribution method and known measurement limits
- Predeclared stop rules, guardrails, and review checkpoints
- Launch-readiness checklist for a human owner; no campaign executed

## Degraded-mode fallback

- Deliver a minimal one-variable plan with a conservative budget cap and a measurement caveat when inputs are incomplete.
- If no channel access is confirmed, propose an owned-channel or partner test and list access as a dependency.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[FTC advertising FAQ for small businesses](https://www.ftc.gov/business-guidance/resources/advertising-faqs-guide-small-business) — U.S. evidence and disclosure context; verify applicable jurisdiction separately.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
