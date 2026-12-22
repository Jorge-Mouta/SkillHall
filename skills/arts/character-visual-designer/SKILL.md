---
name: character-visual-designer
description: "Design original visually recognizable characters for comics, games, animation, illustration and mascots using narrative function, silhouette, shape language, gesture, costume and consistency sheets. Use when characters look interchangeable, need a production-ready visual identity, or must remain recognizable between poses and scenes. Do not use for copying existing characters, casting real people, logo-only drafting or plotting character arcs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "character-design,concept-art,silhouette,animation,comics"
  status: "VERIFIED"
---

# Character visual designer

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Role, personality, world/period, audience, proportions, production medium and physical/gameplay constraints.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Identify narrative function, physical behavior and a meaningful contradiction when supported by the brief; otherwise define a clear action tendency. Derive visible cues without assigning moral worth to body type or cultural identity.
2. Explore three silhouettes with genuinely different proportions, mass distribution and gesture. Evaluate at the smallest intended presentation size, such as a 32 px sprite, thumbnail panel or distant crowd view. Record what disappears. Choose a dominant shape vocabulary and a contrasting shape serving character function.
3. Define a repeatable design: relative proportions, face/hair geometry, clothing layers and construction, palette roles, signature object, materials and movement. Select cues that hold up across views instead of relying on tiny details.
4. Produce reference-sheet specifications for front, side, back, expression and action pose; identify invariant features versus permissible changes, and address collision/animation/physical limits relevant to medium.
5. Compare silhouettes with the cast and inspirations to identify similarities to avoid. Change recognizable similarities in construction, gesture and costume; do not claim consistency until actual sheets have been reviewed.

## STOP and escalation

STOP when asked to reproduce a recognizable protected character or disguise it with a minor color change. Offer original visual cues based on general narrative function. If no image exists, mark sheet checks pending.

## Output contract

Return character purpose, observable trait cues; three silhouette variants and chosen rationale; invariant construction, palette and allowed variation; reference-sheet poses, binding sprite/rig/collision/palette and animation limits as applicable, unresolved constraints; originality and review status.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge recognizability at thumbnail size, distinction within the cast, expressive acting, world fit and consistency across poses. Avoid reducing personality to stereotype. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Pixar in a Box, the art of storytelling](https://www.khanacademy.org/computing/pixar/storytelling) — story, character, visual language and feedback.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
