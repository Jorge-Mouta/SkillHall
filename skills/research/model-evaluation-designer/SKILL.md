---
name: model-evaluation-designer
description: "Designs task-specific model evaluations covering baselines, target population and slices, metric validity, held-out and contamination controls, uncertainty, and safety limits. Use when planning an evaluation protocol or reviewing whether a proposed metric can support a decision. Do not use for executing benchmarks, annotating datasets, calibrating LLM judges, or reporting measured performance without trial evidence."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "evaluation-design,model-evaluation,uncertainty,safety-limits,metric-validity"
  status: "VERIFIED"
---

# Model Evaluation Designer

Turn a model decision into a defensible evaluation plan with valid metrics, slices, baselines, uncertainty, and safety gates. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- decision or claim the evaluation must inform
- target population, task distribution, and critical slices
- candidate models, baselines, and available trial budget
- known safety or policy constraints and acceptable error costs

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the decision and falsifiable claim; identify what result would change the choice and who consumes it.
2. Define target population, sampling frame, and slices before modeling; mark under-specified groups as exploratory rather than representative.
3. Choose a primary metric tied to error costs plus a trivial and a strong comparator; record metric direction, aggregation, and tie handling.
4. Specify held-out splitting, contamination checks, and blinding; keep tuning data separate and record leakage risks.
5. Predefine the uncertainty method, sample-size considerations, and decision threshold before trials.
6. Add safety limits: prohibited inputs/outputs, stop rules, refusal checks, and separation of safety failures from capability scores.
7. Review for missing evidence and commit a provisional protocol; label any performance figures as hypotheses until trials run.

## STOP and escalation

- Stop when the protocol names decision, population, baseline, metric, held-out plan, uncertainty, and safety limits; otherwise record gaps.
- Stop and defer to human safety, privacy, or legal review if the evaluation would require unsafe deployment, unapproved data, or regulatory judgment.

## Output contract

- Evaluation protocol with decision, claim, population, slices, baselines, metrics, and aggregation.
- Held-out and contamination plan, uncertainty plan, and safety stop rules.
- Explicit evidence gaps and provisional status; no measured performance without trial results.

## Degraded-mode fallback

- If budget, labels, or population data are missing, deliver a provisional design with assumptions, risks, and minimum evidence needed.
- If safety concerns exceed evaluation scope, pause empirical claims and route to safety review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[NIST AI Risk Management Framework Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) — measurement, documented evaluations and uncertainty.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
