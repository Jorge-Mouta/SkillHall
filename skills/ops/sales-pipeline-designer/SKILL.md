---
name: sales-pipeline-designer
description: "Design an ethical B2B sales pipeline with stages, qualification criteria, handoffs, consent-aware follow-up, evidence, and honest metrics. Use when a sales team needs a stage model from lead to closed-won or closed-lost with clear exit criteria. Do not use for automated unsolicited outreach, lead scraping, sales guarantees, or customer onboarding planning."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "b2b-sales,pipeline-design,qualification,handoffs,sales-ethics"
  status: "VERIFIED"
---

# Sales Pipeline Designer

Define an ethical, evidence-based B2B sales pipeline with clear stages, handoffs, and metrics. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Target segment and qualification criteria (supplied or to be confirmed)
- Sales motion, deal cycle, and roles or handoff constraints
- CRM stage capacity and required data fields
- Consent, outreach, and compliance constraints (supplied)

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm ICP and disqualifiers; separate fit, need, authority, timing, and consent status; mark missing criteria as provisional.
2. Define stages from lead to closed-won or closed-lost with observable exit criteria, required evidence, buyer actions, owner, and maximum aging before review.
3. Keep qualification ethical: use buyer-stated problems and verifiable facts; prohibit fabricated urgency, hidden recording, scraped contact use, or unsolicited automated outreach.
4. Define handoffs such as marketing-to-sales, SDR-to-AE, and AE-to-onboarding with trigger, data fields, consent or opt-out status, and acceptance criteria.
5. Set follow-up rules: approval of message content, personalization based on supplied context, opt-out honored, cadence limits, and no automated unsolicited messages.
6. Choose metrics tied to stages: conversion, cycle time, evidence completeness, forecast accuracy, opt-out and complaint rate; no sales guarantees or guaranteed quota outcomes.
7. Verify by walking two sample deals through stages, checking evidence fields, handoff acceptance, opt-out handling, and identifying de-scoped or unverifiable claims.

## STOP and escalation

- Stop once stages, evidence, handoffs, follow-up, and metrics are complete enough for a pilot, with missing criteria marked provisional.
- Stop if asked for scraped contact lists, automated unsolicited messages, deceptive tactics, or sales guarantees; offer compliant alternatives.
- If legal or compliance requirements are unknown, flag review and avoid definitive consent rules.

## Output contract

- Stage table with exit criteria, evidence, owner, and aging review
- Qualification and disqualification checklist with consent status
- Handoff and follow-up rules including opt-out and no-automation boundary
- Metric definitions and verification notes, without guarantees

## Degraded-mode fallback

- Deliver a provisional pipeline skeleton with qualification questions and data-field requirements.
- Provide stage definitions only and route consent or compliance details to review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
