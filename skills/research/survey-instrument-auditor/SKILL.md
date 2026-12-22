---
name: survey-instrument-auditor
description: "Audits a questionnaire for clear wording, question order, mutually exclusive and exhaustive response options, consistent scale direction, sampling fit, and a realistic pilot plan. Use when reviewing a draft survey before fielding. Do not use for qualitative interviewing, statistical modeling of collected data, or claiming representativeness without probability-sampling evidence; refer regulated or clinical survey decisions to the appropriate reviewer."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "survey-review,questionnaire-wording,response-options,scale-direction,sampling,pilot-plan"
  status: "VERIFIED"
---

# Survey Instrument Auditor

Catch question-design and sampling defects that would make survey data uninterpretable before fielding. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Survey purpose and target population
- Draft questionnaire with response options and routing
- Sampling or recruitment plan and survey mode
- Pilot or test plan and constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Verify the construct and target inference; map each item to a needed construct and remove items that do not serve the decision.
2. Review wording for double-barreled, leading, vague, loaded, or double-negative phrasing; check reading level and respondent burden.
3. Inspect response options for mutual exclusivity, exhaustiveness, balance, anchored labels, and justified don't know or not applicable choices.
4. Check question order, routing, context effects, matrix fatigue, sensitive items, and skip logic; flag required items that force inaccurate answers.
5. Audit sampling and recruitment against the intended inference: frame, mode coverage, nonresponse, weighting limits, and whether representativeness claims are supported.
6. Require a pilot or cognitive pretest covering timing, item nonresponse, comprehension probes, and revision criteria; do not invent statistics.
7. Deliver an item-level audit with location, defect, revision, severity, and unverified claims; flag missing sampling evidence.

## STOP and escalation

- Stop if the target population or inference is unstated; audit wording provisionally and mark sampling as unverified.
- Stop if asked to fabricate representativeness, response rates, or pilot statistics; provide an audit and required evidence instead.
- Stop if the task turns into statistical modeling of collected data; refer that work to a data-analysis skill.

## Output contract

- Item-level audit table with item, defect, revision, and severity
- Response-scale and routing checks
- Sampling inference limits and unsupported claims
- Pilot plan with revision criteria and unverified items

## Degraded-mode fallback

- If no pilot data exist, provide a limited cognitive-pretest or pen-and-paper plan and label representativeness unverified.
- If the sampling frame is inaccessible, state inference limits and suggest descriptive-sample wording rather than probability claims.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
