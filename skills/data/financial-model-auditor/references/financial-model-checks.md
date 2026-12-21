# Financial Model Checks Reference

Deterministic audit rules, SaaS unit-economics bounds, and sign-convention guidance for `financial-model-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Arithmetic and Total Reconciliation](#arithmetic-and-total-reconciliation)
- [SaaS Rate and Unit-Economics Bounds](#saas-rate-and-unit-economics-bounds)
- [Sign Conventions and Cash-Flow Hygiene](#sign-conventions-and-cash-flow-hygiene)
- [Burn, Runway, and Scenario Checks](#burn-runway-and-scenario-checks)
- [XLSX Offline Parsing Notes](#xlsx-offline-parsing-notes)

## Severity Taxonomy

| Severity | Definition | Typical Findings | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Hard arithmetic breaks, corrupted formula outputs, or mathematically impossible metrics that invalidate downstream decisions. | `FORMULA_ERROR` (`#DIV/0!`, `#REF!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!`, `#NULL!`), `TOTAL_MISMATCH` exceeding `--tolerance`, `RATE_OUT_OF_BOUNDS` (negative churn, churn > 100%, gross retention > 100%, gross margin > 100% or < -100%, negative LTV/CAC). | Block sign-off (`BLOCKED`); fix source formula or input before presenting numbers. |
| `MODERATE` | Modeling conventions or liquidity blind spots that distort interpretation or mask cash risk. | `SIGN_INCONSISTENCY` (negative revenue, positive COGS added to revenue or mixed cost signs), `MISSING_RUNWAY_OR_BURN` (negative net income/EBITDA without cash balance, burn, or runway metrics). | Return `NEEDS-REVISION`; standardize conventions and document liquidity assumptions. |
| `MINOR` | Planning robustness gaps worth addressing before executive or investor distribution. | `MISSING_SCENARIOS` (no `base`, `bear`, `bull`, `upside`, `downside`, or `sensitivity` case defined). | Recommend adding scenario cases before board or budgeting review. |

## Arithmetic and Total Reconciliation

Check both row-level P&L identities and vertical/group subtotals against `--tolerance` (default `0.01`):

- **Gross Profit identity:**
  - Positive-cost convention: `gross_profit = revenue - cogs`
  - Negative-cost convention: `gross_profit = revenue + cogs` (where `cogs <= 0`)
  - Flag `TOTAL_MISMATCH` (`CRITICAL`) when neither matches within tolerance.
- **Operating Income / EBITDA / Net Income identities:**
  - `operating_income = gross_profit - opex` (or `gross_profit + opex` if `opex <= 0`)
  - `ebitda = operating_income + da` (when D&A is provided)
  - `net_income = operating_income - interest - taxes` (or equivalent signed sum)
- **Explicit Subtotal / Total checks:**
  - In JSON records containing `line_items` (list/dict of numbers) plus `reported_total` or `total`, verify `sum(line_items) == reported_total` within tolerance.
  - In tabular CSV/XLSX sheets, when a `Subtotal` or `Total` row follows contiguous numeric line items in the same section, verify the column sum against the reported total cell.
- **Rounding tolerance:** Use `--tolerance 0.01` for exact dollar/cent models. Raise tolerance explicitly (e.g., `1.0` or `1000.0`) only when figures are intentionally rounded to whole units or thousands and document the choice in the report.

## SaaS Rate and Unit-Economics Bounds

| Metric | Valid Range | Notes |
| :--- | :--- | :--- |
| `churn_rate` / `monthly_churn` / `annual_churn` | `[0.0, 1.0]` (`0%` to `100%`) | Negative churn belongs in net dollar retention, not raw churn rate. |
| `retention` / `retention_rate` / `gross_retention` / `grr` / `logo_retention` | `[0.0, 1.0]` (`0%` to `100%`) | Gross/logo retention cannot exceed `100%`. |
| `ndr` / `nrr` / `net_dollar_retention` / `net_revenue_retention` | `>= 0.0` (may exceed `1.0`) | Expansion revenue can legitimately push NRR above `100%`. |
| `gross_margin` | `[-1.0, 1.0]` (`-100%` to `100%`) | Values `> 100%` imply negative COGS or formula inversion; `< -100%` implies extreme cost distortion requiring verification. |
| `ltv` / `cac` / `ltv_cac` / `ltv_to_cac` | `>= 0.0` | Negative CAC or LTV is invalid; flag `ltv_cac < 0` as `CRITICAL`. |

Unit normalization rule:
- Raw strings ending with `%` (e.g., `85%`) are divided by `100` to decimal ratio scale (`0.85`).
- Keys explicitly labeled `*_pct`, `*_percent`, or containing `(%)` are divided by `100` before checking bounds (e.g., `gross_margin_pct: 72` -> `0.72`).
- Bare ratio keys (`churn_rate`, `retention`, `gross_margin`) are evaluated on the `[0, 1]` or `[-1, 1]` scale directly. If a deck puts `75` in `gross_margin` without `%`, escalate as ambiguous units rather than silently guessing.

## Sign Conventions and Cash-Flow Hygiene

- **Revenue lines (`revenue`, `arr`, `mrr`, `sales`, `total_revenue`):** Expected `>= 0`. Negative revenue is flagged as `SIGN_INCONSISTENCY` (`MODERATE`) unless explicitly labeled as refunds, contra-revenue, or credits.
- **COGS and expense lines (`cogs`, `cost_of_revenue`, `opex`, `operating_expenses`):**
  - Positive-cost convention (all cost lines `>= 0`, subtracted in P&L) is valid when used consistently.
  - Negative-cost convention (all cost lines `<= 0`, summed in P&L) is valid when used consistently.
  - Flag `SIGN_INCONSISTENCY` (`MODERATE`) when:
    - `cogs > 0` and the reported `gross_profit` matches `revenue + cogs` (cost added instead of subtracted).
    - `cogs > 0` while other operating expense lines in the same model are negative (mixed convention).
    - A single line item flips sign unexpectedly across periods without contra-entry labeling.
- **Accounting parentheses:** Normalize strings like `(4,250.00)` to `-4250.0`.

## Burn, Runway, and Scenario Checks

- **Negative profitability requires liquidity tracking:** Whenever any period reports `net_income < 0` (or `ebitda < 0` if `net_income` is absent), verify the model includes at least one of:
  - `cash_balance` / `ending_cash` / `cash`
  - `burn_rate` / `monthly_burn` / `net_burn`
  - `runway` / `runway_months` / `cash_runway`
- Missing all three emits `MISSING_RUNWAY_OR_BURN` (`MODERATE`).
- **Scenario completeness:** Executive and fundraising forecasts should include at least `base`, `bear`, and `bull` (or `upside`/`downside` or a `sensitivity` matrix). Absence emits `MISSING_SCENARIOS` (`MINOR`).

## XLSX Offline Parsing Notes

- `.xlsx` files are ZIP archives containing XML (`xl/workbook.xml`, `xl/sharedStrings.xml`, and `xl/worksheets/sheet*.xml`).
- Standard-library `zipfile` + `xml.etree.ElementTree` extracts sheet names, cell coordinates, error flags (`t="e"`), inline strings (`<is><t>`), shared strings (`t="s"`), and cached numeric/string values (`<v>`) completely offline with zero external packages.
- Uncompressed ZIP payload size is capped before extraction to protect against zip-bomb inputs.
- Workbooks saved by programmatic generators without running spreadsheet recalculation may lack `<v>` cached values for formula cells; flag missing cached totals as unverified when needed.
