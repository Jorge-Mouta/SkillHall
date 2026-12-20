---
name: doctrine-register
description: Use this skill to maintain a single-source-of-truth doctrine and ruling register (written once with unique ID, source file, and date) and enforce a corpus-first check before any open question is asked of the author. Trigger when recording a settled conceptual/editorial ruling, superseding an old decision, or checking whether a question is already answered in the manuscript corpus. Do not use for repairing corrupted text, growing new concepts from raw notes, or editing prose style.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,doctrine,register,provenance,decisions,consistency"
  status: "VERIFIED"
---

# doctrine-register

Enforce two strict institutional-memory disciplines for long technical manuscripts: (1) every ruling is written **once** in the canonical register with `source_file` and ISO `date`, and (2) no open question is ever asked of the author until the register and corpus are searched first.

## Inputs Expected

- Path to the canonical doctrine register (`DOCTRINE_REGISTER.md` or `doctrine-register.json`) (`read_target`).
- Corpus root directory (`search_corpus`).
- Either a new ruling to record or a candidate open question to vet before asking.

## Abstract Capability Contract

- `read_target`: inspect the canonical doctrine register.
- `search_corpus`: search both the register and manuscript corpus for existing rulings or answers before creating an entry or asking a question.
- `propose_diff`: append one canonical ruling entry (or mark an earlier entry `SUPERSEDED` with a pointer to the new ID).
- `run_verifier`: execute `scripts/check_doctrine_register.py` to validate schema, uniqueness, source existence, and corpus-first question checks.
- `verify_state`: confirm verifier exit code `0` before committing a ruling or escalating a question.
- `emit_report`: output the register update receipt or pre-question clearance receipt.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of acting when:

1. **Duplicate ruling collision**: An `ACTIVE` ruling already governs the same topic—never write a second parallel ruling; either cite the existing `DR-NNN` ID or explicitly supersede it (`[BLOCKER-DUPLICATE-RULING]`).
2. **Missing provenance**: A ruling lacks a verifiable `source_file` path or ISO `YYYY-MM-DD` `date` (`[BLOCKER-PROVENANCE]`).
3. **Already-answered open question (No-Reask Gate)**: If the corpus-first search returns an existing ruling or explicit answer in the manuscript, DO NOT ask the author; cite the existing `DR-NNN` or `file:line` and halt the question (`[BLOCKER-REASK]`).
4. **Post-compaction re-anchoring**: Never assume from conversation memory that a question is unanswered; always run `search_corpus` / `run_verifier` against current disk state.

## Execution Protocol

1. Load `references/register-protocol.md` for canonical entry fields and supersession rules.
2. **When recording a ruling:**
   - Search the register for existing `ACTIVE` rulings on the same topic.
   - Assign the next sequential ID (`DR-001`, `DR-002`, ...), exact `source_file` (with line/section anchor), ISO `date`, `status: ACTIVE`, and one-sentence canonical ruling.
   - Run `python scripts/check_doctrine_register.py <register.md> --corpus-root <dir> --format json` via `run_verifier`.
3. **When vetting an open question before asking the author:**
   - Run `python scripts/check_doctrine_register.py <register.md> --corpus-root <dir> --check-question "<keywords>" --format json`.
   - If matches exist: read the cited lines, resolve the question locally, and emit `RESOLVED-FROM-CORPUS` (do NOT ask the author).
   - If zero matches exist: attach the exact search receipt (`checked_files`, `query`, `hits: 0`) to the question so the author knows the corpus was checked first.

## Degraded-Mode Fallbacks

- **No local script execution:** Manually verify ID uniqueness, `source_file` existence, ISO `date`, and grep the register + corpus before asking any question; print `python scripts/check_doctrine_register.py <register.md> --corpus-root <dir> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit one entry or clearance block per pass: `ACTION: <RECORD|SUPERSEDE|QUESTION-CLEARED|BLOCKER-REASK> | ID: <DR-NNN> | SOURCE: <file:line> | DATE: <YYYY-MM-DD>`.

## Output Contract

```markdown
## Doctrine Register Receipt

### Action & Verification
- Action: `RECORD` | `SUPERSEDE` | `QUESTION-CLEARED` | `BLOCKER-REASK`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Register Entry / Corpus Search Receipt
- ID: `DR-NNN` (or `N/A`)
- Source file & date: `<path>` | `<YYYY-MM-DD>`
- Corpus check: `<query>` -> `<n> hit(s)` (`<locations>`)

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Copying a ruling verbatim into three chapter headers violates single-source-of-truth; chapters should cite `DR-NNN` rather than duplicating the ruling text.
- Searching only the register without checking the rest of the manuscript still causes re-ask failures when a settled answer lives in an older note or chapter.
