---
name: comic-page-designer
description: "Design sequential comic page layout, including panel shapes, gutters, reading path, balloon placement, and visual pacing. Use when a comics creator needs a page thumbnail or layout plan from an existing script; do not use for rewriting plot or dialogue, or for film shot timing and storyboards."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "comic-layout,sequential-art,panel-pacing,balloon-placement,reading-path"
  status: "VERIFIED"
---

# Comic Page Designer

Turn an existing comic script into a readable page layout with clear reading path, balloon placement, and visual pacing. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- page script or beat list with panel content and dialogue
- page dimensions and print or screen format
- character blocking or visual references already supplied
- constraints such as panel count, reveal timing, or reading direction

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate the page's story beat and intended final reveal or turn; do not add or rewrite plot or dialogue.
2. Choose a reading path suited to the page format and reading direction, and sketch panel order with gutters that separate time, space, or emphasis.
3. Assign panel sizes and shapes to pacing: larger panels for held moments or reveals, smaller panels for quick action, and variant gutters only where meaningful.
4. Place balloons after art blocking: keep tails toward speakers, avoid crossing faces or key action, and group reading order top-to-bottom and left-to-right unless the format specifies otherwise.
5. Check visual pacing across the page: confirm no panel crowds the turn, no balloon hides the focal point, and the eye lands on the intended reveal.
6. Flag any script ambiguity that requires the writer's decision rather than silently rewriting it.
7. Deliver a thumbnail or layout plan with balloon placement notes and open questions.

## STOP and escalation

- Panel content and the page's final beat are clear enough to place panels and balloons provisionally.
- A rough layout can proceed while script ambiguities are flagged for the writer.
- The request asks for plot rewriting, new dialogue, or film shot timing, which are outside scope.

## Output contract

- A panel-by-panel layout with relative sizes, gutter notes, and reading path.
- Balloon placement notes with speaker tails and avoidance instructions.
- Pacing notes tied to the page's final beat or reveal.
- A list of script ambiguities for the writer.

## Degraded-mode fallback

- If script details are missing, deliver a provisional panel map with the missing beats marked.
- If the format is unknown, give one vertical-scroll and one print-page layout variant and flag the assumption.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
