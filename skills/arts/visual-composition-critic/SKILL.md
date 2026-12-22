---
name: visual-composition-critic
description: "Critique or plan the composition of a painting, photograph, poster, illustration, page or still frame using focal hierarchy, visual weights, value grouping, depth, negative space, rhythm and readable scale. Use when the image feels flat, cluttered, unbalanced or generic and specific artistic revisions are needed. Do not use for whole-brand art direction, technical responsive cropping arithmetic, asset licensing or color-contrast compliance tests."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "composition,visual-critique,photography,painting,graphic-design"
  status: "VERIFIED"
---

# Visual composition critic

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Actual image, sketch or detailed layout description; state available evidence and intended format, audience and focal subject.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Describe what is actually visible before interpretation; use spatial positions and dominant values rather than abstract taste. If only a description is available, mark observations reported.
2. Record invariant constraints: format, mandatory marks/copy, safe areas, intended viewing size and medium. Infer a likely attention sequence as a hypothesis using relative scale, edge contrast, color, direction and isolation. Identify competing elements; do not present predicted eye movement as observed behavior.
3. Reduce the arrangement to major masses and light/dark groups. Check balance, depth cues, figure-ground separation, tangencies and the function of empty space.
4. For a narrow fault propose one decisive recomposition; for broader issues offer two materially different routes. Prioritize one to three precise moves: crop, relocate, simplify, enlarge, alter edge/value, or create a measured gap. Explain each move's effect and constraint trade-off. A single ratio, grid or overlay is insufficient evidence of quality.
5. Review an actual thumbnail, full-size view and grayscale or value sketch where available; do not treat grayscale as decisive for chromatic work. Preserve essential content and document which proposed changes still need visual testing.

## STOP and escalation

STOP on unsupported visual claims if an image or description was not supplied. Provide a provisional composition plan. Do not claim a rule or ratio guarantees beauty.

## Output contract

Return observed/PROPOSED status and intended reading; attention path and visual evidence; diagnosed masses/edges/space; one or two alternatives with concrete changes; binding constraints honored, at risk or unresolved; thumbnail/full-size review status; next revision.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge whether the chosen arrangement communicates the intended focal subject, organizes attention, supports the emotional goal and uses varied but coherent shapes. Compare actual alternative images when possible. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Getty, vocabulary for describing an artwork](https://www.getty.edu/education/k-12-learning/describe-listen-draw/vocabulary-for-describing-an-artwork/) — formal elements and their organization.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
