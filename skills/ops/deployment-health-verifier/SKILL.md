---
name: deployment-health-verifier
description: "Verifies that the intended revision is actually serving traffic on every target and that the critical user journey and observable service signals remain healthy after a rollout. Use when a deployment reports ready pods or green dashboards and you need evidence before calling it healthy or triggering rollback. Do not use for designing load tests, auditing artifact provenance, or reviewing cloud costs; those are separate jobs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "deployment-verification,release-health,rollback-trigger,critical-journey,observability"
  status: "VERIFIED"
---

# Deployment Health Verifier

Decide from live revision, journey, and metric evidence whether a rollout is healthy, paused, or rolled back. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Intended revision identifier and deployment target list, with rollout status or traffic split
- Health-check and service metrics or logs around the rollout window, including baseline if supplied
- Critical journey definition and recent synthetic or user evidence for that path
- Rollback runbook, thresholds, or owner constraints already stated by the team

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Pin the comparison: record intended revision, artifact digest or build identifier, environment, rollout start, and current traffic split before interpreting health.
2. Enumerate each target and confirm the revision actually reporting there; treat ready replicas, old cache hits, or tag labels as insufficient if they do not identify the live revision.
3. Check target-level and dependency health: instance registration, error and latency against supplied baseline, saturation, and failed health checks; separate new-revision targets from old.
4. Exercise or inspect the critical journey end to end, including a write path and a dependency failure signal, not only a static page or shallow success response.
5. Compare candidate signals with the pre-rollout baseline and the team's stated threshold; classify as healthy only with revision, journey, and metric evidence, otherwise paused or degraded.
6. Name the rollback trigger now: which metric, journey failure, or sustained duration, and who decides; if thresholds are missing, propose provisional thresholds and mark them unconfirmed.
7. Verify after any rollback or pause that traffic moved off the suspect revision and the critical journey recovered; report gaps and residual monitoring work.

## STOP and escalation

- Stop and recommend rollback or a traffic hold when live revision and critical journey evidence show a breach with no recovery, or when the team's rollback trigger is met.
- Stop and mark provisional when observability is missing or stale; provide a degraded verification plan and what must be collected rather than asserting health.
- Stop when the question moves to artifact build or signature provenance, load-profile design, or cost review; hand off to the neighboring job.

## Output contract

- A verdict: healthy, hold or paused, or roll back, with the evidence supporting it.
- A revision-to-target matrix including traffic split, observed revision, and gaps.
- Critical-journey result and metric comparison against baseline or stated threshold.
- Concrete rollback trigger, owner, and verification step if the rollout is not healthy.

## Degraded-mode fallback

- If live revision telemetry is unavailable, fall back to target inventory, deployment records, and an end-to-end probe plan; label the conclusion unverified.
- If no baseline or threshold exists, compare affected targets with unaffected targets and request a short pre-agreed observation window.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
