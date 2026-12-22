---
name: capacity-load-planner
description: "Designs a representative load-test profile with explicit workload assumptions, concurrency and throughput models, latency distributions, safety caps, and bottleneck probes. Use when a team needs a defensible capacity plan or test design before running load, not a fabricated performance number. Do not use for verifying a live deployment, auditing costs, or reporting executed benchmark results that were not supplied."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "load-profile-design,capacity-planning,workload-modeling,bottleneck-testing,safety-caps,latency-distributions"
  status: "VERIFIED"
---

# Capacity Load Planner

Produce a bounded, assumption-explicit load-test plan that isolates bottlenecks without presenting models as measurements. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Observed traffic mix, peak ratios, or user-journey counts, with the observation period
- Service topology, scaling limits, dependency limits, and test-environment differences
- Latency or throughput targets and any fixed safety constraints
- Test window, data setup, and abort or rollback constraints

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the decision the test must support and the target environment, then separate production constraints from test-environment limits.
2. Build journey mix from supplied observations; record arrival pattern, think time, session length, and peak factor, and flag each assumption that lacks data.
3. Convert demand into rates and concurrency explicitly: peak requests per second by journey, then concurrency from throughput times service time, showing arithmetic rather than asserting a user count.
4. Define latency distributions and success criteria by journey, including median and tail, error classes, and completion rate; avoid one global average that hides write-path behavior.
5. Set hard safety caps before any run: maximum request rate, in-flight concurrency, error-rate abort, database or dependency connection ceiling, and a kill switch; keep a margin below stated limits.
6. Design staged probes including warmup, baseline, stepped ramp, steady-state, and targeted bottleneck tests so one dependency or path is stressed at a time while arrival mix remains realistic.
7. Label modeled numbers as estimates; after execution, compare measured distributions with predictions and report environment or autoscaling differences before any capacity claim.

## STOP and escalation

- Stop when a requested safety cap cannot be enforced or test isolation is unknown; deliver a paper profile and prerequisites instead of green-lighting the run.
- Stop and use provisional assumptions when traffic observations are absent or stale; require validation against current analytics before treating the profile as representative.
- Stop at the planning boundary when asked to certify actual capacity from a model or from an un-supplied test; state that results require measurement.

## Output contract

- A load-profile table with journeys, arrival and think-time assumptions, peak RPS, concurrency arithmetic, and data source or uncertainty.
- Safety caps and abort conditions with owners and pre-run checks.
- Staged test matrix naming the bottleneck targeted in each step and success or failure interpretation.
- A results boundary statement distinguishing modeled estimates from measured outcomes.

## Degraded-mode fallback

- If peak data is missing, provide low, base, and high profiles with stated multipliers and a short instrumentation step, not a single confident number.
- If environment limits are unknown, cap the plan at a conservative exploratory step and list the dependency limits that must be confirmed.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
