---
name: color-palette-designer
description: "Develops expressive original art palettes with value hierarchy, warm/cool tension, saturation steps, focal roles and context-specific proofing. Use when a painter, illustrator, textile or environment needs a palette tied to viewing and reproduction conditions. Do not use for UI color tokens, WCAG contrast systems, brand identity or color grading."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "color-palette,value-hierarchy,warm-cool,saturation,proofing"
  status: "VERIFIED"
---

# Color Palette Designer

Build and proof an expressive art palette with clear focal and value roles. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Artwork subject, emotional target and medium or format constraints
- Viewing conditions and reproduction limits such as daylight, warm lamp, screen, print or ink count
- Required focal subject and any supplied color references
- Known proofing constraints or unavailable proof conditions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Define art context, medium, viewing conditions, reproduction limits and emotional target; distinguish from UI or accessibility token work.
2. Build value hierarchy first: focal, support, neutral and dark/light anchors, tested in grayscale.
3. Assign warm/cool tensions and saturation steps, reserving maximum saturation for focal roles.
4. Name palette roles and rough swatches, limiting count to medium or format constraints.
5. Check focal separation under stated viewing conditions and simulate ink, print or low-saturation limits.
6. Proof in context as applicable and adjust; avoid universal color-accuracy claims.
7. Deliver palette with roles, proof notes and unresolved medium constraints.

## STOP and escalation

- Stop if the task is a UI token or accessibility contrast system or asks for WCAG certification; route to a design-system accessibility specialist and only offer art palette work if relevant.
- Stop and mark provisional when medium, viewing light or proof conditions are unknown.
- Stop if asked to guarantee print or screen fidelity without profiles or physical proofs; state the limitation and request proof.

## Output contract

- Palette table with role, value, warm/cool and saturation note for each swatch.
- Grayscale value hierarchy check and focal-separation rationale.
- Context proof plan with observed adjustments or provisional flags.
- Scope note separating art palette from UI or accessibility tokens.

## Degraded-mode fallback

- If proof conditions are unavailable, supply provisional daylight and warm-lamp variants and label them.
- If medium is unknown, return a role-based palette plus constraints to resolve before finalizing.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
