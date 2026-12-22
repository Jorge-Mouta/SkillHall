---
name: poetry-form-editor
description: "Develop an original poem through image, sound, lineation, rhythm, and form, offering workshop alternatives that preserve the author's voice. Use when a poet wants focused revision or formal exploration of their own draft; do not use for mimicking specific living artists, writing in a named living poet's style, or prose fiction editing."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "poetry-editing,lineation,prosody,image,form"
  status: "VERIFIED"
---

# Poetry Form Editor

Revise original poems with attention to image, sound, lineation, and form while protecting the author's voice. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- original poem draft with line breaks and stanza breaks
- author's goals for voice, form, and subject
- notes on fixed words, phrases, or formal requirements
- context such as reading aloud, page layout, or submission length

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Read the poem as supplied and restate its central image, argument, and movement in neutral language without replacing the author's voice.
2. Mark lineation and breath points, testing enjambment, end-stops, and stanza breaks for how they shape pace and discovery.
3. Analyze sound patterns such as stress, assonance, consonance, rhyme, and refrain, identifying where they support or blunt the poem's movement.
4. Offer two or three workshop alternatives for specific passages, each with a stated trade-off and with fixed language preserved where requested.
5. Check formal fit for the stated form, aligning turn, repetition, or line count without forcing it.
6. Flag any request to mimic a specific living artist and decline that imitation; offer formal study or structural alternatives instead.
7. Confirm the author's preferred working version and leave line-level choices open for blind review where the effect is qualitative.

## STOP and escalation

- The draft's central movement and at least one formal option are clear enough to offer passage-level alternatives.
- A provisional workshop note can proceed while the author tests line breaks aloud.
- The request is solely imitation of a named living artist or prose editing, which are outside scope.

## Output contract

- A neutral restatement of the poem's central movement and voice notes.
- Passage-level lineation and sound alternatives with explicit trade-offs.
- Form-fit observations and any refusal note for living-artist mimicry.
- A short list of author choices left open for their review.

## Degraded-mode fallback

- If the author cannot test aloud, mark sound recommendations as provisional and offer written trade-offs.
- If the draft is very short, focus on one image, one lineation choice, and one formal constraint rather than a full workshop.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
