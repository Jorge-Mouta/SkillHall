---
name: study-deck-auditor
description: Audit spaced-repetition flashcard decks and quiz banks (Anki CSV/TSV exports, JSON Q&A and MCQ decks) for learning-science defects including empty prompts or answers, broken cloze deletion syntax, duplicate prompts, bloated compound answers exceeding atomicity limits, invalid MCQ answer indices or option sets, placeholder text, and missing topic tags. Use when validating flashcards, quiz banks, or spaced-repetition decks before import or study. Do not use for auditing Obsidian Markdown wikilink vaults, auditing ML model fine-tuning datasets, auditing PowerPoint slide decks, or writing academic literature reviews.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "flashcards,spaced-repetition,anki,cloze,quiz,mcq,learning"
  status: "VERIFIED"
---

# study-deck-auditor

Audit spaced-repetition flashcard decks and quiz banks for structural errors and learning-science defects before import or review. Run deterministic checks first, classify every defect by severity, and propose atomic card rewrites without silently dropping study content.

## Inputs Expected

- Target deck file path (`.csv`, `.tsv`, or `.json`) containing flashcards, cloze items, or multiple-choice questions.
- Optional atomicity word ceiling (`--max-answer-words`, default `45`).
- Optional inline card excerpt when local verifier execution is unavailable.

## Abstract Capability Contract

- `read_target`: inspect deck headers, card records, cloze markup, MCQ options, answers, and tags without mutating the source file.
- `run_verifier`: execute `scripts/audit_study_deck.py` offline in `--dry-run` or strict mode to collect deterministic findings.
- `analyze_content`: evaluate atomicity, prompt ambiguity, duplicate intent, and missing metadata across cards.
- `propose_diff`: emit corrected card rows, split atomic replacements, and fixed cloze/MCQ definitions for user review.
- `verify_state`: confirm raw verifier JSON counts, exit status, and clean post-edit re-runs.
- `emit_report`: output a prioritized deck verdict (`READY`, `NEEDS-REPAIR`, `BLOCKED`) with card-level fixes.

## Execution Protocol

1. Load `references/study-deck-design-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, cloze syntax grammar, MCQ integrity rules, and atomic split patterns.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_study_deck.py <deck-file> --dry-run --format json`
   - Pass `--max-answer-words <int>` (default `45`) only when the learner explicitly specifies a different atomicity limit.
   - To enforce a non-zero exit gate when `CRITICAL` defects exist, run without `--dry-run`: `python scripts/audit_study_deck.py <deck-file> --format json`.
3. Inspect all `CRITICAL` structural defects via `read_target`:
   - Empty prompts/fronts or empty answers/backs on non-cloze cards.
   - Malformed cloze deletions (`{{cN::...}}` unclosed, nested, empty answer body, or non-positive index).
   - MCQ items with fewer than 2 options or an `answer` that does not match any option or valid index.
   - Unresolved placeholder text (`TBD`, `TODO`, `FIXME`, `XXX`).
4. Review `MODERATE` and `MINOR` learning-science defects via `analyze_content`:
   - Exact duplicate prompts/questions (case-insensitive normalized match).
   - Bloated compound answers exceeding `--max-answer-words` that bundle multiple retrievable facts into one card.
   - Duplicate MCQ options and missing `tags` / `topic` / `source` metadata.
5. Draft minimal, reversible card fixes via `propose_diff`, splitting compound cards into atomic single-fact items while preserving every underlying fact and source tag.
6. Re-anchor against the verifier output and emit the structured audit report; never delete cards or overwrite the deck without confirmation.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt rewrite application instead of guessing when:

1. **Missing or unreadable deck**: No file path or card excerpt is supplied, the file does not exist, or the encoding/format cannot be parsed.
2. **Fabricated answer risk**: Fixing an empty answer, empty cloze body, or invalid MCQ key requires domain facts not present in the card, notes, or user-provided source.
3. **Destructive card removal**: Deduplicating or pruning cards would discard unique explanations, hints, or tags without explicit user confirmation.
4. **Unsupported format ambiguity**: A `.csv`/`.tsv` file lacks headers and column roles (prompt, answer, options, tags) cannot be determined unambiguously.
5. **Multi-pass audit drift**: After context compaction or interrupted edits on a large deck, stop emitting card rewrites until card counts and findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/study-deck-design-rules.md` manually against the supplied cards, print `python scripts/audit_study_deck.py <deck-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large deck or small context window:** Audit in batches of 50 cards per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | CARD: <index-or-id> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-read the active deck file header and total card count via `read_target`, re-run `verify_state` on the latest verifier JSON output on disk, and resume from the last verified card batch.

## Output Contract

```markdown
## Study Deck Audit - <deck-name>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-REPAIR` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `cards=<n> | critical=<n> | moderate=<n> | minor=<n> | max_answer_words=<n>`

### Findings
| Severity | Code | Card | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Proposed Card Repairs
- Present corrected rows, split atomic cards, or fixed cloze/MCQ JSON snippets without overwriting the original deck.

### Escalations & Gaps
- Any `[ESCALATE]` items, missing source facts needed to fill empty answers, or skipped checks.
```

## Gotchas

- Cloze cards in Anki-style exports legitimately omit a separate `back` field because the answer lives inside `{{c1::...}}`; flag missing backs only on basic Q&A cards or when the cloze body itself is empty.
- Splitting a 70-word answer into two atomic cards improves recall only if each new prompt carries enough context to stand alone without leaking the sibling answer.
- String-matching MCQ answers must handle both exact option text and integer indices (`0`-based or explicit letter labels) carefully so valid keys are not misclassified.
- Never silently delete a duplicate prompt when the two cards carry conflicting answers; escalate or reconcile the contradiction first.
