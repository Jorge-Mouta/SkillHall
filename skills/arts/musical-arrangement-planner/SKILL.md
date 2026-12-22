---
name: musical-arrangement-planner
description: "Develop an original musical arrangement or compositional sketch from a supplied motif, melody, chord progression or creative brief, specifying form, meter, phrase development, harmonic and rhythmic choices, instrumentation, register, texture and transitions. Use when music feels repetitive, an existing original melody needs a new arrangement, or a score must serve an emotional arc. Do not use for copying a protected song, audio mastering, licensing advice or claiming playback review without audio."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "music,composition,arrangement,orchestration,musical-form"
  status: "VERIFIED"
---

# Musical arrangement planner

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Original or authorized motif/chords or open brief; tempo, meter, instrumentation, range, duration and intended use; unresolved choices clearly marked.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Define musical function, emotional trajectory and any immutable musical material. Identify key/tonal center or chosen non-tonal organizing principle, meter and phrase units where applicable.
2. Sketch two different arrangement routes with distinct structural choices in form, phrase treatment, rhythm, harmony or texture. Explain their expressive trade-offs rather than labeling dissonance or unusual meter wrong.
3. Choose a route; map sections with bars or elapsed-time windows, motif transformations, harmonic movement, density, dynamics and entrance/exit roles. Give actual musical material such as pitch names/chords/rhythmic grouping where permitted. Develop motifs with a chosen technique when useful: fragmentation, sequence, inversion, augmentation or diminution, reharmonization, rhythmic displacement, re-voicing or register transfer. Use change to serve the arc.
4. Check instrument ranges, playability, register masking, breath/bow/hand demands and duration using available specifications; mark unknown instrument/performer constraints. For vocal music, consider rests, register separation, articulation and call-and-response to protect intelligible phrases, and audition the actual overlap when possible. For looping media, specify final-to-first chord and rhythm, pickup/tail compatibility and exact bar arithmetic; audition for an audible seam.
5. Complete a reproducible arrangement sketch with notation or structured instructions. Verify arithmetic of duration separately from musical judgment; listen to an actual rendition or mark listening pending.

## STOP and escalation

STOP if the brief demands close copying of a protected melody or arrangement without permission. Offer original musical material serving the same general function. Escalate contradictions between required duration, meter, tempo and bar count.

## Output contract

Return musical premise, source and rights, two routes, chosen form and section map, motif/harmony/rhythm and instrumental role details, duration/loop and playability checks, listening status and next revision.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge musical coherence, expressive development, balance, performance feasibility and relationship to the brief. Audible arrangement review takes precedence over prose about mood. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[musictheory.net, phrases and cadences](https://www.musictheory.net/lessons/55) — an introduction to phrase completion and resolution.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
