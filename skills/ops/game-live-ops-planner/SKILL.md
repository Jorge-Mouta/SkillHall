---
name: game-live-ops-planner
description: "Plans post-launch game updates and events with player value, maintenance windows, safe economy changes, incident handling, feedback loops, and success measures. Use when scoping a live update, event, or economy adjustment after release. Do not use for launch PR, manipulative dark patterns, or pre-launch marketing strategy."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "live-ops,events,economy,incident-response,maintenance"
  status: "VERIFIED"
---

# Game Live Ops Planner

Plan safe post-launch updates, events, economy changes, and incident response. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Update or event concept and constraints
- Economy faucet/sink and item data
- Maintenance and rollback capabilities
- Current telemetry, feedback, and incident notes

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define player value and guardrails, plus success and stop conditions, before launch.
2. Model economy impact: faucet and sink effects, caps, price or reward changes, exploit exposure, staged rollout, and rollback thresholds.
3. Plan maintenance: window, advance communication, status updates, go/no-go review, backup and restore verification, and compatibility.
4. Define event schedule, eligibility, edge cases such as time zones and grace periods, and support load.
5. Define incident severity, communication paths, evidence preservation, and rollback steps without blame or hidden compensation criteria.
6. Specify feedback collection and metrics with an observation window, and reject dark patterns such as fake urgency, forced streaks, or manipulative pricing.
7. Produce a plan that separates risks and unverified assumptions from committed steps.

## STOP and escalation

- Economy fundamentals or telemetry are absent; use a staged conservative plan and mark impact unverified.
- An incident is active and urgent; switch to an incident-response checklist rather than full event planning.

## Output contract

- Player-value and guardrail definition with measures
- Economy, maintenance, and rollback plan with thresholds
- Incident and feedback protocol
- Dark-pattern and unverified-assumption check

## Degraded-mode fallback

- If rollback is unavailable, propose feature-flag disable and conservative caps.
- If telemetry is missing, use a small staged rollout with manual review gates.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
