---
name: sound-design-planner
description: "Plan original soundscapes and cue roles for scenes, including perspective, diegetic and non-diegetic layers, mix priorities, silence, and listening review. Use when a creator needs an audio plan before recording or editing; do not use for mastering, loudness delivery, or copying existing sounds."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "sound-design,audio-planning,diegetic-layers,mix-priority,listening-review"
  status: "VERIFIED"
---

# Sound Design Planner

Design an original, layer-aware sound plan that serves scene perspective and listening clarity. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- scene or sequence description with setting, action, and point of view
- creative constraints such as budget, duration, and available recording sources
- priority notes for dialogue, effects, music, or silence
- target listening context such as headphones, phone speaker, or broadcast

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Restate the scene objective, viewpoint character, and emotional beats; separate diegetic sources from non-diegetic score or designed tones.
2. Inventory real and plausible source sounds, marking each as foreground, midground, background, or excluded; flag any source requiring imitation of a recognizable existing sound.
3. Choose a perspective rule (close, subjective, or wide) and state how it changes level, filtering, and panning across the cue.
4. Assign cue roles such as establish, point, transition, tension, release, or silence, justifying each with a scene beat.
5. Set mix priorities and a provisional hierarchy for dialogue, effects, music, and silence, noting masking or clutter risks.
6. Plan a listening review in the target context with specific checkpoints for clarity, perspective stability, fatigue, and unintended comedy.
7. Record open questions and hand mastering or delivery loudness to a separate stage.

## STOP and escalation

- The scene objective and perspective are clear enough to assign cue roles and mix priorities.
- A provisional plan can proceed with gaps marked for later recording or source acquisition.
- The request moves into mastering, loudness compliance, or copying existing sounds, which are outside scope.

## Output contract

- A layer table separating diegetic and non-diegetic cues with role, priority, and perspective notes.
- A mix-priority order and explicit silence points tied to scene beats.
- A listening-review checklist using the stated target context.
- A scope note listing exclusions such as mastering and rights-cleared copying.

## Degraded-mode fallback

- If recordings are unavailable, provide a source-acquisition and synthesis sketch with provisional layer roles.
- If scene details are thin, deliver two perspective variants and flag assumptions for review.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
