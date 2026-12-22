---
name: film-editing-critic
description: "Reviews supplied footage, storyboards or timecoded sequences for pacing, continuity, audience information and alternate edit timings, grounded only in the material actually supplied. Use when an editor or director wants evidence-based notes and timing options from a rough cut, storyboard, shot list or supplied stills. Do not use for claiming to have viewed absent footage, video encoding, color grading, sound mixing or writing a new story."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "edit-review,pacing,continuity,storyboard-review,audience-information"
  status: "VERIFIED"
---

# Film Editing Critic

Give evidence-bounded edit notes and alternate timings from only the supplied sequence material. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Supplied footage link, storyboard panels, stills, shot list, transcript or audio inventory
- Timecodes, durations or panel order and the intended story or audience information
- Target runtime or pacing intent and any edit constraints
- Known continuity requirements from adjacent scenes, if supplied

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory exactly what is supplied, whether footage, storyboard panels, stills, shot list, transcript or audio, and state what cannot be judged.
2. Map the supplied sequence into story beats and audience-information reveals with timecodes or panel numbers.
3. Check continuity evidence available in the supplied material: screen direction, prop and costume state, repeated coverage; label uncertain items unverifiable.
4. Evaluate pacing from supplied durations or panel count and identify where repeated or missing information slows or confuses the sequence.
5. Propose at least two alternate edit timings as concrete trims, holds or reorders, and note ripple effects on reveals.
6. Separate observation from inference, flag unseen gaps, and hand off video encoding, grading or sound work outside this review.

## STOP and escalation

- Stop when supplied material supports a provisional review with clear evidence, alternative timings and explicit unverifiable gaps.
- If only a shot list or stills are supplied, stop at a conditional review instead of claiming to have watched the sequence.
- Stop before encoding, rendering or requesting new footage.

## Output contract

- Evidence inventory stating what was supplied and what remains unseen
- Pacing and audience-information notes tied to timecodes or panels
- Two alternate edit-timing options with ripple effects
- Continuity findings and explicit unverifiable items

## Degraded-mode fallback

- If timecodes are absent, use panel numbers and relative order, and label timing proposals approximate.
- If footage is missing, review the storyboard or shot list and list the missing visual facts needed for a full pass.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
