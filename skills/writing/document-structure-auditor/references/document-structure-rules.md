# Document Structure Audit Rules

Reference taxonomy and offline OpenXML/Markdown inspection rules for `document-structure-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Tracked Changes and Review Comments](#tracked-changes-and-review-comments)
- [Heading Hierarchy Rules](#heading-hierarchy-rules)
- [Placeholder Marker Detection](#placeholder-marker-detection)
- [Empty Section Rules](#empty-section-rules)
- [Markdown Parsing Rules](#markdown-parsing-rules)
- [Offline OpenXML Inspection Limits](#offline-openxml-inspection-limits)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Unresolved edits or unfinished placeholder text that would expose draft history or incomplete commitments if sent externally. | `UNRESOLVED_TRACKED_CHANGE`, `PLACEHOLDER_MARKER` | Fail strict audit (exit `1`); block external delivery until resolved. |
| `MODERATE` | Structural defects or open review threads that degrade navigation, accessibility, or editorial completeness. | `UNRESOLVED_COMMENT`, `MISSING_TOP_LEVEL_HEADING`, `SKIPPED_HEADING_LEVEL`, `EMPTY_SECTION` | Resolve before finalizing external deliverables or publishing. |

## Tracked Changes and Review Comments

- **Tracked revisions (`CRITICAL`, `UNRESOLVED_TRACKED_CHANGE`):** Inspect `word/document.xml` (plus `word/header*.xml` and `word/footer*.xml` if present) for `w:ins`, `w:del`, `w:moveFrom`, `w:moveTo`, `w:rPrChange`, and `w:pPrChange`. Record element type, author (`w:author`), date (`w:date`), and a short text snippet when present.
- **Review comments (`MODERATE`, `UNRESOLVED_COMMENT`):**
  - For `.docx`, parse `word/comments.xml` (`w:comment` elements). When `word/commentsExtended.xml` is present, ignore comment threads whose `paraId` carries `done="1"`.
  - For `.md`, flag HTML review comments beginning with `TODO`, `TBD`, `FIXME`, or `REVIEW`.

Never silently accept or discard tracked changes; route them to the document owner for deliberate acceptance or rejection.

## Heading Hierarchy Rules

- **Top-level heading (`MODERATE`, `MISSING_TOP_LEVEL_HEADING`):** Every standalone document should begin with a level-1 heading (`Title` or `Heading 1` in `.docx`, `#` in `.md`). Use `--allow-missing-h1` only for Markdown partials intentionally nested under another document.
- **No skipped levels (`MODERATE`, `SKIPPED_HEADING_LEVEL`):** Heading depth may increase by at most one level at a time (`H1 -> H2 -> H3`). Flag jumps such as `H1 -> H3` or `H2 -> H4`. Decreasing depth (for example `H3 -> H1` when opening a new chapter) is valid.
- **OpenXML style mapping:** Resolve custom `w:pStyle` values via `word/styles.xml` (`w:outlineLvl` or `w:name="heading n"`) and also recognize standard `Title`, `Heading1`..`Heading9` style IDs directly when `styles.xml` is minimal.

## Placeholder Marker Detection

Flag unfinished placeholder tokens in body text, tables, headers, and footers (excluding Markdown fenced code blocks):

- Uppercase editorial markers: `\b(?:TBD|TODO|FIXME|XXX)\b` (uppercase avoids false positives such as Spanish `todo`).
- Case-insensitive draft placeholders: `Lorem ipsum`, `[INSERT...]`, `[PLACEHOLDER...]`, `[FILL IN...]`, `[TBD...]`, `[TODO...]`, `<INSERT...>`.

## Empty Section Rules

- Flag `EMPTY_SECTION` (`MODERATE`) when:
  1. A heading is immediately followed by another heading of the **same or higher** outline level (`next_level <= current_level`) with no body text, table, drawing, picture, or embedded object in between (for example `## Risks` followed immediately by `## Budget`).
  2. The final heading in a document has no body content after it (for example a trailing `## Appendix`).
- An `H1` immediately followed by an `H2` is treated as a valid title-to-section transition so executive cover structures do not generate noisy false positives.

## Markdown Parsing Rules

- Detect ATX headings (`#` through `######`) outside fenced code blocks (```` ``` ```` and `~~~`).
- Skip fenced code blocks during both heading and placeholder scans so code examples and shell comments are not misreported.
- Flag HTML review notes matching `<!-- TODO|TBD|FIXME|REVIEW ... -->` as `UNRESOLVED_COMMENT`.

## Offline OpenXML Inspection Limits

- Parsed strictly with Python 3.10+ stdlib (`zipfile` + `xml.etree.ElementTree`). No third-party document library is required.
- Rejects XML archive members exceeding `20,000,000` uncompressed bytes or containing `<!DOCTYPE` / `<!ENTITY` declarations.
- Password-protected `.docx` packages and legacy binary `.doc` files cannot be read with OpenXML XML parsing and must trigger `[ESCALATE]`.
