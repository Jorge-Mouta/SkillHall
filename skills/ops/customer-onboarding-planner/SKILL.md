---
name: customer-onboarding-planner
description: "Plan a customer's journey from signup to first value, including stage milestones, likely blockers, support touchpoints, and evidence that value was reached. Use when a team needs a customer-facing onboarding plan with owners and exit criteria. Do not use for developer quickstarts, API or SDK setup guides, sales demos, or churn forecasting."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "customer-onboarding,first-value,journey-planning,support-design,activation-metrics"
  status: "VERIFIED"
---

# Customer Onboarding Planner

Turn signup-to-first-value goals into staged, evidence-backed onboarding plans with support and blockers. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Definition of first value and priority signup segments
- Known setup steps, prerequisites, and likely blockers (supplied)
- Support channels, hours, languages, and capacity
- Existing activation data or an explicit statement that it is unavailable

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the observable first-value moment and split signup segments by intent and readiness; label every unverified assumption.
2. Map stages from signup to first value with entry and exit criteria, customer and support owners, and estimated elapsed time marked as an estimate.
3. Attach one evidence artifact per stage gate, such as a saved dashboard or completed setup, and separate success signals from vanity activity.
4. List stage-specific blockers and design one low-effort unblock per blocker using checklists, office hours, or templated support responses; exclude code samples, SDK instructions, and developer quickstart content.
5. Define support touchpoints, consent-aware outreach, escalation path, and response expectations within supplied support capacity.
6. Specify measurement: cohort definition, event names, baseline or placeholder, review cadence; mark unmeasured metrics as assumptions.
7. Verify the plan by walking both priority segments through every gate and confirming no gate depends on missing data or unavailable support; record open questions.

## STOP and escalation

- Stop once every segment has a complete signup-to-first-value path with evidence and owners, or when remaining gaps are explicitly marked provisional.
- Stop and scope out if the request requires developer quickstart, API integration build, or sales demo work.
- Stop if first value cannot be defined; provide provisional options for confirmation rather than inventing it.

## Output contract

- Stage table with milestone, exit evidence, owner, target timing, and blocker unblock
- Support and escalation plan with consent boundaries and capacity notes
- Measurement plan with event definitions, baseline status, and review cadence
- Assumptions and open questions list

## Degraded-mode fallback

- Deliver a provisional journey with assumptions labeled and a short list of missing decisions or data.
- Use a minimal stage-gate skeleton and identify support touchpoints that need capacity confirmation.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
