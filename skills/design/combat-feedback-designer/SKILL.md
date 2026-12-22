---
name: combat-feedback-designer
description: "Design original combat moves with readable telegraphs, counterplay, hit feedback, difficulty, and recovery windows. Use when shaping a specific attack, defensive response, or boss/encounter move set on paper. Do not use for game-loop code, damage formulas tied to RPG progression, or level layout."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "combat-design,telegraph,counterplay,hit-feedback,difficulty-tuning"
  status: "VERIFIED"
---

# Combat Feedback Designer

Make each attack readable and fair to answer before tuning difficulty. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Attack concept and combat fantasy
- Player defensive verbs and timing budget
- Target difficulty tier and encounter context

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define the attack's purpose in one sentence: what it tests and what it rewards; note missing timing data.
2. Specify wind-up telegraph using at least two readable channels such as pose, audio, or color, with minimum duration relative to reaction budget.
3. Name the counterplay set: dodge, block, parry, positioning, or interrupt; ensure at least one universal and one skilled answer.
4. Define hit feedback: contact moment, stagger, sound/visual cue, and what the player learns; mark unverified feel claims.
5. Set recovery windows for attacker and defender, and state how recovery changes on whiff or block.
6. Assign difficulty tier and test matrix: first exposure, repeat, mixed with one other attack; include a failure/recovery case.
7. Run a paper fairness check: can a player who sees the telegraph once answer it? Revise if the answer relies on memorization.

## STOP and escalation

- Stop when telegraph channels, at least one universal counter, recovery, and a first-exposure fairness check are specified.
- If timing or control data is unavailable, label feedback and difficulty provisional rather than blocking.

## Output contract

- Attack card with purpose, telegraph channels, and timing
- Counterplay list marking universal and skilled answers
- Hit/stagger/recovery table including whiff and block
- Difficulty tier and three-scenario paper test

## Degraded-mode fallback

- If player verbs are unknown, design against baseline dodge and block and flag the assumption.
- If no difficulty tier is given, propose a relative tier with a test to calibrate later.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
