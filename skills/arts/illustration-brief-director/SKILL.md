---
name: illustration-brief-director
description: "Translate an editorial topic, story, abstract idea or campaign into an original illustration concept and production brief. Use when imagery must communicate a specific meaning, avoid literal or generic stock imagery, or produce coherent alternatives for an illustrator or image-generation workflow. Do not use for responsive crop geometry alone, logo design, editing an actual image using unsupported tools or whole-project brand direction."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "illustration,editorial-art,concept-art,visual-metaphor,image-brief"
  status: "VERIFIED"
---

# Illustration brief director

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Source passage or message, audience, intended emotional response, medium, format, placement and permitted assets.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Identify the core claim, emotional tension and what must not be implied. Separate actual people/events from invented or metaphorical scenes.
2. Develop three genuinely different concept sketches grounded in the brief. Include direct or metaphorical routes where useful; substitute another substantive stance if one is forced. Specify what a viewer sees, the action, what each makes salient and what it risks implying.
3. Choose a concept and describe focal subject, meaningful gesture, setting, composition, value groups, palette roles, mark-making and excluded clichés in concrete medium-specific terms. Set negative space for text only when text is actually overlaid.
4. Specify reusable identifiers for a series, where needed, along with framing, safe features, format and accessibility/description. When format, dimensions, placement or copy zone is absent, mark working assumptions and confirm them before claiming final-size legibility. Label illustrative art when it could be mistaken for factual evidence.
5. Provide a production-ready brief or prompt and two purposeful variations; name asset provenance and permission unknowns. Review generated or drawn options against semantic clarity and craft, and give specific revisions instead of simply asking for higher quality.

## STOP and escalation

STOP if the proposed picture misrepresents a claim, portrays an invented incident as documentary evidence or imitates a specific protected work without permission. Change to original imagery or a clearly labeled metaphor.

## Output contract

Return meaning and constraints; three concept sketches; selected rationale; confirmed or assumed format and copy placement; production brief with subject, action, composition, medium, palette and exclusions; purposeful variations; asset/rights and rendering status; critique.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge conceptual relevance, meaningful visual metaphor, coherent composition, medium-specific craft and clarity at intended size; visual evidence matters more than prompt adjectives. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Getty, vocabulary for describing an artwork](https://www.getty.edu/education/k-12-learning/describe-listen-draw/vocabulary-for-describing-an-artwork/) — formal elements and their organization.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
