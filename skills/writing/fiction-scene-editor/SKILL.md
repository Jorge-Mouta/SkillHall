---
name: fiction-scene-editor
description: "Edit an original fiction scene for consistent point of view, subtext, moment-level desire and resistance, and pacing while preserving the author's voice. Use when the job is to revise a supplied scene at the moment level and can preserve existing POV and voice choices. Do not use for story-level plotting, character-arc redesign, genre imitation, or rewriting in another author's style."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "fiction-editing,scene-revision,point-of-view,subtext,pacing,voice-preservation"
  status: "VERIFIED"
---

# Fiction Scene Editor

Sharpen a supplied fiction scene's moment-level conflict and subtext without flattening its voice. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Original scene text
- POV, tense, and any lines or voice markers to preserve
- Scene goal and character desire or resistance
- Length target or content constraints, if any

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Mark the supplied POV and tense, the POV character's immediate desire, and the resistance in the scene; flag head-hopping, tense slips, or ambiguous pronouns without changing story facts.
2. Identify beats that alter desire, resistance, or pacing; compress or cut beats that only explain what the scene already shows, but keep repeated diction, rhythm, and line-level voice markers.
3. Rewrite within the existing POV and tense, replacing on-the-nose feeling statements with concrete action, sensory detail, or dialogue when the draft supplies enough grounding.
4. Check dialogue, attributions, blocking, objects, and time continuity so edits do not create physical or informational contradictions.
5. Tune pacing beat by beat: tighten sentences and white space where pressure should rise, allow pauses where the scene needs breath, and avoid adding new plot facts or backstory.
6. Preserve requested voice lines where possible and note any unavoidable changes; if a line must change for clarity, explain why in the editorial note.
7. Return the revised scene with a short change rationale and separate queries for unresolved story-level issues rather than restructuring the larger story.

## STOP and escalation

- Stop when the scene's POV, desire and resistance beats, subtext, pacing, and voice preservation are addressed without inventing plot facts.
- Stop if scene goal, POV, or voice constraints are missing; complete a line-level edit and flag the assumptions for confirmation.

## Output contract

- Revised scene preserving the supplied POV, tense, and voice markers
- Brief editorial note explaining changes to desire and resistance, subtext, pacing, and voice
- Queries or flags for unresolved continuity or story-level issues

## Degraded-mode fallback

- If voice notes are absent, infer voice from repeated diction and sentence rhythm, preserve representative lines, and label the inference.
- If a length target conflicts with the needed beats, keep the desire and resistance turns and flag the overage rather than cutting them silently.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
