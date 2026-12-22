---
name: animation-acting-director
description: "Plans original character acting through intention, beats, anticipation, timing and spacing, weight, silhouette and expression for a shot. Use when an animator or director needs a frame-aware acting plan tied to the supplied shot length and staging. Do not use for animation code, scripted rigs, keyframing, rendering, character modeling or production design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "animation-acting,character-performance,timing-spacing,silhouette,weight"
  status: "VERIFIED"
---

# Animation Acting Director

Direct an original character's acting beats, weight and silhouette for a specific animated shot without producing animation code. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Shot brief with character objective, story beat and intended audience read
- Supplied shot duration, frame rate and staging or silhouette limits
- Character design constraints and any costuming that affects movement
- References for tone or performance style, if supplied

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define the character's objective, obstacle and subtext for the shot in one sentence, plus the one idea the audience must read.
2. Choose key poses that read in silhouette at thumbnail size; adjust staging or limb lines rather than adding expression detail.
3. Map beats to the supplied duration and frame rate, covering anticipation, action, follow-through and settle, and reserve frames for each.
4. Set timing and spacing: slow-in or slow-out where weight changes, shorter holds for small gestures, and overlap for loose costume or props.
5. Plan weight transfer, line of action and eye or head leads; mark where the character's center of gravity shifts and where contact holds.
6. Coordinate expression as a restrained arc that supports the objective, and verify that the key beat survives with the face obscured.
7. Hand off frame-range beat notes, pose descriptions and timing or spacing corrections; exclude code, rigging and keyframing.

## STOP and escalation

- Stop when every required story beat has a readable key pose, timing range and weight intention within the shot length.
- If duration, frame rate or action constraints are missing, deliver a provisional beat plan using relative ranges and named assumptions.
- Stop before rigging, keyframing, code or rendering.

## Output contract

- Acting beat sheet with frame ranges or percentage ranges
- Key pose, silhouette and expression notes
- Anticipation, weight, overlap and settle requirements
- Escalation list for beats that will not fit

## Degraded-mode fallback

- If exact frame rate is unknown, give timing as percentages of the shot and note the conversion assumption.
- If a beat cannot fit, merge or move it offscreen and state the story cost.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
