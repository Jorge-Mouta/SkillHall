---
name: purple-team-exercise-planner
description: "Design structured purple-team adversary-emulation exercises and defensive tabletop drills mapping explicit threat hypotheses to expected log telemetry, blue-team detection checkpoints, containment timing targets, safety stop conditions, and prioritized detection-gap backlogs. Use when planning a collaborative red/blue validation sprint, security tabletop exercise, or telemetry readiness drill. Do not use for active live incident response runbooks (route to security/incident-response-planner), writing individual SIEM queries (route to security/detection-rule-auditor), or unauthorized live exploitation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "purple-team,tabletop,adversary-emulation,attck,detection,resilience"
  status: "VERIFIED"
---

# Purple Team Exercise Planner

Produce an authorized, bounded exercise plan that links threat hypotheses to telemetry, detection checkpoints, containment targets, safety gates, and a ranked detection-gap backlog. All emulation references are defensive planning constructs with no exploit payloads. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Written authorization, approved scope (systems, environments, time window), participating red and blue roles, and named exercise owner
- Threat hypotheses to validate, mapped to defensive tactic and technique identifiers with explicit exclusions
- Available log sources, telemetry retention constraints, and current detection coverage claims
- Agreed containment timing targets, rollback procedure, communication channel, and stop-condition authority

## Abstract Capability Contract

- `read_target` to inspect the authorization brief, scope statement, telemetry inventory, and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observed telemetry from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the exercise plan, safety gates, and prioritized backlog with evidence and next action.

## Execution protocol

1. Confirm authorization, environment isolation, scope boundaries, out-of-scope assets, observer rules, and the single person empowered to call a halt before designing any scenario.
2. State each threat hypothesis as a testable defensive question: assumed precondition, approved benign emulation action at an abstract level, and the MITRE ATT&CK tactic or technique reference used purely for defensive coverage mapping.
3. For each hypothesis, list expected log telemetry by source, event type, and key fields (identity, host, process, parent process, destination, timestamp), plus collection latency and retention requirements.
4. Define blue-team detection checkpoints: the observable signal, the analytics or alert logic description without query code, the expected alert latency, and the evidence artifact to capture at each checkpoint.
5. Set measurable containment timing targets from first reliable alert to triage acknowledgement, isolation decision, and recovery handoff; separate target values from measured values and mark unmeasured targets as proposed.
6. Specify safety stop conditions with triggers and abort owner: unauthorized asset contact, production data exposure, unintended persistence, telemetry loss, containment failure, or participant safety concern; define the rollback and debrief notification path.
7. Build a run-of-show schedule with pre-brief, execution windows, checkpoint reviews, halt drills, and debrief; keep actions bounded to the approved environment and prohibit credential harvesting or live exploit payloads.
8. Convert missed or delayed checkpoints into a prioritized detection-gap backlog with severity rationale, owner, required telemetry fix, verification test, and target review date; record accounting of every hypothesis against its checkpoints and backlog items.

## STOP and escalation

- Stop and decline requests for live exploitation, malware, credential collection, or unauthorized targeting of systems; offer a bounded tabletop or benign telemetry simulation instead.
- If authorization or safety ownership is ambiguous, pause scenario design, record the specific missing approval, and escalate to the exercise owner rather than assuming consent.
- Defer active incident response runbooks to security/incident-response-planner and individual SIEM query authoring to security/detection-rule-auditor.
- Escalate proposed production-window exercises, legal or privacy impacts, and third-party system involvement to the appropriate authoritative reviewer.

## Output contract

- Authorization summary, bounded scope, exclusions, roles, and halt authority
- Hypothesis-to-telemetry matrix with detection checkpoints, timing targets, and evidence artifacts
- Safety stop conditions, rollback steps, and run-of-show schedule
- Prioritized detection-gap backlog with owners, verification tests, and residual risks
- Explicit list of unverified controls, pending measurements, and re-review triggers

## Degraded-mode fallback

- If telemetry inventory is incomplete, mark affected checkpoints as provisional and list the exact log sources and fields to confirm before execution.
- If timing targets lack a baseline, label them proposed targets and record them as calibration questions for the debrief.
- If an artifact, test, or measurement is unavailable, state that evidence is pending; do not claim an observed detection result.
- After lost session context, re-read the authorization brief, scope, and current checkpoint decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
