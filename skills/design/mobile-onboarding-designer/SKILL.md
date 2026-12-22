---
name: mobile-onboarding-designer
description: "Designs a short mobile first-use flow around one early value moment: permission requests at point of need, optional skip, empty/error/retry states and an explicit completion signal. Use when shaping a consumer mobile app's first-run experience or repairing a broken onboarding state path. Do not use for developer CLI or SDK onboarding, lifecycle re-engagement campaigns, or full login and security design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "mobile-onboarding,permission-ux,empty-states,retry-flow,first-run,skip-path"
  status: "VERIFIED"
---

# Mobile Onboarding Designer

Shape a short mobile first-run path that reaches first value, handles denial and failure, and signals completion. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- first value moment, target user action and success definition
- required permissions, trigger moments and denial behavior
- existing empty, error and retry states plus copy
- known onboarding drop-off or bug symptoms

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define the single first value moment and how completion is measured; remove steps that do not serve it.
2. Draft the shortest path, targeting three screens or fewer, with an explicit optional skip to useful content.
3. Place each permission at the moment its value is clear; write the rationale, denied path and settings fallback.
4. Specify empty, loading, offline, error and retry states with preserved input and no dead loops.
5. Define the completion signal and next action; ensure dismissal alone is not counted as success.
6. Check resumability after kill, denial or later permission grant.
7. Test the flow against denial, offline, zero-data and interruption scenarios.

## STOP and escalation

- Stop when the first-value path, permission timing, failure states, skip and completion are specified.
- If product value or permissions are unclear, use provisional assumptions labeled for confirmation.
- Do not expand into lifecycle campaigns or security and login architecture.

## Output contract

- Step-by-step first-use flow with entry points and skip path
- State table for permission, empty, loading, error and retry
- Completion signal and measurement definition
- Verification scenarios for denial, offline, interruption and resume

## Degraded-mode fallback

- If no analytics or drop-off data is supplied, design from stated constraints and mark performance claims unmeasured.
- If permission policy is unknown, specify both grant and denial paths and flag platform or legal review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
