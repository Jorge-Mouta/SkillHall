---
name: project-art-director
description: "Develop a distinctive artistic direction for a product, publication, exhibition, brand experience or visual campaign. Use when work feels generic, a visual identity is confined to a hero image, or multiple surfaces need a coherent artistic language expressed through content, composition, materials, type and imagery. Do not use for generating the underlying campaign idea before visual treatment is chosen, implementing CSS, logo-only drafting, accessibility audits or single-image composition feedback."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "art-direction,visual-identity,creative-strategy,artistic-character,editorial"
  status: "VERIFIED"
---

# Project art director

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Audience, purpose, existing artifacts and immutable functional/content constraints.
- Owner feedback, references or dislikes, if available. Identify unknown preferences.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Extract a central artistic proposition from the subject, audience and emotional tension. Describe what a visitor should feel and understand; distinguish the subject from visual clichés in its category.
2. Develop three genuinely different directions using different visual organizing principles, image-making approaches and typography. For each, provide a concrete sample artifact concept and a trade-off. Remove the color and main image mentally: if the alternatives become indistinguishable, vary the organizing principle, making process or type behavior.
3. Select the strongest direction against the brief or identify the decision the owner needs to make. Derive a reusable visual vocabulary: shapes, mark-making, scale, rhythm, color roles, typography roles and recurring imagery. Name two things to exclude.
4. Translate the vocabulary to at least three representative non-hero surfaces with different jobs. For each state its primary job, first and second points of attention, composition, type behavior, image or crop treatment and binding content constraints. For a website include a dense functional view, detail or reading view and navigational/card surface, with interaction states. For print, film or spaces choose surfaces and states suited to the medium.
5. Commission or sketch example assets with provenance/rights status. Use art where it communicates; leave room for data and text. When the means exist, create actual-size samples of representative surfaces and compare them to the current work. Review these before commissioning production-wide implementation. When rendering is unavailable, supply clearly proposed specimens and mark visual review pending.
6. Critique the samples without the main illustration: can the same project still be recognized? Check whether the identity persists across light/dark or print/digital conditions where applicable. Revise actual visual choices after feedback; successful technical checks are separate from creative approval.

## STOP and escalation

STOP if a direction is claimed sitewide from a single hero image or a mood board alone. Request representative samples or supply proposed treatments. Do not adopt a recognizable third-party identity without permission. Escalate only if a decision changes the project's substance or needs owner selection.

## Output contract

Return proposition; three distinct routes with trade-offs; selected rationale and assumptions; visual vocabulary plus exclusions; surface-by-surface examples; preservation constraints; asset plan, samples/evidence, creative critique and next revision.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge subject specificity, visual distinction, coherence across samples, utility of art, and preservation of the actual function. A palette-only or hero-only change fails the breadth criterion. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Getty, vocabulary for describing an artwork](https://www.getty.edu/education/k-12-learning/describe-listen-draw/vocabulary-for-describing-an-artwork/) — formal elements and their organization.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
