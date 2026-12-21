---
name: spreadsheet-formula-auditor
description: Audit Excel .xlsx workbooks and .csv tables offline for formula error values (#REF!, #DIV/0!, #VALUE!, #NAME?, #N/A), volatile functions (INDIRECT, OFFSET, NOW, RAND), hardcoded magic numbers inside formulas, unguarded division, inconsistent column formulas, broken range references, and CSV formula injection prefixes. Use when reviewing financial models, operational spreadsheets, or tabular exports before sharing or automating ingestion. Do not use for auditing SQL database schema migrations, profiling raw ML training datasets for label leakage, designing HTML dashboard color palettes, or auditing DOCX prose documents.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "spreadsheet,xlsx,csv,formulas,audit,data-quality"
  status: "VERIFIED"
---

# spreadsheet-formula-auditor

Audit Excel `.xlsx` workbooks and `.csv` tables deterministically and offline using Python 3.10+ stdlib only (`zipfile` + `xml.etree.ElementTree` + `csv`). Surface broken calculations, fragile modeling patterns, inconsistent column logic, and formula-injection vectors before a workbook or export is shared or ingested downstream.

## Inputs Expected

- Path to an `.xlsx` workbook, `.csv` table, or directory containing `.xlsx`/`.csv` files (`<target>`).
- Optional `--check-csv-injection` flag when auditing untrusted `.csv` exports intended for spreadsheet users.
- Optional raw formula or CSV excerpt when local verifier execution is unavailable.

## Abstract Capability Contract

- `read_target`: inspect `.xlsx` OpenXML entries (`xl/workbook.xml`, `xl/sharedStrings.xml`, `xl/worksheets/sheet*.xml`) and `.csv` files in read-only mode without altering source files.
- `run_verifier`: execute `scripts/audit_spreadsheet_formulas.py` in `--dry-run` or strict mode to collect deterministic findings.
- `verify_state`: confirm sheet names, cell coordinates, raw verifier JSON output, and formula context before declaring a workbook clean.
- `propose_diff`: recommend cell-level formula fixes, dedicated assumption cells, or safe CSV neutralization without silently overwriting binary workbooks.
- `emit_report`: output a structured spreadsheet audit verdict (`CLEAN`, `NEEDS-FIX`, `BLOCKED`) with cell coordinates and remediation steps.

## Execution Protocol

1. Load `references/spreadsheet-formula-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, volatile function rules, magic-number exceptions, and CSV injection guidance.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_spreadsheet_formulas.py <target> --dry-run --format json`
   - Pass `--check-csv-injection` when auditing untrusted CSV files where any leading `=`, `+`, `-`, or `@` prefix could trigger spreadsheet execution.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-send checks, re-run without `--dry-run`: `python scripts/audit_spreadsheet_formulas.py <target> --format json`.
3. Triage findings by severity and sheet:
   - `CRITICAL`: formula error tokens (`#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!`, `#NULL!`, `#SPILL!`, `#CALC!`), malformed/broken range references, and dangerous CSV formula injection (`=CMD`, `=HYPERLINK`, `=DDE`, or any untrusted prefix under `--check-csv-injection`).
   - `MODERATE`: volatile functions (`INDIRECT`, `OFFSET`, `NOW`, `TODAY`, `RAND`, `RANDBETWEEN`, `VOLATILE`), hardcoded numeric constants inside arithmetic formulas, unguarded cell/expression division lacking `IFERROR`/`IF(...=0)`, and inconsistent column formulas.
4. For every `CRITICAL` or `MODERATE` finding, verify surrounding sheet context before recommending edits:
   - Confirm whether hardcoded constants represent immutable math factors or mutable business assumptions that belong in an input block.
   - Confirm whether inconsistent column formulas represent intentional total/override rows or accidental copy-paste drift.
5. Never silently modify `.xlsx` binaries or `.csv` exports; emit exact sheet/cell remediation guidance for manual or reviewed correction.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt clean-verdict claims instead of guessing when:

1. **Missing or unreadable target**: No `.xlsx`, `.csv`, or directory path is supplied, or the archive fails ZIP/XML integrity checks.
2. **External workbook links or macros**: Formulas reference external closed workbooks (`[Other.xlsx]`) or `.xlsm` macro behavior that cannot be evaluated offline.
3. **Oversized or suspicious XML payload**: Archive entries exceed safe inspection caps or contain unexpected `DOCTYPE`/`ENTITY` declarations.
4. **Silent mutation request**: Request asks to overwrite or auto-rewrite source workbooks without explicit review and backup.
5. **Multi-sheet compaction drift**: During large workbook audits or after context compaction, stop issuing remediation plans until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/spreadsheet-formula-rules.md` manually against supplied formula/CSV excerpts, print `python scripts/audit_spreadsheet_formulas.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large workbook or tight context window:** Audit one worksheet per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | LOC: <sheet!cell> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or lost session state during a multi-sheet audit, re-anchor via `read_target` on the target path and re-run `verify_state` on the latest verifier JSON output before presenting conclusions.

## Output Contract

```markdown
## Spreadsheet Formula Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | sheets=<n> | formulas=<n> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Critical errors & injection**: resolve `#REF!`/`#DIV/0!`/`#VALUE!`/`#NAME?`/`#N/A` and neutralize dangerous CSV prefixes.
2. **Model fragility**: replace volatile functions, move magic numbers into assumption cells, and guard division.
3. **Column consistency**: align outlier formulas after confirming intentional subtotal/override rows.

### Escalations & Gaps
- Any `[ESCALATE]` items, uncached formula values, or skipped external references.
```

## Gotchas

- Cached values in `<v>` tags may be stale if a workbook was generated programmatically without recalculation; inspect formula text `<f>` directly, not only cached values.
- Hardcoded constants inside formulas (for example `=B4*0.185`) often hide tax rates or FX assumptions that drift silently when copied across tabs.
- Dividing by a constant (`=A2/12`) is safe from division by zero, whereas dividing by a cell (`=A2/B2`) requires `IFERROR`, `IFNA`, or an explicit zero-check guard.
- In CSV exports, even harmless-looking cells beginning with `=`, `+`, `-`, or `@` can execute formulas when opened in desktop spreadsheet apps.
