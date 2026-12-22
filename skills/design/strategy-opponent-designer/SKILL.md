---
name: strategy-opponent-designer
description: "Design original strategic opponent behavior on paper: bounded decision policies, information fairness, counterplay, and difficulty tests. Use when creating a new AI rival, faction, or strategic adversary for a game. Do not use for implementation AI, pathfinding code, or advice on real-world strategy, markets, or military operations."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "strategy-opponent,decision-policy,information-fairness,counterplay,difficulty-testing"
  status: "VERIFIED"
---

# Strategy Opponent Designer

Give a strategic opponent a legible, bounded policy players can read and beat. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Opponent fantasy, win condition, and available actions
- Player options and information model
- Target difficulty tier and match length

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the opponent's strategic goal and bounded action budget in one line; flag unknown rules.
2. List decision inputs: visible state, remembered events, and hidden state; forbid peeking at hidden information unless explicitly granted.
3. Write 3-5 priority rules or a small policy table: trigger, condition, action, and a fallback when no rule fires.
4. Check information fairness: mark what the player can infer, what is hidden, and how the opponent signals intent.
5. Map counterplay for each policy rule; ensure at least two distinct player answers and a failure case where the opponent overextends.
6. Assign difficulty via bounded levers such as horizon, risk tolerance, and reaction delay, not cheating resources; state a first-match readability test.
7. Provide three scenario tests: opening, midgame, and losing; add a regression check for stalemates or loops.

## STOP and escalation

- Stop when a bounded policy, fairness map, counterplay, and three tests are complete.
- If rules or information model are missing, produce a provisional policy with explicit assumptions.

## Output contract

- Goal and bounded action budget
- Policy table with triggers, conditions, actions, and fallback
- Information fairness and counterplay map
- Difficulty levers and three scenario tests

## Degraded-mode fallback

- If the action set is unknown, use abstract actions such as expand, defend, and feint, and mark them for mapping.
- If difficulty tier is absent, define relative levers and a calibration test.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
