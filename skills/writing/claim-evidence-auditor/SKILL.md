---
name: claim-evidence-auditor
description: Use this skill to audit empirical, historical, and textual claims against their cited sources and verify citation integrity in philosophical or technical manuscripts. Trigger when checking for unsupported factual leaps, broken citation keys, misquoted primary texts, or scope inflation beyond what a cited study supports. Do not use for logical steelmanning, term-definition consistency, or prose copy-editing.
license: MIT
metadata:
  version: "1.0.0"
  status: "VERIFIED"
  spec: "agentskills.io/v1"
---

# claim-evidence-auditor

Separate verified primary evidence from unsupported leaps, broken citation keys, and scope inflation in philosophical and technical writing.

## Inputs Expected

- Target manuscript file(s) containing factual, historical, or scientific claims (`read_target`).
- Optional bibliography / references file or source excerpts (`search_corpus`).

## Abstract Capability Contract

- `read_target`: read the target section containing claims and citations.
- `search_corpus`: locate matching bibliography entries or primary-source excerpts.
- `run_verifier`: execute `scripts/check_citations.py` to validate citation-key parity.
- `verify_state`: assert exit codes and broken-key counts from raw verifier output.
- `emit_report`: deliver the structured claim-evidence audit.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **Missing primary source**: A claim cites an external paper, historical text, or dataset that is not provided in the workspace and cannot be verified—tag `[UNVERIFIED-SOURCE]` rather than asserting it is accurate.
2. **Fabricated citation risk**: Never invent a page number, DOI, publication year, or quote to fill a missing citation.
3. **Verifier unavailable**: If `scripts/check_citations.py` cannot be run, audit citation keys manually and tag `[UNVERIFIED-LOCAL-RUN]`.

## Execution Protocol

1. Load `references/evidence-grading-rubric.md` for claim classification.
2. Run `python scripts/check_citations.py <target-dir> --format json` via `run_verifier` to detect orphan citation keys (cited in prose but missing from references) and unused references.
3. Extract every empirical, historical, or quantitative claim in the target text.
4. Classify each claim's epistemic status:
   - `SUPPORTED`: matches provided primary source within stated scope.
   - `OVERCLAIMED`: source supports a narrower or conditional finding than the prose asserts.
   - `UNSUPPORTED`: factual/historical claim with zero citation or evidence.
   - `UNVERIFIED-SOURCE`: citation key exists, but primary source text is not available for content verification.
5. Report exact file/line locations and the minimal qualification or citation needed.

## Degraded-Mode Fallbacks

- **No local script execution:** Check `[key]` / `[^key]` references manually, print `python scripts/check_citations.py <target-dir> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit plain tagged lines: `STATUS: <tag> | LOC: <file:line> | CLAIM: <short quote> | FIX: <action>`.

## Output Contract

```markdown
## Claim-Evidence Audit Report

### Citation Integrity
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Orphan citation keys: ...

### Claim Audit Table
| Location | Claim Summary | Citation | Status | Minimal Fix |
| :--- | :--- | :--- | :--- | :--- |

### Unverified Sources & Escalations
- `[UNVERIFIED-SOURCE]` / `[ESCALATE]` items
```

## Gotchas

- Never treat a secondary summary or popular-science quote as equivalent to a primary peer-reviewed or classical source without flagging the distinction.
- Do not confuse a philosophical axiom (which needs logical defense, not a citation) with an empirical or historical claim.
