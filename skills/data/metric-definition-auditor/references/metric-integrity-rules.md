# Metric Integrity Rules & Audit Reference

## Table of Contents

- [Severity Rubric](#severity-rubric)
- [Numerator and Denominator Alignment](#numerator-and-denominator-alignment)
- [NULL Propagation and Zero-Division Guards](#null-propagation-and-zero-division-guards)
- [Fan-Out Join Double-Counting Prevention](#fan-out-join-double-counting-prevention)
- [UTC Normalization and Window Boundaries](#utc-normalization-and-window-boundaries)
- [Canonical Metric Registry Fields](#canonical-metric-registry-fields)
- [Safe Remediation Patterns](#safe-remediation-patterns)

## Severity Rubric

- **CRITICAL**: Causes runtime crashes, hard math errors, silent metric corruption, or missing core semantics (`UNSAFE_SQL_DIVISION`, missing `denominator` or `grain` in canonical metric spec).
- **MODERATE**: Introduces statistical drift, boundary double-counting, timezone skew, fan-out risk, or missing accountability (`AGG_LEFT_JOIN_FANOUT`, `NAIVE_TIMEZONE_WINDOW`, `INCLUSIVE_DATE_BOUNDARY`, missing `owner` in metric spec).
- **MINOR**: Documentation or style gaps such as missing unit labels, missing deprecation notes, or ambiguous alias naming.

## Numerator and Denominator Alignment

Every ratio, rate, or conversion metric must satisfy all three alignment checks:
1. **Entity grain match:** Numerator and denominator count or sum the exact same unit (e.g., distinct accounts divided by distinct accounts, not events divided by users).
2. **Cohort and filter symmetry:** Status exclusions (bots, test accounts, refunded rows, canceled trials) apply identically to both sides unless the asymmetry is explicitly documented.
3. **Time-window symmetry:** Numerator events and denominator exposures cover the same UTC window and respect maturity lags (avoid dividing partial-month conversions by full-month signups).

## NULL Propagation and Zero-Division Guards

- Always guard SQL division denominators with `NULLIF(denom, 0)` or `CASE WHEN denom = 0 THEN NULL ELSE ... END`.
- Prefer returning `NULL` (not `0`) when a denominator is zero so downstream averages exclude undefined cohorts rather than biasing rates downward.
- Avoid integer division truncation by casting numerator or denominator to floating/numeric precision explicitly (e.g., `1.0 * num / NULLIF(denom, 0)` or `CAST(... AS DOUBLE PRECISION)`).
- Inspect `COALESCE` semantics carefully: `SUM(COALESCE(x, 0))` prevents `NULL` on empty sets, whereas `AVG(COALESCE(x, 0))` converts missing observations into real zeros.

## Fan-Out Join Double-Counting Prevention

- Joining a grain table (e.g., `orders`) to a child table (e.g., `order_items`, `events`, `refunds`) via `LEFT JOIN` multiplies every parent row by the child row count.
- `SUM(orders.total)` or `AVG(orders.total)` after an unaggregated `LEFT JOIN` silently inflates totals and skews averages.
- Prevent fan-out by:
  - Pre-aggregating the child table to the parent grain in a CTE before joining.
  - Using `COUNT(DISTINCT parent_id)` for entity counts (never `COUNT(*)` after a 1-to-many join).
  - Documenting expected join cardinality (`1:1`, `N:1`, `1:N`) on every metric query.

## UTC Normalization and Window Boundaries

- Never rely on session-local `CURRENT_DATE`, `NOW()`, or naive `datetime.now()` inside metric windows. Normalize explicitly to UTC (e.g., `CURRENT_TIMESTAMP AT TIME ZONE 'UTC'`, `datetime.now(timezone.utc)`).
- Avoid inclusive dual bounds (`ts >= start AND ts <= end` or `BETWEEN start AND end`) for consecutive reporting windows; events sitting on exact boundary timestamps are counted in both windows.
- Use half-open intervals `[start, end)`:
  `event_ts >= window_start AND event_ts < window_end`

## Canonical Metric Registry Fields

Every canonical JSON or YAML metric definition should include:
- **`name`**: Stable snake_case identifier; bump version (e.g., `_v2`) when changing semantics.
- **`grain`**: Explicit row/entity granularity (e.g., `account_day`, `order`, `session`). **Required (`CRITICAL` if missing).**
- **`denominator`**: Explicit denominator expression (or `null` / `"none"` declared explicitly for non-ratio counts/sums). **Required (`CRITICAL` if missing).**
- **`owner`**: Accountable team or role responsible for definition changes. **Required (`MODERATE` if missing).**
- **Recommended extras**: `numerator`, `timezone` (`UTC`), `window`, `filters`, `status`, `effective_from`.

## Safe Remediation Patterns

- **Division guard:** `SAFE_DIVIDE` or `CAST(numerator AS NUMERIC) / NULLIF(denominator, 0)`
- **Pre-aggregated join:** Aggregate 1-to-many child tables to parent key grain in a CTE before joining back for `SUM` / `AVG`.
- **UTC timestamp:** `datetime.now(timezone.utc)` in Python; `AT TIME ZONE 'UTC'` in SQL.
- **Half-open window:** Replace `>= '2026-01-01' AND <= '2026-01-31'` with `>= '2026-01-01' AND < '2026-02-01'`.
- **Metric versioning:** Introduce a new versioned metric name and deprecation window rather than silently mutating an existing KPI definition.
