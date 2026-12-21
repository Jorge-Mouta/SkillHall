---
name: financial-model-auditor
description: Audit SaaS financial models, cash-flow tables, and unit-economics projections (.csv, .json, .xlsx) for arithmetic and modeling flaws including revenue/cost sign inversions, broken subtotals and totals, impossible churn/retention/gross-margin bounds, missing base-bear-bull scenarios, missing cash-runway checks on negative net income, and cached spreadsheet formula errors. Use when validating financial forecasts, investor model decks, burn/runway sheets, or unit-economics tables before sharing. Do not use for auditing general Excel formula syntax without financial semantics, reconciling individual vendor invoices, auditing algorithmic trading backtests, or giving regulated investment or tax advice.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "finance,saas,unit-economics,cash-flow,audit,spreadsheet,modeling"
  status: "VERIFIED"
---

# financial-model-auditor

Audit SaaS financial models, cash-flow tables, and unit-economics projections deterministically before board review, fundraising, or budgeting. Catch arithmetic breaks, sign inversions, impossible rate bounds, missing downside scenarios, and spreadsheet error cells without modifying source workbooks.

## Inputs Expected

- Target projection file (`<target-file>`): `.csv`, `.json`, or `.xlsx` containing line items, periods, and/or unit-economics metrics.
- Optional numeric tolerance (`--tolerance`, default `0.01`) to account for rounding in reported totals.
- Optional inline model excerpts or summary tables when local verifier execution is unavailable.
- Optional accounting convention note (whether expenses such as COGS and OpEx are entered as negative or positive numbers).

## Abstract Capability Contract

- `list_workspace`: locate candidate projection files (`.csv`, `.json`, `.xlsx`) without altering source artifacts.
- `read_target`: inspect headers, period columns, metric names, cached values, and sign conventions read-only.
- `search_corpus`: confirm companion scenario notes, currency units, or assumptions documents referenced by the model.
- `run_verifier`: execute `scripts/audit_financial_model.py` in `--dry-run` or strict mode to capture deterministic findings.
- `verify_state`: confirm exact cell/row/record locations, arithmetic deltas, and raw verifier JSON output before finalizing verdicts.
- `emit_report`: output a prioritized audit verdict (`PASS`, `NEEDS-REVISION`, `BLOCKED`) with concrete remediation steps.

## Execution Protocol

1. Load `references/financial-model-checks.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, sign-convention rules, SaaS unit-economics bounds, and scenario/runway expectations.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_financial_model.py <target-file> --dry-run --format json`
   - Pass `--tolerance <float>` (default `0.01`) only when reported figures are intentionally rounded to whole dollars or thousands.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_financial_model.py <target-file> --format json`.
3. Verify arithmetic integrity and formula health via `verify_state`:
   - Confirm every `TOTAL_MISMATCH` by checking the reported figure against the recomputed sum/difference of its component line items.
   - Escalate any cached spreadsheet error (`#DIV/0!`, `#REF!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!`, `#NULL!`) as `CRITICAL`.
4. Verify SaaS unit-economics and rate bounds:
   - Check churn rate (`0%` to `100%`), gross/logo retention (`0%` to `100%`), gross margin (`-100%` to `100%`), and non-negative LTV/CAC inputs.
   - Distinguish gross retention (`<= 100%`) from net dollar retention (`NDR`/`NRR`), which can legitimately exceed `100%` due to expansion revenue.
5. Check sign conventions, burn/runway coverage, and scenario completeness:
   - Flag negative revenue or mixed/inverted COGS signs that overstate gross profit.
   - Flag negative net income or negative EBITDA when no cash balance, burn rate, or runway metric is modeled.
   - Note missing `base` / `bear` / `bull` or sensitivity scenarios as a `MINOR` planning gap.
6. Emit the structured audit report using the Output Contract below. Never edit source workbooks silently or offer regulated investment or tax advice.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt sign-off recommendations instead of guessing when:

1. **Missing or unsupported input**: No `.csv`, `.json`, or `.xlsx` file or financial table excerpt is provided, or the file is encrypted/corrupt.
2. **Ambiguous units or currency scale**: Percentages vs. decimals (e.g., `12` meaning `12%` vs. `12x`) or mixed currencies/scales (`$`, `$K`, `$M`) cannot be determined from headers or metadata.
3. **Regulated advice request**: The user requests investment recommendations, valuation sign-off for securities filings, or tax/audit attestation beyond deterministic model QA.
4. **Conflicting accounting sign conventions**: Costs appear with mixed positive and negative signs across periods or tabs with no declared convention.
5. **Post-compaction drift**: During multi-sheet audits or after context compaction, stop before rolling up conclusions until sheet state and verifier JSON are re-anchored.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/financial-model-checks.md` manually to the supplied table or JSON excerpt, print `python scripts/audit_financial_model.py <target-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large multi-tab workbook or small context window:** Audit one sheet or one period batch per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <sheet/row/field> | DELTA: <observed vs expected>`
- **Post-compaction re-anchoring:** After compaction or session reset on a multi-sheet audit, re-anchor via `read_target` on the source file headers and sheet list, and re-run `verify_state` on the latest verifier JSON output on disk before summarizing totals.

## Output Contract

```markdown
## Financial Model Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `records_checked=<n> | critical=<n> | moderate=<n> | minor=<n> | scenarios=<yes|no> | runway=<yes|no>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Recommended Remediation
1. **Critical integrity fixes**: resolve formula errors, broken totals, and impossible rate bounds first.
2. **Convention & runway alignment**: standardize revenue/cost signs and add burn/runway tracking for loss-making periods.
3. **Scenario coverage**: add base, bear, and bull assumptions or a sensitivity matrix before decision meetings.

### Escalations & Gaps
- Any `[ESCALATE]` items, rounding tolerances applied, or unverified assumptions.
```

## Gotchas

- **Gross retention vs. Net Dollar Retention:** Gross/logo retention cannot exceed `100%`, whereas Net Dollar Retention (`NDR`/`NRR`) legitimately exceeds `100%` when expansion outpaces churn.
- **Cached XLSX values only:** Reading `.xlsx` XML offline inspects cached values (`<v>`) and inline strings; formulas saved without Excel recalculation may have stale or empty cached cells.
- **Accounting parentheses and `%` strings:** Values like `(12,500)` mean `-12500` and `45%` means `0.45`; stripping symbols without normalizing signs causes false mismatches.
- **Positive-expense vs. negative-expense tables:** Both conventions are valid if consistent; flag COGS sign defects when signs mix across rows/periods or when COGS is added instead of subtracted in gross profit.
