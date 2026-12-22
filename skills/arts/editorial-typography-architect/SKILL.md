---
name: editorial-typography-architect
description: "Design expressive, readable typography for books, magazines, posters, exhibit labels, digital articles and multi-page editorial systems. Use when type feels characterless, hierarchy is weak, long-form rhythm is tiring or titles and captions need a coherent typographic voice. Do not use for logo lettering alone, UI component wiring, font licensing decisions or mechanical accessibility compliance tests."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "typography,editorial,print,reading,letterforms"
  status: "VERIFIED"
---

# Editorial typography architect

Verification: Layer 1 static contract checks. Creative effectiveness is [UNVALIDATED-DRAFT] pending comparative execution and blind review. The stored oracle is one illustrative solution; other creative choices may meet the prompt's review criteria.

## Inputs

- Sample text including long/short headings, body, captions and unusual characters; intended readership, sizes, media and available typefaces.

## Capability contract

- `read_target` to examine supplied briefs, source material and existing work.
- `emit_report` to deliver the creative decisions and concrete production or revision choices.
- `verify_state` to distinguish observed artifacts from proposed work and record missing review evidence.

## Execution protocol

1. Choose the typographic attitude from the content's voice, period and audience. Explore two plausible pairings with contrasting construction, texture or rhythm; demonstrate using actual supplied copy rather than font names alone.
2. Define roles for display, deck, body, subhead, caption, metadata, card text, navigation and figures/notes as applicable. Give each a reason, type family or fallback, scale, weight, tracking and leading appropriate to the target.
3. Construct a reading sample and a dense sample with real-length text. Specify measure, baseline/spacing cadence, alignment, paragraph openings, emphasis, quotation and numeral treatment; keep hierarchy understandable without color.
4. Address long titles, narrow widths, font availability, permission status and fallback. For non-Latin or bidirectional text examine shaping and joining, direction, mixed-direction spans, script-appropriate line breaks and alignment with real sample text. Test fallback metrics because they affect wraps and hierarchy. At actual size review widows/orphans, clipping, rhythm and body legibility; vary measure by script and medium.
5. Provide a clear implementable type specimen and revisions; record whether fonts and test renders were actually available.

## STOP and escalation

STOP on a typography direction made solely of font names with no hierarchy or sample. If a desired face lacks required glyphs or clearance, offer an available fallback and label the unresolved face pending.

## Output contract

Return typographic proposition; two candidate approaches; selected role specifications; representative text layout, long-heading/dense and narrow variants; glyph/rights/fallback status; observed or pending proof.

## Degraded mode

Without access to the relevant visual, audio or textual artifact, work from supplied evidence and label the result PROPOSED. Never claim to have seen, heard or tested a rendition. For a small context window, complete one deliverable at a time and retain the brief and decisions in the output.

## Creative review

Judge distinctive voice, hierarchy, readability, expressive tension and rhythm in actual text layouts. Compare usable specimens rather than generic type preferences. Evaluate the actual artifact at its intended size or duration when available. Record what worked, a specific weakness and the next revision. For empirical promotion, use anonymized, position-swapped pairwise comparison with a human or qualified judge, alongside hard constraint checks.

## Craft reference

[Hoefler & Co., The New H&Co Type Specimen](https://www.typography.com/blog/the-new-hco-type-specimen) — evaluate sizes, measures and distinguishing letterforms through specimens. [Design Museum, A New Program for Graphic Design](https://designmuseum.org/exhibitions-and-displays/beazley-designs-of-the-year/graphics/a-new-program-for-graphic-design) — typography, Gestalt and interface as complementary practices.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
