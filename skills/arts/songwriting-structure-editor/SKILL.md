---
name: songwriting-structure-editor
description: "Develop an original song's lyrical and musical structure, including prosody, form, repetition and contrast, hook placement, and thematic evolution, while avoiding protected lyrics. Use when a songwriter needs structural editing or rewriting of an original draft; do not use for instrumentation-only arrangement, production, or copying existing lyrics."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "songwriting,prosody,song-form,hook-development,lyric-editing"
  status: "VERIFIED"
---

# Songwriting Structure Editor

Strengthen an original song's form, prosody, hook, and thematic arc without copying protected lyrics. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- original lyrics or lyric fragments with section labels
- melody or chord sketch, or a plain description of musical feel
- target form, genre, and performance context
- constraints on theme, point of view, and words or phrases to preserve

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Label existing sections and map the current form, noting length, repetition, and where contrast is missing.
2. Check lyric prosody against the supplied or described melody: stressed syllables, vowel placement, and singability; mark lines that fight the rhythm.
3. Identify the hook's promise and payoff, then propose original options that evolve the hook rather than repeat it unchanged.
4. Plan contrast and repetition: decide what returns, what changes, and where a bridge or lift alters the thematic angle.
5. Verify originality against supplied source material and flag any phrase that risks copying a protected lyric; do not supply substitute lyrics copied from existing songs.
6. Draft line-level edits or alternate sections that preserve the writer's voice and point of view.
7. Hand off arrangement, instrumentation, and production choices to separate stages and note open questions for the writer.

## STOP and escalation

- The form map and priority edits are clear enough to draft alternate sections.
- A provisional structure can be tested with the existing melody while gaps are flagged.
- The request is limited to instrumentation, production, or copying existing lyrics, which are outside scope.

## Output contract

- A section-by-section form map with repetition and contrast notes.
- Priority line edits or alternate original sections tied to prosody and hook development.
- An originality check note flagging any phrases that need rewriting.
- A clear handoff note separating arrangement and production from this edit.

## Degraded-mode fallback

- If no melody is supplied, mark prosody as provisional and offer stress-pattern alternatives for testing.
- If the lyric is too fragmentary, map the likely form and request only the missing section information needed for a useful draft.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
