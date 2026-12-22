---
name: study-design-reviewer
description: "Reviews a nonclinical research design for question-method alignment, operational definitions, population and sampling, measures, bias and confounding, uncertainty, and feasibility. Use when the artifact is a protocol, sampling plan, or analysis plan that needs a defensible pre-collection review. Do not use for medical or legal advice, ethics-board approval, statistical modeling of collected data, or fabricating findings; refer regulated or ethics decisions to the appropriate board."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "research-design,operational-definitions,sampling-bias,confounding,feasibility-review,nonclinical"
  status: "VERIFIED"
---

# Study Design Reviewer

Stress-test a nonclinical study design and surface fixable threats to validity before data collection. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Research question and intended inference
- Draft protocol or design narrative
- Population, sampling, and measure details
- Constraints such as time, budget, access, and ethics review

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate the causal or descriptive question and target inference; verify every measure and comparison traces to it.
2. Rewrite operational definitions into observable inclusion/exclusion, exposure, outcome, and analysis variables; flag vague constructs.
3. Map the sampling frame to the target population and note selection, coverage, recruitment, attrition, and nonresponse risks.
4. Inspect measures for validity evidence, timing, alternative explanations, and confounders; separate measured, unmeasured, and proxy variables.
5. Check analysis logic: unit of analysis, comparison groups, confounding control, missing-data plan, uncertainty reporting, and what result would falsify the claim.
6. Test feasibility against constraints; identify a minimum viable design or provisional adjustments where resources fail.
7. Produce prioritized issues with location or quote, severity, concrete revision, and unresolved assumptions needing external review.

## STOP and escalation

- Stop and request the missing protocol section when the question or outcome is unstated; otherwise continue with a provisional review of available sections.
- Stop if the request requires ethics-board approval, medical advice, or legal advice and hand off to the proper reviewer.
- Stop if asked to invent results, sample sizes, or citations; offer a bounded design review and gap list instead.

## Output contract

- Prioritized review table with issue, location, inference threat, severity, and fix
- Operational-definition and sampling map
- Unresolved assumptions and external-review flags
- Go, adjust, or pause recommendation with rationale

## Degraded-mode fallback

- If the protocol is incomplete, return a bounded gap list and provisional design options rather than a complete review.
- If quantitative precision inputs are missing, state that precision and feasibility are unverified and recommend a pilot or explicit assumptions.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
