---
name: dataset-label-auditor
description: "Audits dataset labels and annotation classes for ambiguous or unknown labels, inter-annotator disagreement, provenance, and drift without silently relabeling records. Use when reviewing an existing labeled dataset before training or evaluation. Do not use for creating new eval prompts, designing model evaluation protocols, calibrating LLM judges, or making regulatory compliance determinations."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "label-audit,annotation-quality,inter-annotator-agreement,provenance,label-drift"
  status: "VERIFIED"
---

# Dataset Label Auditor

Surface label ambiguity, disagreement, provenance gaps, and drift with evidence while preserving original annotations. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- labeled dataset with annotation records and class definitions
- annotator IDs, guidelines, adjudication history, and source metadata
- target use, split, and dataset version information
- privacy or access constraints and audit scope

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Freeze audit scope and target use; record dataset version, label schema, annotator IDs, and known changes.
2. Validate class definitions against examples: flag undefined, overlapping, outdated, or unknown classes and missing other or abstain options.
3. Check structural integrity: missing labels, duplicates, split leakage, provenance completeness, and label distribution against plan.
4. Quantify inter-annotator disagreement where multiple labels exist, with counts and appropriate agreement metrics; separate genuine ambiguity from errors and guideline gaps.
5. Audit ambiguous and unknown labels without silently changing them: tag reason, evidence, disputed status, and recommended owner.
6. Check drift across time, annotator, source, or batch; report shifts and avoid causal claims.
7. Produce a findings register with severity, sample evidence, and remediation options; do not relabel or delete without approval and versioning.

## STOP and escalation

- Stop when class ambiguity, disagreement, provenance gaps, drift, and proposed remediation are reported with evidence; do not block on perfect data.
- Stop and escalate privacy or legal issues to authorized review; do not copy sensitive examples unnecessarily.

## Output contract

- Audit report with counts, redacted examples, disagreement metrics, and drift findings.
- Ambiguity and unknown-label register with proposed remediation and owners, without silent relabeling.
- Provenance gaps, scope limitations, and versioned change recommendations.

## Degraded-mode fallback

- If annotator IDs or provenance are missing, report the audit as limited and state uncertainty from available records.
- If class definitions cannot be verified, flag them as unverified and avoid claims about label correctness.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
