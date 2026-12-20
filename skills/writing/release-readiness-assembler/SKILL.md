---
name: release-readiness-assembler
description: Use this skill to run a fail-closed pre-publication assembly gate on a multi-chapter technical manuscript—verifying zero surviving draft/author flags, UTF-8 without BOM hygiene, heading-level continuity, manifest-to-disk chapter parity, and word-count rollups before export. Trigger when preparing a finished manuscript for build, export, or publication. Do not use for active concept development, mid-draft corpus repair, or prose style editing.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,release-gate,pre-publication,encoding,manifest,qa"
  status: "VERIFIED"
---

# release-readiness-assembler

Enforce a fail-closed pre-publication release gate so no unfinished `[AUTHOR-FLAG]`, `[OPEN-GAP]`, orphan chapter, BOM encoding defect, or broken heading hierarchy ships in an assembled manuscript.

## Inputs Expected

- Manuscript root directory (`read_target`).
- Optional build manifest (`book-manifest.json` listing ordered chapter paths) (`search_corpus`).

## Abstract Capability Contract

- `read_target`: inspect manuscript files and optional build manifest read-only.
- `run_verifier`: execute `scripts/check_release_gate.py` for deterministic pre-publication gating.
- `verify_state`: assert exit code `0` before issuing `RELEASE-READY`.
- `emit_report`: output the release gate verdict (`RELEASE-READY` vs. `HOLD-RELEASE`), per-chapter rollup, and exact blocker list.

## STOP and Escalation Rules

Halt and emit `HOLD-RELEASE` + `[ESCALATE]` when ANY blocker triggers:

1. **Surviving draft/audit markers**: Any `[AUTHOR-FLAG]`, `[OPEN-GAP]`, `[UNVALIDATED-DRAFT]`, `[ESCALATE]`, `TODO`, `TBD`, or `___` remains in release chapters (`[BLOCKER-DRAFT-LEAK]`).
2. **Manifest parity mismatch**: A chapter listed in `book-manifest.json` is missing on disk, OR an unlisted `.md` chapter sits orphaned in the chapters directory (`[BLOCKER-MANIFEST-PARITY]`).
3. **Encoding or structure defect**: Any file contains a UTF-8 BOM, lacks a single H1 title, or skips heading levels (`#` -> `###`) (`[BLOCKER-STRUCTURE]`).

## Execution Protocol

1. Load `references/release-gate-criteria.md` for hard blockers vs. non-blocking warnings.
2. Run `python scripts/check_release_gate.py <chapters-dir> --manifest <book-manifest.json> --format json` via `run_verifier`.
3. Inspect the per-chapter word count and heading rollup to catch suspiciously empty/stub chapters.
4. Emit `RELEASE-READY` only on `0` blockers; otherwise emit `HOLD-RELEASE` with exact `file:line` fixes ordered by blocker class.

## Degraded-Mode Fallbacks

- **No local script execution:** Manually grep for draft markers (`[AUTHOR-FLAG]`, `[OPEN-GAP]`, `TBD`, `TODO`, `___`), check manifest file list, print `python scripts/check_release_gate.py <chapters-dir> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit plain blocker lines: `VERDICT: <RELEASE-READY|HOLD-RELEASE> | BLOCKER: <class> | LOC: <file:line> | DETAIL: <text>`.

## Output Contract

```markdown
## Manuscript Release Readiness Report

### Release Verdict
- Verdict: `RELEASE-READY` | `HOLD-RELEASE`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Chapters checked: <n> | Total words: <n>

### Blockers
| Blocker Class | Location | Detail | Required Fix |
| :--- | :--- | :--- | :--- |

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Never strip `[AUTHOR-FLAG]` or `[OPEN-GAP]` tags automatically just to make the release gate pass—each flag represents an unresolved substantive issue that must be genuinely resolved first.
