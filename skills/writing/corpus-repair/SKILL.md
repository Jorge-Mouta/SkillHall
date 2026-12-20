---
name: corpus-repair
description: Use this skill to repair damaged or contaminated technical manuscripts by detecting stray single- or multi-word identifiers, restoring canonical terms against a reference corpus, catching template placeholders missed by naive regexes (including underscore runs and bracket tokens), and proving zero silent deletions after edits or extractions. Trigger when cleaning corrupted drafts, restoring terms from a backup/reference, or auditing a temp-extraction pass. Do not use for stylistic prose polishing, ordering chapters, or growing concepts from notes.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,corpus-repair,placeholders,restoration,integrity,editing"
  status: "VERIFIED"
---

# corpus-repair

Repair contaminated or damaged technical manuscript corpora without introducing silent deletions, missed multi-word artifacts, or surviving template placeholders.

## Inputs Expected

- Target manuscript file(s) or directory to repair (`read_target`).
- Canonical reference corpus or pre-edit baseline snapshot (`search_corpus`).
- Optional banned/stray phrase list (single-word and multi-word identifiers that do not belong).

## Abstract Capability Contract

- `read_target`: inspect target manuscript files and exact offending spans.
- `search_corpus`: locate canonical replacements in the reference corpus before proposing any restoration.
- `propose_diff`: emit minimal, targeted replacement diffs (never wholesale file rewrites or destructive temp extractions).
- `run_verifier`: execute `scripts/verify_corpus_repair.py` before and after every repair pass.
- `verify_state`: assert zero surviving banned phrases, zero template placeholders, and zero unintended deletions from raw verifier JSON.
- `emit_report`: deliver the repair ledger and integrity receipt.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of modifying or overwriting files when:

1. **No reference baseline for restoration**: A stray identifier or corrupted span is found, but no reference file or author ruling defines its canonical replacement (`[MISSING-REFERENCE]`).
2. **Temp-extraction or destructive-wipe risk**: Never overwrite target files from a partial temp extraction or truncated buffer. If the post-edit verifier reports any missing file, dropped heading, or unexplained line/byte shrinkage (`> 5%`) without an explicit deletion manifest, halt immediately (`[BLOCKER-WIPE]`).
3. **Ambiguous multi-word match**: A flagged phrase could be an intentional quotation or historical example rather than stray contamination—escalate the exact `file:line` span rather than blind-replacing.
4. **Post-compaction re-anchoring**: Re-read raw verifier JSON and exact disk lines before certifying a corpus clean.

## Execution Protocol

1. Load `references/repair-failure-modes.md` covering the three failure classes: multi-word stray phrases, underscore/template placeholders, and silent extraction wipes.
2. **Pre-repair baseline**: Run `python scripts/verify_corpus_repair.py <target-dir> --reference <ref-dir> --banned-list <phrases.txt> --format json` via `run_verifier` to snapshot file counts, heading trees, byte/line totals, and all current defects.
3. **Detect all defect classes** (never rely on one naive regex):
   - Multi-word stray/fictional phrases (case-insensitive normalized whitespace matching).
   - Underscore placeholders (`___`, `_placeholder_`, `TBD_SECTION`, `__INSERT__`), double braces (`{{...}}`), bracket stubs (`[TBD]`, `[INSERT ...]`, `[[...]]`), and angle placeholders (`<INSERT_...>`).
   - Missing files, truncated chapters, or dropped headings relative to the reference corpus.
4. **Restore surgically**: For each confirmed stray identifier, map `offending_phrase -> canonical_term` strictly from the reference corpus or explicit author ruling, applying minimal diffs.
5. **Post-repair integrity gate**: Re-run `scripts/verify_corpus_repair.py` comparing repaired target against the pre-repair snapshot/reference. Certify `CLEAN` only if exit code is `0` (`0` stray phrases, `0` placeholders, `0` unapproved deletions).

## Degraded-Mode Fallbacks

- **No local script execution:** Manually check multi-word banned phrases, underscore runs (`___`, `_token_`), bracket/brace stubs, and file/heading counts before and after edits; print `python scripts/verify_corpus_repair.py <target-dir> --reference <ref-dir> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Repair one file per pass using plain lines: `LOC: <file:line> | CLASS: <STRAY-PHRASE|PLACEHOLDER|WIPE-RISK> | FOUND: <text> | RESTORE_TO: <canonical|ESCALATE>`.

## Output Contract

```markdown
## Corpus Repair Report

### Integrity Gate
- Status: `CLEAN` | `BLOCKED` | `[UNVERIFIED-LOCAL-RUN]`
- Files baseline vs. target: <n> -> <n> | Dropped headings: <n> | Net line delta: <+/-n>

### Repairs & Surviving Defects
| Status | Class | Location | Found | Canonical Restoration | Reference Source |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Single-token word regexes miss multi-word stray phrases split across spaces or line wraps; always normalize internal whitespace before matching.
- Markdown italics (`_emphasis_`) must not be confused with template placeholders (`___`, `_insert_name_`, `VAR_PLACEHOLDER`); inspect context before replacing.
