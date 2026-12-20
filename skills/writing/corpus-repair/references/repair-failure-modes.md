# Corpus Repair Failure Modes & Invariants

## 1. Multi-Word Stray / Contamination Phrases
- **Failure trace:** Replacing single identifiers leaves multi-word fictional, legacy, or cross-project phrases intact across prose (including phrases split across a line wrap).
- **Rule:** Match every entry in the banned-phrase list with case-insensitive, whitespace-normalized regexes (`\s+` between words) across full paragraph text, not only single lines.

## 2. Template Placeholders Missed by Naive Regex
- **Failure trace:** Checking only `TODO` or `{{...}}` misses underscore runs (`___`), snake-case template tokens (`_insert_here_`, `SECTION_TBD`, `PLACEHOLDER_TEXT`), bracket stubs (`[INSERT ...]`, `[TBD]`, `[[...]]`), and angle tokens (`<FILL_IN>`).
- **Rule:** Combine multi-family placeholder detectors while excluding valid Markdown horizontal rules (`---`) and short inline italic emphasis.

## 3. Temp-Extraction Wipe / Silent Deletion
- **Failure trace:** Writing transformed output via a partial temp extraction overwrites a full directory or truncates chapters silently.
- **Rule:** Never declare a repair complete until deterministic before/after verification proves:
  1. Zero baseline files disappeared without an explicit deletion manifest.
  2. Zero H1/H2 headings disappeared silently.
  3. No file shrank by more than the allowed threshold (`--max-shrink-pct`, default `5%`) without explicit approval.
