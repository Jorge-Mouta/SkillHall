---
name: responsive-illustration-director
description: Direct foreground editorial illustrations that preserve a subject and meaningful action while adapting composition to multiple responsive aspect ratios. Specify silhouette cues, independent wide and compact framing, crop and omission, theme inks, protected text and controls, minimum rendered feature dimensions, no-art fallbacks and evidence from actual renders. Use when an illustration loses its story at a breakpoint, shrinks into illegibility, or competes with the content it supports. Do not use for logo-only requests, interface watermarks, generic styling, browser automation, or brand naming.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "illustration,art-direction,composition,responsive,silhouette"
  status: "VERIFIED"
---

# Responsive illustration director

Status: `[UNVALIDATED-DRAFT]` pending controlled model baseline and Gate 7.
Static contract verification is independent of model effectiveness.

## Inputs

- Product action to support and intended subject/action, if specified.
- Target frame dimensions in CSS pixels, insets and protected text/control
  rectangles in the same coordinate system.
- Required silhouette cues and minimum rendered feature dimensions, where
  supplied, plus asset, theme, rights and performance constraints.
- Current artwork, screenshot dimensions, theme and available review evidence.

## Capability contract

- `read_target` to inspect constraints, artwork and current captures.
- `check_ref` to establish source, rights and any design-system constraints.
- `write_artifact` to produce the illustration brief and framing plan.
- `run_verifier` to check geometry using the supplied script.
- `verify_state` to compare proposed framing against actual capture evidence.
- `emit_report` to deliver the brief, findings and next review action.

## Protocol

1. Attach the scene to one product action. Specify a subject, what it is doing,
   the silhouette features by which it will be recognized, and the directional
   relationship to the primary content or control.
2. Compose a wide scene with economical foreground masses, a clear focal point
   and deliberate negative space. Give palette colors roles in each supported
   theme. Reuse the visual identity system and keep semantic status ink distinct.
3. Recompose compact portrait or square artwork independently when scaling or
   cropping loses essentials. Retain the subject, its action and the required
   features. Name optional details that can be omitted and any intentional crop.
   Keep the required feature bounding boxes in each frame.
4. Reserve space before asset availability. Define the fallback for layouts
   too small to preserve both illustration and usable content. Decorative art
   should be excluded from focus and the accessibility tree. If it communicates
   necessary information, provide an equivalent textual description or control.
5. Check every frame using local rectangles, including the rendered bounds
   of the artwork, its required features and protected text/controls. Distinguish
   proposed dimensions from measured dimensions. For a scaled artwork,
   multiply a feature's source dimensions by the actual scale on each axis.
   Include the minimum supplied dimensions and any unknown thresholds.
6. Review actual-size renders across frames and themes when available. Ask
   whether the subject and action can be recognized, whether the artwork
   competes with the primary action, and whether required features remain clear.
   Record the observed result and frame. Geometry passing leaves visual review
   pending unless captures were inspected. Record provenance and usage rights.

## STOP and escalation

- STOP approving any composition whose required feature is clipped, falls
  below its supplied minimum, or whose art bounds intersect protected rectangles.
  Supply the failing frame and actual geometry and propose a replacement layout
  or no-art fallback. That replacement brief may proceed.
- ESCALATE if required content or asset rights are unknown and needed for
  delivery. Record the missing information and provisional plan.
- If frame dimensions, minimum features or renders are unavailable, mark
  the corresponding evidence `[UNCERTAIN]` and request the missing evidence.
  Do not report a measured or accepted layout based on a proposed brief alone.

## Output contract

- **Story:** product action, subject/action, essential silhouette cues and
  directional relationship to controls.
- **Ink and provenance:** palette roles by theme, asset/source/rights.
- **Compositions:** frame dimensions, artwork bounds, feature bounds and minima,
  protected rectangles, intended crops, retained subject/action and omissions,
  geometry status and whether proposed or measured.
- **Fallback and semantics:** no-art threshold, content reservation, accessible
  equivalent or decorative treatment.
- **Evidence and decisions:** captures/themes, geometry verification results,
  visual review observations or explicit pending status, unknowns, STOP reasons
  and next step.

## Geometry verifier and degraded mode

`scripts/check_illustration_geometry.py` accepts a JSON document with a
`frames` array. Each frame has a unique name, size [width, height], art rectangle
[x, y, width, height], protected rectangles, and required features with name,
rect and minimum [width, height]. Coordinates are frame-local CSS pixels;
rectangle contact at an edge is allowed. The checker reads the document without
modification and reports violations with exit code 1. It checks geometry only.

Run with `--input` and the JSON path; `--dry-run` explicitly requests read-only
operation. Without a verifier use rectangle comparisons and mark unexecuted
checks `[UNVERIFIED-LOCAL-RUN]`. Without captures provide proposed bounds and
instructions for actual-size review with evidence marked pending.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/geometry-cases.json`
