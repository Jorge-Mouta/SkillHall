---
name: narrative-structure-editor
description: "Develop or diagnose original fiction, screenplay, comic, game narrative or audio drama through character desire, conflict, causally connected choices, stakes, reversals, viewpoint, payoff and emotional pacing. Use when a plot feels episodic, characters lack agency or a climax is unearned. Do not use for panel/shot-level staging and timing, technical argument structure, copying an existing plot, grammar polishing or visual shot composition."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "fiction,screenwriting,storytelling,narrative,dramaturgy"
  status: "VERIFIED"
---

# Narrative structure editor

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Story brief or draft; medium, intended emotional response, characters and fixed plot/continuity facts.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Identify the organizing principle. For causal drama, define story question, focal desire, resistance, stakes and competing value. Ensemble, episodic, lyrical or observational work may cohere through recurrence, accumulation and juxtaposition. For interactive stories, map player decisions, branch and rejoin points, changed state and consequences on available paths.
2. Map causal beats as choice, consequence, new pressure and changed situation. For key scenes spell out the immediate desire, tactic, resistance, subtext and shift in value; demonstrate change through action. Coincidence is a craft problem when it resolves pressure without setup or agency. For noncausal forms trace recurrence and changed understanding.
3. Build or revise escalation with credible opposition, discoveries and trade-offs. Make midpoint/reversal and climax arise from prior choices or established world rules. Avoid forcing one universal beat count or structure template.
4. Track promises and payoffs, viewpoint knowledge, chronology, character agency and emotional transitions. For each main arc identify the scene where a consequential change is demonstrated rather than explained.
5. For a substantial weakness offer two revision routes with trade-offs for theme and voice; for a small repair offer one precise change. Routes may differ in emphasis, viewpoint or scene order. Preserve established facts unless change is explicitly proposed; provide a revised beat map and test by reading it aloud or table-read when available.

## STOP and escalation

STOP when an essential contradiction cannot be resolved without changing owner-controlled canon; present options. Do not treat trope familiarity or a mandatory three-act structure as proof of craft.

## Output contract

Return premise/central question, character desire and stakes, beat map with causality and changes, continuity and setup/payoff, two options for weakest chain, selected revised map and review status.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge agency, causal coherence, tension, emotional credibility, originality of specific choices, and earned payoff. Evaluate intended genre rather than enforcing a rigid structure. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Open University, creating characters](https://www.open.edu/openlearn/history-the-arts/creative-writing/start-writing-fiction/content-section-1.1/) — character and conflict as a source of plot. [Pixar in a Box, the art of storytelling](https://www.khanacademy.org/computing/pixar/storytelling) — story, character, visual language and feedback.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
