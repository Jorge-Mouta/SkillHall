---
name: storyboard-sequence-director
description: "Translate original scene, script or visual story into a storyboard or animatic plan with shots, visual beats, staging, camera perspective, continuity, timing, action, sound and purposeful transitions. Use when a film, animation, comic or game cutscene lacks clear visual progression or emotional pacing. Do not use for story-level arc development, reproducing a specific existing movie sequence, technical video encoding or editing without source footage."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "storyboard,cinematography,film,animation,motion"
  status: "VERIFIED"
---

# Storyboard sequence director

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Scene or approved beats, medium, runtime or panel limits, characters, geography and critical actions.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Identify the scene objective, viewpoint, emotional turn and audience knowledge. Map geography, screen direction and essential actions before selecting shots.
2. Break into beats based on information or feeling changes, not a cut after every sentence. Assign each shot or panel a narrative job and concrete composition using scale, viewpoint, movement and foreground/background relationships. Use visual contrast or motif, and transition by action, eyeline, graphic or sound match, ellipsis or beat. In comics design panel size, gutter rhythm, reading path and room for silence or impact.
3. Plan continuity: match action, eye-lines, object positions, left/right direction and spatial resets; deliberately breaking continuity may serve a stated subjective purpose with clear reorientation.
4. Allocate durations where required, accounting for actions, reading/dialogue and reaction; add sound/silence and transitions with a reason. Verify timing arithmetic in frames or seconds; record actual animatic or viewed-at-pace review separately from proposed timing.
5. Give an ordered shot list with thumbnails or descriptions and a lean alternative that removes redundant coverage. Review the storyboard at intended pace and revise before final production.

## STOP and escalation

STOP if requested scene copy would reproduce an existing protected production or if required exact timing cannot fit without an approved edit. Provide original alternatives or explicit timing trade-offs.

## Output contract

Return objective and geography; ordered shot IDs, duration/panel, composition, action, audio, transition, narrative job; continuity checks and total; optional lean version; animatic/render review status.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge visual clarity, motivated coverage, emotional flow, readable action, distinctive framing and intentional timing. Compare animatics at equal runtime if available. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Pixar in a Box, the art of storytelling](https://www.khanacademy.org/computing/pixar/storytelling) — story, character, visual language and feedback.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
