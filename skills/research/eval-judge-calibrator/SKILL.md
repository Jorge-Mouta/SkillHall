---
name: eval-judge-calibrator
description: "Calibrates subjective evaluation judges using blind swaps, agreement analysis, tie handling, human-reviewed samples, and uncertainty estimates. Use when a rubric-based LLM or human judge will score open-ended outputs and its reliability must be checked before use. Do not use for designing the full evaluation protocol, building prompt datasets, auditing source labels, or asserting benchmark superiority without observed trial results."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "judge-calibration,blind-evaluation,agreement,tie-handling,uncertainty"
  status: "VERIFIED"
---

# Eval Judge Calibrator

Quantify judge reliability, order bias, tie behavior, and human disagreement on a bounded sample without overclaiming. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- judge rubric, candidate judge or judges, and item-output sample
- human-reviewed reference sample and adjudication process
- swap or order constraints, tie policy, and reliability question
- budget for repeats and human review

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Freeze the rubric and scoring scale with explicit tie policy, missing or abstain rules, and score examples.
2. Build a blind calibration sample from representative items and outputs; randomize or swap A/B positions to detect position bias.
3. Collect repeated judgments and human-reviewed labels on a stratified subset; record rater IDs and disagreements without resolving them prematurely.
4. Compute agreement metrics with intervals and counts, plus tie and abstain rates; avoid single-number reliability claims on small samples.
5. Run blind swaps comparing A/B and B/A, quantify order-flip rate, and inspect systematic rubric drift or verbosity bias.
6. Route low-agreement items to human adjudication; revise rubric wording, examples, or tie rules, then recheck on a fresh slice without hiding failures.
7. Report calibration limits and uncertainty; do not claim benchmark wins or generalize beyond the sampled items.

## STOP and escalation

- Stop when agreement, swap and order effects, tie handling, human-reviewed disagreements, and uncertainty are reported for the calibration sample.
- Stop and escalate if judge conflicts raise safety or legal concerns, or if human review is unavailable; report provisional reliability and unmeasured status.

## Output contract

- Calibration report with agreement statistics, intervals, tie and abstain rates, and sampled counts.
- Blind-swap and order-effect results plus flagged systematic biases.
- Human-reviewed disagreement log, rubric revision notes, and scope limits; no unobserved benchmark claims.

## Degraded-mode fallback

- If human labels or repeats are unavailable, report provisional judge behavior with explicit gaps and do not treat agreement as established.
- If swaps are impossible, note the unmeasured position-bias risk and recommend a smaller blind check.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[NIST AI Risk Management Framework Measure Playbook](https://airc.nist.gov/airmf-resources/playbook/measure/) — evaluation, monitoring and uncertainty.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
