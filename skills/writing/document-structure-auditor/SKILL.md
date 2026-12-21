---
name: document-structure-auditor
description: Audit Word .docx documents and structured Markdown reports offline for broken heading hierarchy (skipped heading levels, missing top-level H1/Title), unresolved Word tracked changes (w:ins, w:del), open review comments (word/comments.xml), leftover placeholder markers (TBD, TODO, Lorem ipsum, [INSERT]), and empty consecutive heading sections. Use when running pre-delivery QA on executive reports, proposals, policies, or structured Markdown drafts before external handoff. Do not use for auditing Excel spreadsheet formulas, evaluating slide deck visual density, checking philosophical argument validity, or editing code comments.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "docx,markdown,structure,headings,tracked-changes,review"
  status: "VERIFIED"
---

# document-structure-auditor

Audit Word `.docx` documents and structured Markdown reports deterministically and offline using Python 3.10+ stdlib only (`zipfile` + `xml.etree.ElementTree`). Catch unaccepted tracked changes, unresolved review comments, leftover placeholders, broken heading hierarchies, and empty sections before a document leaves internal review.

## Inputs Expected

- Path to a `.docx` file, `.md` file, or directory containing `.docx`/`.md` files (`<target>`).
- Optional `--allow-missing-h1` flag when auditing Markdown fragments or section partials that intentionally omit a top-level heading.
- Optional raw document excerpt or heading outline when local verifier execution is unavailable.

## Abstract Capability Contract

- `read_target`: inspect `.docx` OpenXML entries (`word/document.xml`, `word/styles.xml`, `word/comments.xml`, `word/commentsExtended.xml`, headers/footers) and `.md` files in read-only mode without modifying source files.
- `run_verifier`: execute `scripts/audit_document_structure.py` in `--dry-run` or strict mode to collect deterministic structural findings.
- `verify_state`: confirm heading outlines, tracked-change counts, comment resolution status, and raw verifier JSON output before approving delivery.
- `propose_diff`: emit targeted structural cleanup guidance (accept/reject revisions, resolve comments, fill or remove empty sections, fix heading jumps) without silently rewriting source documents.
- `emit_report`: output a prioritized delivery-readiness verdict (`READY`, `NEEDS-CLEANUP`, `BLOCKED`) with exact locations and remediation actions.

## Execution Protocol

1. Load `references/document-structure-rules.md` for the `CRITICAL` / `MODERATE` taxonomy, heading hierarchy rules, Word OpenXML revision/comment semantics, and placeholder patterns.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_document_structure.py <target> --dry-run --format json`
   - Pass `--allow-missing-h1` only for Markdown partials/fragments that are intentionally embedded under a parent page heading.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-send checks, re-run without `--dry-run`: `python scripts/audit_document_structure.py <target> --format json`.
3. Triage findings by severity and section:
   - `CRITICAL`: unresolved Word tracked changes (`w:ins`, `w:del`, `w:moveFrom`, `w:moveTo`, `w:rPrChange`, `w:pPrChange`) and leftover placeholder markers (`TBD`, `TODO`, `FIXME`, `XXX`, `Lorem ipsum`, `[INSERT ...]`, `[PLACEHOLDER ...]`).
   - `MODERATE`: unresolved review comments (`word/comments.xml` without resolved status, or Markdown HTML review comments), missing top-level H1/Title, skipped heading level jumps (for example `H1 -> H3`), and empty consecutive/trailing heading sections.
4. Distinguish genuine drafting leftovers from intentional notation before recommending edits:
   - Confirm whether uppercase tokens inside quotes or regulatory examples represent literal policy terms rather than unfinished placeholders.
   - Confirm whether an H1 immediately followed by an H2 is an acceptable container title vs a missing executive summary.
5. Never silently accept/reject Word tracked changes or strip comments automatically; list exact locations and authors so the responsible owner resolves them intentionally.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt delivery sign-off instead of guessing when:

1. **Missing or unreadable target**: No `.docx`, `.md`, or directory path is supplied, or the `.docx` archive fails ZIP/XML integrity checks.
2. **Unresolved tracked changes request**: Request asks to declare a document ready for external delivery or silently auto-accept all `w:ins`/`w:del` revisions without human review.
3. **Oversized or suspicious XML payload**: Archive entries exceed safe inspection caps or contain unexpected `DOCTYPE`/`ENTITY` declarations.
4. **Encrypted or legacy binary `.doc` file**: Target is password-protected or legacy binary `.doc` that cannot be inspected via OpenXML stdlib parsing.
5. **Multi-document compaction drift**: During batch document audits or after context compaction, stop issuing sign-off verdicts until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/document-structure-rules.md` manually against supplied text or XML excerpts, print `python scripts/audit_document_structure.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Long document or tight context window:** Audit one file or chapter per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | LOC: <file :: section> | ACTION: <minimal cleanup>`
- **Post-compaction re-anchoring:** After compaction or lost session state during a multi-document QA sweep, re-anchor via `read_target` on the active target list and re-run `verify_state` on the latest verifier JSON output before presenting sign-off decisions.

## Output Contract

```markdown
## Document Structure Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-CLEANUP` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | headings=<n> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Pre-Delivery Cleanup Plan
1. **Critical blockers**: resolve all tracked changes (`w:ins`/`w:del`) and replace or remove placeholder markers.
2. **Review comments**: close open comments in `word/comments.xml` or Markdown HTML review notes.
3. **Heading & section hygiene**: add missing H1/Title, fix skipped heading jumps, and populate or remove empty sections.

### Escalations & Gaps
- Any `[ESCALATE]` items, encrypted files, or skipped manual checks.
```

## Gotchas

- Accepting tracked changes blindly can leak internal margin notes or delete mandatory legal clauses; require human approval of each revision cluster.
- Word's `word/comments.xml` retains resolved threads in modern Office builds; check `word/commentsExtended.xml` for `done="1"` flags when available so already-closed threads are not falsely flagged.
- Lowercase words such as `todo` in Spanish prose mean "all"; matching uppercase `TODO`/`TBD`/`FIXME`/`XXX` prevents false positives on multilingual documents.
- Fenced code blocks in Markdown often contain `#` shell comments and `TODO` examples; skip them during heading and placeholder scans.
