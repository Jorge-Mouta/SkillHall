---
name: creative-concept-ideator
description: "Generate and develop original alternative concepts under a real creative brief for an artwork, campaign, story, experience, game or performance. Use when early ideas converge on clichés, the brief is abstract, or different creative mechanisms need to be explored before selecting one. Do not use for translating a chosen idea into a multi-surface visual identity, choosing a fixed brand's CSS tokens, technical philosophical claims, quantitative brainstorming scores or polishing a completed work."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "ideation,creative-thinking,concepts,originality,creative-brief"
  status: "VERIFIED"
---

# Creative concept ideator

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Creative brief, intended audience, purpose, medium and constraints.
- Existing ideas and examples of unwanted clichés when available.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Restate the underlying tension, intended response and non-negotiable constraints. Choose two independent creative dimensions relevant to the brief, such as narrative viewpoint and interaction mechanic.
2. Diverge into at least four concepts whose mechanisms differ. State what the audience does, notices or experiences that produces the effect, and one concrete moment or prototype for each. Explore a spread of cost and risk; replace concepts that share the same mechanism.
3. Identify nearest familiar tropes and what actually differentiates each concept. Read constraints against each proposal and discard or repair those that break them. Avoid invented claims of novelty.
4. Compare viable concepts by brief fit, distinctness of mechanism, medium feasibility, audience legibility and creative risk. State trade-offs in words, not invented precision scores.
5. Develop the strongest one into a short execution sketch, including the first tangible deliverable and one alternative direction if it fails review.

## STOP and escalation

STOP if all ideas merely change the title, color or surface vocabulary while keeping the same underlying idea. Revise the concept set. Ask for the missing medium or decision only when it prevents productive sketches.

## Output contract

Return brief tension and constraints; four distinct concepts with example, mechanism and trope risk; viable comparison; selected concept and rationale; execution sketch, feasibility unknowns and next test.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge the breadth of mechanisms, subject specificity, feasibility, audience response and the surprising-but-legible quality of the strongest concept. Distinguish originality of proposal from proof of historical novelty. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Getty, vocabulary for describing an artwork](https://www.getty.edu/education/k-12-learning/describe-listen-draw/vocabulary-for-describing-an-artwork/) — formal elements and their organization.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
