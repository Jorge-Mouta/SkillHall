---
name: slide-deck-auditor
description: Audit PowerPoint (.pptx) decks and Marp/Reveal Markdown or HTML slide decks offline for wall-of-text density, tiny unreadable fonts (< 14pt / < 14px), missing slide titles, unfinished placeholder text (Click to add title, Lorem ipsum, TBD, TODO), and bloated bullet counts (> 6 bullets/slide). Use when reviewing presentation decks, conference talks, executive briefings, or slide templates before delivery or publication. Do not use for auditing Word .docx legal redlines, evaluating Excel spreadsheet formulas, designing web app CSS navigation bars, or auditing WCAG contrast on live web apps.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "presentations,pptx,slides,readability,typography,audit"
  status: "VERIFIED"
---

# slide-deck-auditor

Audit `.pptx`, Marp/Markdown, and Reveal/HTML slide decks deterministically and offline so every slide stays scannable, titled, legible from the back row, and free of placeholder text. Use the bundled Python 3.10+ stdlib verifier first—no external libraries required.

## Inputs Expected

- Target slide deck file (`.pptx`, `.md`, `.markdown`, `.html`, `.htm`) or directory path (`<target>`).
- Optional thresholds: `--max-words` (default `80`), `--critical-words` (default `150`), `--max-bullets` (default `6`), and `--min-font-pt` (default `14`).
- Optional slide outline or exported slide text when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate supported slide deck files under a target directory without mutating files.
- `read_target`: inspect `.pptx` slide XML archives (`ppt/slides/slide*.xml`), Markdown slides, or HTML `<section>` blocks read-only.
- `run_verifier`: execute `scripts/audit_slide_deck.py` in `--dry-run` or strict mode to collect deterministic findings.
- `verify_state`: confirm slide numbers, extracted word/bullet counts, raw verifier JSON output, and font sizes directly from source files.
- `propose_diff`: recommend concise title, split-slide, font-bump, and placeholder-replacement edits without silently overwriting binary decks.
- `emit_report`: output a prioritized readability verdict (`READY`, `NEEDS-REVISION`, `BLOCKED`) with slide-by-slide remediation actions.

## Execution Protocol

1. Load `references/slide-deck-craft.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, word and bullet budgets, font legibility thresholds, and OOXML/Markdown parsing caveats.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_slide_deck.py <target> --dry-run --format json`
   - Override defaults only when audience format requires it: `--max-words <int>`, `--critical-words <int>`, `--max-bullets <int>`, `--min-font-pt <int>`.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release review, re-run without `--dry-run`: `python scripts/audit_slide_deck.py <target> --format json`.
3. Confirm slide-level `CRITICAL` blockers first via `verify_state`:
   - Placeholder text (`Click to add`, `Lorem ipsum`, `TBD`, `TODO`) indicates an unfinished deck and always blocks `READY`.
   - Extreme wall-of-text slides exceeding `--critical-words` (default `150`) should be split into focused slides or moved into speaker notes.
4. Review `MODERATE` readability issues:
   - Slides exceeding `--max-words` (default `80`) or `--max-bullets` (default `6`): tighten phrasing or split across two slides.
   - Tiny font sizes (`a:rPr sz < 1400` in OOXML hundredths of a point, or `< 14px` / `< 14pt` in HTML/Markdown inline styles): bump body text to at least `14pt`–`18pt` (`24pt+` for titles).
   - Missing slide titles: add an explicit action or topic heading on every content slide.
5. Propose minimal, concrete fixes via `propose_diff`—draft replacement titles, split plans, or tightened bullets—and re-run `audit_slide_deck.py` after edits are applied.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt edits or pass verdicts instead of guessing when:

1. **Missing or unsupported target**: No deck path or slide content is provided, the path does not exist, or the file type is unsupported (such as `.docx`, `.xlsx`, or image-only PDFs without extracted text).
2. **Corrupted or unreadable deck archive**: A `.pptx` fails ZIP or XML parsing (`INVALID_DECK_ARCHIVE` / `INVALID_SLIDE_XML`), leaving slide contents unverified.
3. **Binary rewrite requested without backup**: Never silently overwrite an original `.pptx` file in place; emit recommendations or write only to a user-approved copy.
4. **Domain mismatch**: Refuse to treat live web CSS navigation bars, spreadsheet formulas, or legal Word redlines as slide decks—redirect to the appropriate audit flow.
5. **Context loss during multi-deck review**: After compaction or lost session state, stop before issuing final sign-off until slide counts and verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/slide-deck-craft.md` manually against supplied slide text or XML excerpts, print `python scripts/audit_slide_deck.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large deck or small context window:** Audit slides in batches of 5–10 and emit compact plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | SLIDE: <file>#<n> | EVIDENCE: <detail>`
- **Post-compaction re-anchoring:** After compaction during a multi-deck or multi-pass audit, re-anchor via `read_target` on the target path and re-run `verify_state` on the latest verifier JSON output before finalizing verdicts or proposing further splits.

## Output Contract

```markdown
## Slide Deck Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `decks=<n> | slides=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Deck & Slide | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Slide-by-Slide Remediation Plan
1. **Blockers first**: remove placeholder text, fix invalid XML/archives, and split `> 150`-word walls of text.
2. **Readability pass**: trim slides to `<= 80` words and `<= 6` bullets, moving supporting detail to speaker notes.
3. **Typography & titles**: raise sub-`14pt` body text and add clear action headings on untitled slides.

### Escalations & Gaps
- Any `[ESCALATE]` items, image-embedded text not inspectable via XML, or inherited master theme styles.
```

## Gotchas

- OOXML stores font sizes in hundredths of a point: `sz="1200"` means `12pt`, not `1200pt`. Missing `sz` attributes inherit from the slide layout or master theme.
- Text baked inside raster images (PNG/JPEG screenshots) is invisible to XML parsing; flag visual-only slides for manual inspection.
- Footers, dates, and slide-number placeholders (`ftr`, `dt`, `sldNum`, `hdr`) often use small text intentionally; exclude them from body font-size and word-count penalties.
- In Marp Markdown decks, the leading YAML frontmatter (`--- ... ---`) is metadata, not an empty untitled first slide.
