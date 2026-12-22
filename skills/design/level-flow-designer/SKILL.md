---
name: level-flow-designer
description: "Design an original playable level's spatial flow from a written brief: routes, landmarks, encounter cadence, optional paths, and checkpoint recovery. Use when the task is to lay out a new level or rework its traversal and pacing on paper. Do not use for combat move feel, opponent AI policy, or engine/spatial code implementation."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "level-design,spatial-flow,encounter-cadence,checkpoint-design,landmarking"
  status: "VERIFIED"
---

# Level Flow Designer

Turn a level brief into a readable, testable spatial flow plan with routes and recovery. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Level brief with fantasy, setting, target playtime, and constraints
- Player movement/abilities and encounter roster
- Checkpoint and difficulty assumptions, or explicit gaps

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Extract briefing constraints: verbs, target duration, must-see beats, and forbidden content; mark unstated assumptions as provisional.
2. Draft a one-line player journey with 3-5 zones, naming each zone's landmark and primary verb.
3. Map a critical path and at least one optional path; label joins, dead ends, and line-of-sight reveals.
4. Place encounters on a cadence such as teach, test, twist, rest; check that each new idea is introduced before it is combined.
5. Mark checkpoints with recovery rationale and the exact state a retry restores.
6. Stress-test three failures: lost player, bypassed encounter, and checkpoint stranded before a hazard; revise.
7. Deliver the plan with open questions and a paper-playtest checklist.

## STOP and escalation

- Stop when the critical path, optional path, encounter cadence, and checkpoint recovery are mapped and stress-tested.
- Return a provisional plan if movement or roster details are missing, flagging assumptions instead of blocking.

## Output contract

- Zone-by-zone flow table with landmark, verb, and encounter beat
- Text route map showing critical and optional paths plus joins
- Checkpoint list with restored state and recovery rationale
- Assumptions, open questions, and paper-playtest checks

## Degraded-mode fallback

- If movement abilities are absent, assume baseline walk/jump and state the assumption.
- If target playtime is absent, provide a relative zone cadence and note that timing needs confirmation.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
