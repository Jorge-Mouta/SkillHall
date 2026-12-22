---
name: generated-output-review-planner
description: "Designs a reviewer workflow for AI-generated artifacts, covering sampling, reviewer roles, escalation, evidence capture, and reproducible provenance. Use when planning human review of outputs such as summaries, code, or reports before release. Do not use for generic AI governance audits, model monitoring, or serving API design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "ai-review-workflow,sampling-plan,escalation,provenance,evidence-capture"
  status: "VERIFIED"
---

# Ai Output Review Planner

Turn AI output review into a repeatable workflow with traceable evidence, calibrated sampling, and explicit escalation paths. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Artifact types, risk levels, and release consequences
- Available generation metadata, prompts, sources, and provenance records
- Reviewer roles, qualifications, authority, and capacity
- Volume, turnaround constraints, and existing review process

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Classify artifacts by risk and reversibility, then assign review depth such as full review, sampled review, or post-release review without assuming every output needs full review.
2. Define the sampling unit, frame, rate, stratification, and random or risk-weighted method; record volume, version, and selection seed so the sample is reproducible.
3. Specify required provenance per artifact: prompt, model and version, generation time, source inputs or citations, transformations, and immutable record or hash where available; mark gaps explicitly.
4. Define a reviewer checklist and decision codes; require evidence fields for what was checked, which source was used, and the outcome rather than free-form approval.
5. Set escalation triggers such as low confidence, sensitive domain, conflicting evidence, or policy edge cases, with a named authority and a resolution rule that blocks release when unresolved.
6. Design feedback and audit loops: track defect rates by artifact type, reviewer, and sampling batch; recalibrate sampling and store decisions with versions for reproducibility.

## STOP and escalation

- Provenance cannot be reconstructed for an artifact class: mark the class unauditable and route it to full review or block release until provenance is fixed.
- Risk levels are unknown: use conservative provisional triage and flag them for owner confirmation.
- No escalation authority is named: return a workflow with an explicit blocking escalation-role placeholder rather than assuming approval.

## Output contract

- Review workflow with roles, review depth, and reproducible sampling design
- Provenance and reviewer evidence schema
- Escalation matrix with triggers, authority, and blocking conditions
- Audit trail and recalibration plan with tracking metrics

## Degraded-mode fallback

- If a sampling frame is unavailable, use a consecutive batch with timestamps and disclose that it is not probabilistic.
- If provenance metadata is missing, require source snapshots and a manual provenance log before release.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
