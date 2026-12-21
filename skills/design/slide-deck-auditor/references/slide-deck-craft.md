# Slide Deck Craft & Audit Rules

Reference taxonomy, numeric thresholds, and format-specific parsing notes for `slide-deck-auditor`. Every rule optimizes live-audience scannability, back-row legibility, and zero unfinished artifacts.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Quantitative Slide Budgets](#quantitative-slide-budgets)
- [Typography and Legibility Rules](#typography-and-legibility-rules)
- [Placeholder Detection Patterns](#placeholder-detection-patterns)
- [Format-Specific Parsing Notes](#format-specific-parsing-notes)
- [Remediation Patterns](#remediation-patterns)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Unfinished, unreadable, or broken content that must block deck delivery. | `PLACEHOLDER_TEXT`, `WALL_OF_TEXT` (`> 150` words), `INVALID_DECK_ARCHIVE`, `INVALID_SLIDE_XML` | Block `READY` verdict; exit code `1` outside `--dry-run`. |
| `MODERATE` | Readability, density, or hierarchy defects that weaken comprehension during presentation. | `WALL_OF_TEXT` (`81–150` words), `TOO_MANY_BULLETS` (`> 6`), `TINY_FONT_SIZE` (`< 14pt` / `< 14px`), `MISSING_SLIDE_TITLE` | Revise before final rehearsal; keep visible in remediation plan. |
| `MINOR` | Low-impact polish or manual-verification cues. | Informational notes (for example, image-only slides needing visual check) | Batch during final deck polish. |

Never escalate harmless footer dates or slide numbers into `CRITICAL` findings. Escalate only unfinished placeholders, broken archives, extreme density, or unreadable content.

## Quantitative Slide Budgets

| Metric | Default Limit | Escalation Limit | Rationale |
| :--- | :--- | :--- | :--- |
| Words per slide | `<= 80` words (`MODERATE` if exceeded) | `> 150` words (`CRITICAL`) | Audiences cannot read dense prose while listening to a speaker. |
| Bullets per slide | `<= 6` bullets (`MODERATE` if exceeded) | Split across slides when `> 6` | Keeps working memory load manageable and preserves whitespace. |
| Minimum body font | `>= 14pt` (`.pptx`) / `>= 14px` (HTML/MD) | `MODERATE` below threshold | Ensures back-row projector and video-call screen-share legibility. |
| Slide title | `1` explicit heading per slide | `MODERATE` when missing | Gives late readers and skimmers an instant takeaway anchor. |

Configurable flags in `scripts/audit_slide_deck.py`: `--max-words`, `--critical-words`, `--max-bullets`, and `--min-font-pt`.

## Typography and Legibility Rules

- **PowerPoint OOXML units:** `a:rPr/@sz`, `a:defRPr/@sz`, and `a:endParaRPr/@sz` store font size in **hundredths of a point**:
  - `1000` = `10pt` (too small for body text)
  - `1200` = `12pt` (too small for body text)
  - `1400` = `14pt` (minimum acceptable body threshold)
  - `1800`–`2400` = `18pt–24pt` (recommended body / bullet range)
  - `2800`–`4400` = `28pt–44pt` (recommended slide titles)
- **HTML / Marp / Reveal units:** Inspect inline `style="font-size: ..."` and `<style>` blocks for `px` and `pt` values below the threshold (`14px` or `14pt`). Ignore tiny values used exclusively inside footer or page-number selectors when manually reviewing.
- **Inherited styles:** Slides that omit explicit `sz` inherit from `ppt/slideLayouts/` and `ppt/slideMasters/`. Flag that limitation under Escalations & Gaps when a deck uses custom compact masters.

## Placeholder Detection Patterns

Flag case-insensitively on visible slide text (`CRITICAL`):

- `Click to add` (covers `Click to add title`, `Click to add text`, `Click to add subtitle`)
- `Lorem ipsum`
- Standalone `\bTBD\b`
- Standalone `\bTODO\b`

Do not ignore placeholders on draft cover slides—unfinished templates shipped to clients or conferences are the single most common deck defect.

## Format-Specific Parsing Notes

### PowerPoint (`.pptx`)
- A `.pptx` file is a standard ZIP archive containing `ppt/slides/slide1.xml`, `slide2.xml`, etc.
- Sort slides numerically by the trailing integer in `slide<N>.xml` (not lexicographically, where `slide10.xml` would precede `slide2.xml`).
- Title detection checks `p:ph/@type` values `title` and `ctrTitle` with non-empty text.
- Exclude metadata placeholders (`ftr`, `dt`, `sldNum`, `hdr`) from body word count, bullet count, and font-size checks.
- Bullet counting detects paragraphs (`a:p`) with explicit `a:buChar`/`a:buAutoNum`, or non-empty paragraphs inside body/content placeholders that do not specify `a:buNone`.

### Marp / Markdown (`.md`, `.markdown`)
- Strip leading YAML frontmatter (`--- ... ---`) before splitting slides.
- Split slides on standalone `---` lines.
- Strip HTML comments (`<!-- ... -->`) so presenter notes and directives do not inflate visible word counts.
- Detect titles via ATX headings (`#`, `##`, `###`).
- Count bullets from unordered (`-`, `*`, `+`) and ordered (`1.`, `1)`) list lines.

### Reveal / HTML (`.html`, `.htm`)
- Extract leaf `<section>` elements (handling vertical nested slide stacks).
- Exclude `<script>`, `<style>`, and `<aside class="notes">` from visible text counts.
- Detect titles via `<h1>`, `<h2>`, or `<h3>` and bullets via `<li>` elements.

## Remediation Patterns

1. **Split a wall-of-text slide:** Turn a 180-word paragraph into one takeaway slide (`<= 40` words + visual) and move background narrative into speaker notes.
2. **Convert passive topic labels to action titles:** Replace `"Q3 Metrics"` with `"Q3 latency dropped 38% after query indexing"`.
3. **Cut bloated bullet lists:** Group 9 bullets into 3 concise themes of 1–2 lines each, or split into two progressive slides (`Part 1` / `Part 2`).
4. **Fix tiny tables and footnotes:** Move dense 10pt appendix tables to a handout or reference slide clearly labeled as backup material; keep main-deck text `>= 14pt`.
5. **Clear all placeholders before sharing:** Search and resolve every `TBD`, `TODO`, `Lorem ipsum`, and `Click to add` string, then re-run `scripts/audit_slide_deck.py <target> --format json`.
