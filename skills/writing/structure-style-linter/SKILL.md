---
name: structure-style-linter
description: Enforce structural and typographic uniformity across a long-form Markdown manuscript, checking heading hierarchy, blockquote formatting, cross-reference syntax, footnote format, and glossary entries. Use when linting, formatting, or checking Markdown uniformity. Do not use for argument auditing, prose quality judgment, factual accuracy, or citation verification.
license: MIT
metadata:
  version: "1.0.1"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "lint,markdown,structure,formatting,headings,cross-references"
  status: "VERIFIED"
---

# structure-style-linter

Enforce structural and typographic uniformity across a long-form Markdown
manuscript: heading hierarchy, blockquote formatting, internal cross-reference
link and anchor syntax, footnote formatting for internal notes only, and
canonical glossary entries. Does not judge argument, prose quality, or factual
accuracy; checks form only.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- The manuscript Markdown file(s) to lint.
- Optional canonical style guide or glossary.

## Abstract Capability Contract

- `read_target`: read the manuscript files.
- `search_corpus`: locate headings, cross-references, footnotes, glossary entries.
- `propose_diff`: deliver the lint report and fixes.
- `emit_report`: output the uniformity findings.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **No manuscript**: The input is empty or not Markdown.
2. **Ambiguous style guide**: The canonical style is unspecified and cannot be inferred.
3. **Mixed formats**: The manuscript mixes incompatible markup that cannot be normalized.

## Execution Protocol

1. Check heading hierarchy (no skipped levels).
2. Verify blockquote formatting.
3. Validate internal cross-reference syntax and anchors.
4. Check footnote formatting (internal notes only).
5. Validate glossary entry format.

## Output Contract

Use exactly these three headings, in order:

1. `## Lint Findings` with one bullet per category (Headings, Blockquotes, Cross-refs, Footnotes, Glossary).
2. `## Suggested Fixes`.
3. `## Summary Counts` (errors, warnings).

When a style guide is missing, add `Style mode: [DEFAULT-STYLE]` under `## Lint Findings` and still lint.

## Degraded-Mode Fallbacks

- If no style guide is provided, apply default Markdown conventions and tag `[DEFAULT-STYLE]`.
- If the manuscript is too large, lint per-chapter and tag `[PARTIAL-LINT]`.
- If the checker is unavailable, audit manually and tag `[UNVERIFIED-LOCAL-RUN]`.
