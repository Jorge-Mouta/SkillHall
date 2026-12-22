---
name: simulation-model-designer
description: "Design management or sandbox simulation systems on paper: state, stocks and flows, actor behavior, time horizon, and invariant/playtest failure criteria. Use when modeling an original economy, settlement, or production loop for a game. Do not use for engine code, live financial forecasts, or regulated investment advice."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "simulation-design,stocks-and-flows,actor-behavior,invariant-testing,sandbox-balance"
  status: "VERIFIED"
---

# Simulation Model Designer

Define a simulation's state, flows, and failure criteria so it can be tested on paper. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Simulation fantasy, actors, and player decisions
- Target time horizon and pacing
- Known constraints or missing mechanics

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. List state variables and units, marking which are player-visible and which are hidden.
2. Draw stocks and flows for each resource, naming sources, sinks, and conversion rules; check conservation or intentional loss.
3. Define actor behavior as bounded rules using local state only, with a fallback action and no omniscient decisions.
4. Set the time horizon and tick meaning, and state pacing expectations without claiming measured balance.
5. Write invariants such as non-negative stocks and bounded queues, and identify failure criteria that would make a playtest invalid.
6. Walk a 3-5 step paper trace with one player action and one shock; record the resulting state and any broken invariant.
7. List tuning levers, playtest questions, and missing evidence; do not present forecasts as validated.

## STOP and escalation

- Stop when state, stocks/flows, actor rules, horizon, invariants, and one paper trace are documented.
- If key conversion rules are undefined, return a provisional model with labeled placeholders instead of stalling.

## Output contract

- State table with units, visibility, and initial values
- Stock/flow map with sources, sinks, and conversions
- Bounded actor rules and fallback
- Invariants, failure criteria, and paper-trace results

## Degraded-mode fallback

- If numbers are unavailable, use symbolic rates and a trace that shows direction of change only.
- If the time horizon is unknown, propose short and long horizons with a note to calibrate.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
