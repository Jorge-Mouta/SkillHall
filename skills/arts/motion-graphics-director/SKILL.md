---
name: motion-graphics-director
description: "Designs original kinetic typography and graphic transitions with explicit timing, easing, rhythm, readable information staging and a reduced-motion alternative where applicable. Use when a motion project needs a beat-level design plan for text and graphic transitions across supplied durations or aspect ratios. Do not use for implementation, exported templates, code, storyboard story sequences, live-action editing or static brand identity."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "kinetic-typography,motion-timing,easing,information-staging,reduced-motion"
  status: "VERIFIED"
---

# Motion Graphics Director

Design a readable, rhythmic motion spec for kinetic type and graphic transitions without implementing it. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied copy with information hierarchy and required call to action
- Deliverable duration, aspect ratio, frame rate and safe-area constraints
- Supplied audio cues, background footage or visual plates and their legibility limits
- Accessibility requirements, including reduced-motion expectations where applicable

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Extract the message hierarchy and the one action the viewer must take; estimate minimum reading time for supplied copy at its smallest display size.
2. Break the duration into entry, hold, transition and exit beats, reserving still holds after text settles so no line exits mid-read.
3. Assign each beat a timing, easing curve and spatial rule; use cut, crossfade or match-move only where it clarifies the hierarchy.
4. Check the plan against the supplied aspect ratio, safe areas, audio cues and muted-viewing conditions; trim or split copy that cannot hold.
5. Design a reduced-motion variant that replaces travel, scale, bounce and parallax with in-place fades or cuts while keeping all information.
6. Specify handoff values such as durations, delays, hold frames, easing names and contrast backing without writing code or implementation.
7. Verify the beat sheet for reading order, last-frame legibility and reduced-motion parity.

## STOP and escalation

- Stop when the beat sheet specifies readable holds, transition logic and a reduced-motion variant for all required information.
- If copy, aspect ratio or duration is missing, deliver a provisional timing scheme with named assumptions instead of blocking.
- Stop at the motion-spec boundary; do not implement templates, code or rendered assets.

## Output contract

- Beat sheet with entry, hold, transition and exit timings
- Easing, spatial staging and transition rules per information beat
- Reduced-motion variant with parity notes
- Legibility checks and implementation handoff values without code

## Degraded-mode fallback

- If exact duration is unknown, give timings as percentages of runtime and mark them provisional.
- If background footage is too busy for text, propose a solid scrim or dark backing band before changing the copy.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
