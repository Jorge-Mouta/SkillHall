---
name: evaluation-dataset-designer
description: "Creates prompt-evaluation datasets with representative task cases, expected truth, provenance, ambiguity handling, and leakage isolation. Use when drafting or reviewing an eval set for a defined task before judge or model scoring. Do not use for running benchmarks, computing model metrics, calibrating judges, or silently relabeling production annotations."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "eval-datasets,prompt-design,leakage-isolation,provenance,ambiguity"
  status: "VERIFIED"
---

# Prompt Eval Dataset Designer

Build an auditable prompt-evaluation dataset with representative cases, expected truth, provenance, and isolated splits. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- task definition, target population, and intended decision
- source material or seed examples with usage rights
- label or expected-answer rubric and ambiguity policy
- known leakage risks, privacy constraints, and size target

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Write the task contract: input fields, allowed outputs, expected-truth format, and what counts as correct or acceptable.
2. Define a sampling frame and case matrix across task types, difficulty, edge cases, languages, and refusal cases; mark coverage gaps.
3. Draft cases from seeds or real sources with provenance and consent or licensing status; avoid copying held-out test items.
4. Assign expected truth with the rubric; tag ambiguous, underspecified, or disputed cases separately instead of forcing a label.
5. Isolate leakage by deduplicating against train and test sources, removing answer-bearing cues, and separating dev, calibration, and held-out sets with IDs.
6. Validate structural coverage, label balance against plan, adversarial cases, and provenance completeness; quantify ambiguity rate.
7. Freeze a version with changelog and usage note; do not execute benchmarks or claim model performance.

## STOP and escalation

- Stop when the dataset has a task contract, case matrix, expected truth, provenance, ambiguity tags, and isolated splits; record remaining gaps.
- Stop and request source-rights or privacy review if seed data provenance is unclear; do not include unlicensed or sensitive text.

## Output contract

- Dataset records with case ID, prompt or input, expected truth or rubric, tags, provenance, and split.
- Coverage matrix, leakage and deduplication log, and ambiguity report.
- Version note stating unexecuted status and known limitations.

## Degraded-mode fallback

- If source examples or labels are unavailable, produce a provisional synthetic set marked as such with assumptions and no representativeness claim.
- If ambiguity cannot be resolved, retain disputed cases in a separate bucket with rubric options.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
