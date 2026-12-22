---
name: production-design-planner
description: "Translates an original screen scene or production brief into the settings, set dressing, hero props, material choices, costume relationships and scene-to-scene continuity needed for a shoot. Use when a director or producer needs a practical design breakdown that respects location, budget, schedule and continuity constraints. Do not use for overarching art direction across campaigns or media, storyboard drawing, costume construction, prop fabrication or final technical drawings."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "production-design,scene-breakdown,continuity,prop-planning,budget-constraints"
  status: "VERIFIED"
---

# Production Design Planner

Convert a scene brief into a shootable, budget-aware design and continuity plan. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Original scene or production brief with story beats and script pages
- Location, budget, schedule, crew and equipment constraints
- Character, costume and world notes plus supplied references
- Adjacent-scene continuity notes or prior design decisions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate the scene's story beat and the physical facts the audience must read: who has what, what changes, and what the next scene inherits.
2. Inventory settings, hero props, set dressing, material needs and costume relationships; tag each item as story-critical or atmosphere.
3. Test the inventory against supplied location, budget, prep time, crew and shoot-day limits; replace unaffordable or unavailable items with practical swaps.
4. Map continuity anchors across adjacent scenes: wardrobe state, hand props, set dressing changes, damage and timing of changes.
5. Choose a priority order of must-have, stretch and hold, and record assumptions when budget, location or schedule facts are missing.
6. Verify that no story-critical beat relies on an unplanned build, effect or action; flag true blockers and fabrication boundaries.
7. Hand off a design brief and continuity log that a production designer, props or wardrobe crew can execute.

## STOP and escalation

- Stop when every story-critical beat has a physical carrier and continuity conflicts are resolved or flagged.
- If budget, location or schedule facts are missing, stop at a provisional tiered plan with named assumptions.
- Stop before construction drawings, fabrication instructions, sewing patterns or cross-media art direction.

## Output contract

- Scene-level design brief linking physical elements to story beats
- Prop, material, set-dressing and costume-relationship matrix
- Continuity log with anchors across adjacent scenes
- Prioritized must-have versus stretch list and flagged blockers

## Degraded-mode fallback

- If no location facts exist, provide two budget tiers and label them provisional.
- If a hero prop is unavailable, substitute a reusable practical item and note the continuity consequence.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
