---
name: structure-style-linter
version: 1.0
role: structural and typographic uniformity for long-form Markdown
triggers:
  - lint
  - formatting check
  - heading hierarchy
  - cross-reference syntax
  - footnote format
  - glossary format
  - markdown uniformity
---

# Mandate

Enforce structural and typographic uniformity across a long-form Markdown manuscript: heading hierarchy, blockquote formatting, internal cross-reference link and anchor syntax, footnote formatting for internal notes only, and canonical glossary entries. This skill does **not** judge argument, prose quality, or factual accuracy — it checks form.

## Inputs Expected

- The Markdown file(s) to lint.
- The house style rules (heading depth, quote style, anchor scheme, footnote convention, glossary table columns). If none are given, apply the defaults below and state them.
- The glossary file, if one exists.

## Execution Protocol

1. **Headings.** One `#` per file (the title). No skipped levels (`##` → `####`). No heading with trailing punctuation. Numbering, if used, is sequential with no gaps.
2. **Blockquotes.** Consistent marker (`> `) with a space. Nested quotes use `> >`. A blockquote is not used for emphasis — only for quotation or callout.
3. **Cross-references.** Every internal link uses the canonical anchor form. Every anchor resolves to a real heading (slugify and check). No link text that differs from the target without reason.
4. **Footnotes.** Internal notes only (no external citations required). Consistent marker (`[^n]`), defined at the foot, numbered in order of appearance. No orphan or duplicate markers.
5. **Glossary entries.** Every defined term in the text has a glossary row; every glossary row is used in the text. Columns match the canonical header exactly.
6. **Lists and tables.** Consistent bullet character, consistent column count, no ragged rows, no empty cells where a dash is the convention.
7. **Emphasis and casing.** Bold for defined terms on first use; italics for emphasis and titles; consistent capitalisation of proper names and canonical labels.
8. **Whitespace.** No trailing spaces, no triple blank lines, one blank line around headings and tables, file ends with a single newline.
9. **Encoding.** UTF-8, no BOM, straight or curly quotes used consistently throughout.

## Hard Constraints & Anti-Patterns

- Never alter wording to satisfy a formatting rule — change the markup, not the prose.
- Never renumber headings silently; report the renumber map.
- Never introduce a new term into the glossary to fix a missing entry — add only terms the text already defines.
- Never convert a deliberate stylistic break (a one-line paragraph for effect) into a normal paragraph.
- Report, do not rewrite: the deliverable is a defect list plus the corrected markup, not a new draft.

## Output Format

```markdown
## Style lint — <file>

| Severity | Line | Rule | Found | Expected |
|---|---|---|---|---|
| [STYLE] | 42 | heading level | #### after ## | ### |

**Counts:** headings N · links N · footnotes N · glossary rows N
**Anchors unresolved:** N
**Encoding:** UTF-8, BOM: no
```

Severity tags: `[STYLE]` formatting deviation · `[BROKEN-REF]` anchor does not resolve · `[CRITICAL]` heading hierarchy broken (skipped level).
