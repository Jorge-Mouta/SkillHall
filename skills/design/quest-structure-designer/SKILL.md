---
name: quest-structure-designer
description: "Designs original quest objectives, optional branches, prerequisites, failure and recovery paths, pacing, and reward links from a supplied game premise and constraints. Use when a team needs an implementable quest skeleton with clear state transitions; do not use for dialogue graph auditing or overarching narrative arcs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "quest-design,objectives,branching,game-systems,pacing,rewards"
  status: "VERIFIED"
---

# Quest Structure Designer

Turn a supplied premise and constraints into an implementable quest structure with branches, recovery, pacing, and reward links. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied game premise, player fantasy, and quest goal
- Target session length, content limits, and gameplay mechanics available
- Tone and platform constraints supplied by the team
- Known reward or progression pointers, or an explicit statement that they are not supplied

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate the supplied premise and constraints, and mark unknowns instead of inventing lore or mechanics.
2. Define the primary objective, observable completion condition, prerequisites, and locks.
3. Add one or two optional branches, each with an explicit unlock, payoff, and effect on the main path.
4. Specify failure states and recovery routes, including retry, alternate approach, or partial progress so no failure creates a dead end.
5. Sequence pacing beats with time estimates from supplied benchmarks or clearly labeled provisional estimates.
6. Link rewards to challenge and risk, check for duplicate farming, and verify every branch has an entry and exit and every failure has recovery.
7. Hand off the state and flag list plus unresolved assumptions.

## STOP and escalation

- If the premise or target duration is missing, deliver a provisional skeleton with stated assumptions rather than blocking.
- If requirements conflict, surface the tradeoff and choose the conservative structure.
- Stop and defer if the request becomes dialogue auditing, narrative arc writing, code implementation, or compliance certification.

## Output contract

- Objective, prerequisite, and branch state table with entry and exit conditions
- Failure and recovery map covering every specified fail state
- Paced beat list with supplied or provisional durations
- Reward links and concise open questions or assumptions

## Degraded-mode fallback

- Deliver a single-path core quest plus one optional hook, marking pacing and rewards as placeholders.
- If rewards are unspecified, describe reward roles by risk tier without inventing economy values.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
