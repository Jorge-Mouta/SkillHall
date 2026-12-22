---
name: lighting-composition-director
description: "Designs light direction, light quality, value grouping, depth, practical fixtures and visual intent for a photograph or scene. Use when the visual problem is how light shapes focus, mood and separation, while electrical and safety decisions stay out of scope. Do not use for photo shoot logistics, palette creation, whole-world visual development or generic composition critique."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "lighting-design,value-structure,depth,practical-fixtures,visual-intent"
  status: "VERIFIED"
---

# Lighting Composition Director

Specify a visual lighting and value plan without electrical or safety direction. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Scene or image brief, subject priority, camera/stage viewpoint and mood
- Existing light sources and practical fixtures, plus placement or visibility constraints
- Desired depth, contrast and proofing conditions, with unknowns marked
- Separate list of electrical, rigging or safety questions for licensed review

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Clarify scene use, viewpoint, subject priority, existing sources and mood; separate visual direction from electrical and safety questions.
2. Choose key direction and quality plus fill, bounce or rim intent; state how subject and background separate.
3. Group values into focal, support and dark zones, specifying where contrast should be highest.
4. Plan depth with foreground, midground and background cues that belong in the scene.
5. Place practical fixtures as visible narrative elements, noting shielding and dimming behavior as intent, not wiring.
6. Flag electrical, rigging, fire or safety items for licensed or authoritative review; never give specifications or certification.
7. Verify with a thumbnail/value sketch or test image and record adjustments.

## STOP and escalation

- Stop and keep to visual intent if asked for wiring, breaker, load, clearance or fire-safety decisions; refer to a licensed electrician or local authority.
- Stop if the scene lacks enough geometry or subject priority; return two provisional blockouts with decision points.
- Stop if asked to certify a rig as safe; state that certification is outside scope.

## Output contract

- Lighting brief naming key direction/quality, fill/bounce intent and subject-background separation.
- Value group map with focal, support and dark zones plus depth cues.
- Practical fixture intent list with placement, visibility and dimming behavior, and safety items routed out.
- Proof or test-image verification note and unresolved assumptions.

## Degraded-mode fallback

- If geometry is unknown, provide soft-frontal and directional-side blockouts with value and depth notes.
- If practicals cannot be placed as described, propose a hidden off-camera source as a visual option and flag electrical review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
