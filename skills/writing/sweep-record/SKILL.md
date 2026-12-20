---
name: sweep-record
description: Use this skill to produce and validate standardized manuscript read-pass records ("sweeps") containing exact scope metadata, line-cited findings, what's good (preserve invariants), what's missing, and corpus-checked flags for the author. Trigger after reading a chapter, section, or corpus pass so every sweep shares one diffable, auditable shape. Do not use for directly editing manuscript prose, maintaining the doctrine register, or repairing corrupted files.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,sweep-record,review-pass,audit,findings,schema"
  status: "VERIFIED"
---

# sweep-record

Govern the exact canonical shape of every manuscript read pass ("sweep") so multi-pass reviews stay comparable, preserve strong passages, and separate mechanical defects from author-judgment flags.

## Inputs Expected

- Target chapter(s) or section span read during this pass (`read_target`).
- Sweep sequence ID (`SWEEP-NNN`), ISO date, and pass focus (e.g., `structural`, `technical`, `doctrinal`, `consistency`).
- Optional active `doctrine-register` to ensure `[AUTHOR-FLAG]` items are not already settled (`search_corpus`).

## Abstract Capability Contract

- `read_target`: read the exact target file(s) and line spans before writing the record.
- `search_corpus`: verify every candidate `[AUTHOR-FLAG]` against the doctrine register and corpus so settled questions are never re-flagged.
- `run_verifier`: execute `scripts/validate_sweep_record.py` to enforce canonical sweep schema, required sections, unique IDs, and locator hygiene.
- `verify_state`: confirm verifier exit code `0` before saving the sweep record.
- `emit_report`: emit the canonical sweep record.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of emitting an incomplete sweep when:

1. **Missing scope or unread target**: Never write a sweep record from summarized memory; record exact file paths and line ranges actually read (`[UNREAD-SCOPE]`).
2. **Missing "What's Good" preservation anchor**: Every sweep MUST explicitly record strong passages/mechanisms under `## What's Good` so later passes do not accidentally flatten working prose or sound arguments.
3. **Unchecked author flag**: Every item under `## Flags for the Author` MUST include a corpus/register check tag (`[CORPUS-CHECKED: 0 HITS]`); if an item is already answered in the register, move it to `## Findings` citing `DR-NNN` instead of flagging the author.
4. **Read-only record discipline**: Producing a sweep record does not silently mutate the target manuscript; keep edits in a separate tracked pass.

## Execution Protocol

1. Load `references/sweep-schema.md` for canonical fields and severity levels.
2. Read the declared target span via `read_target`.
3. Draft the sweep record with all five mandatory blocks in exact order:
   - Header metadata (`Sweep-ID`, `Date`, `Scope`, `Pass-Type`, `Status`)
   - `## Findings` (table with `ID | Severity | Location | Finding | Evidence | Suggested Action`)
   - `## What's Good` (concrete `file:line` anchors + why they must be preserved)
   - `## What's Missing` (concrete omissions + target insertion location)
   - `## Flags for the Author` (`[AUTHOR-FLAG]` items requiring human judgment, each tagged `[CORPUS-CHECKED: 0 HITS]`)
4. Run `python scripts/validate_sweep_record.py <sweep-file-or-dir> --format json` via `run_verifier`.

## Degraded-Mode Fallbacks

- **No local script execution:** Verify all 4 mandatory headings, metadata fields, `file:line` locators, and `[CORPUS-CHECKED: 0 HITS]` tags manually; print `python scripts/validate_sweep_record.py <sweep-file-or-dir> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit compact tagged entries under the exact 4 headings (`FINDING:`, `GOOD:`, `MISSING:`, `AUTHOR-FLAG:`).

## Output Contract

```markdown
# Sweep Record: SWEEP-001

- **Sweep-ID:** SWEEP-001
- **Date:** YYYY-MM-DD
- **Scope:** `<file:start-end>`
- **Pass-Type:** `<structural|technical|doctrinal|consistency|repair>`
- **Status:** `OPEN` | `CLOSED`

## Findings
| ID | Severity | Location | Finding | Evidence | Suggested Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

## What's Good
- `<file:line>` — <what works and must be preserved>

## What's Missing
- `<target location>` — <concrete omission>

## Flags for the Author
- `[AUTHOR-FLAG]` `[CORPUS-CHECKED: 0 HITS]` `<file:line>` — <decision required>
```

## Gotchas

- Dumping author questions mixed inside a findings list causes them to get lost across 15+ sweeps; isolate human judgment calls strictly under `## Flags for the Author`.
- Generic praise ("Good chapter overall") in `## What's Good` is useless; cite exact lines/mechanisms to protect them from future edits.
