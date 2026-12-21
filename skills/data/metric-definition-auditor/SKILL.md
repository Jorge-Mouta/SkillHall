---
name: metric-definition-auditor
description: Audit analytical KPI formulas, SQL/dbt metric definitions, Python aggregation scripts, and dashboard specs for denominator bias, division-by-zero and NULL propagation bugs, timezone and window-boundary drift, double-counting joins, and apples-to-oranges metric redefinitions. Use when reviewing KPI definitions, SQL/dbt metrics, executive dashboards, or metric registry specs before reporting or migration. Do not use for auditing DDL database schema migrations or RLS policies, diffing JSON Schema dataset column types, reviewing REST API payloads, or training statistical forecasting models.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "metrics,kpi,sql,dbt,analytics,data-quality"
  status: "VERIFIED"
---

# metric-definition-auditor

Protect analytical reporting from silent KPI distortion. Audit SQL, dbt, Python aggregation code, and metric registry specs for unsafe division, fan-out join double-counting, naive timezone windows, inclusive boundary overlaps, and missing governance fields before numbers reach dashboards or executive decisions.

## Inputs Expected

- Target path (`<target-path>`): file or directory containing SQL/dbt models (`.sql`), Python aggregation scripts (`.py`), or metric specs (`.json`, `.yml`, `.yaml`).
- Optional comparison context: prior metric definition or dashboard formula when checking apples-to-oranges redefinitions.
- Optional table grain metadata: primary keys, join cardinalities, and intended reporting timezone (default `UTC`).

## Abstract Capability Contract

- `list_workspace`: enumerate SQL models, Python aggregation files, and metric specification documents without mutating files.
- `read_target`: inspect formulas, join clauses, date filters, and metric registry metadata.
- `search_corpus`: trace duplicate metric names or mismatched denominators across models, scripts, and dashboards.
- `run_verifier`: execute `scripts/audit_metric_definitions.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal safe formula patches (`NULLIF`, pre-aggregation CTEs, UTC normalization, half-open windows) without overwriting historical definitions silently.
- `verify_state`: confirm target paths, raw verifier JSON output, and formula grain alignment.
- `emit_report`: output a prioritized verdict (`VALID`, `NEEDS-FIX`, `BLOCKED`) with exact locations, distortion risk, and remediation.

## Execution Protocol

1. Load `references/metric-integrity-rules.md` for numerator/denominator alignment rules, zero/NULL guards, fan-out join prevention, UTC half-open window conventions, and required metric registry fields.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_metric_definitions.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI, re-run without `--dry-run`: `python scripts/audit_metric_definitions.py <target-path> --format json`.
3. Audit calculation safety and cardinality via `read_target`:
   - Flag raw SQL division `/` lacking `NULLIF(..., 0)` or explicit `CASE WHEN ... = 0` guards.
   - Flag `SUM()` or `AVG()` over un-coalesced or fan-out `LEFT JOIN` paths lacking `COUNT(DISTINCT ...)` or pre-aggregation to target grain.
   - Verify numerator and denominator share the same cohort, entity filter, and time window (no apples-to-oranges ratios).
4. Audit temporal consistency:
   - Flag `CURRENT_DATE`, `NOW()`, or `datetime.now()` in metric windows without explicit `UTC` normalization.
   - Flag consecutive window filters pairing `>=` and `<=` on timestamps (inclusive overlap); prefer half-open `[start, end)` (`>= start AND < end`).
5. Audit metric specification completeness and cross-file drift via `search_corpus`:
   - Require `denominator`, `grain`, and `owner` on canonical JSON/YAML metric specs.
   - Flag redefined KPIs that keep the same metric name after changing filters, grain, or denominator.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt sign-off recommendations instead of guessing when:

1. **Missing definition or target**: No SQL formula, Python aggregation, metric spec, or target path is supplied, or `<target-path>` does not exist.
2. **Unknown table grain or join cardinality**: A join could be 1-to-many without documented primary keys or schema grain; never declare a `SUM`/`AVG` safe without verifying cardinality.
3. **Unannounced KPI redefinition**: A metric change alters historical numerator, denominator, or filter semantics under an existing metric name without versioning or stakeholder sign-off.
4. **Silent masking requested**: Request asks to drop `NULLIF` guards, suppress missing denominator/grain fields, or publish unverified conflicting dashboard totals.
5. **Multi-file audit drift**: During multi-model audits or after context compaction, stop before approving formulas until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/metric-integrity-rules.md` manually against the provided SQL, Python, or YAML/JSON specs, print `python scripts/audit_metric_definitions.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large warehouse folder:** Audit one metric or model file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <path:line> | RISK: <distortion type> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on the metric spec registry, active SQL/Python models, and latest verifier JSON output via `verify_state` before approving or revising any KPI formula.

## Output Contract

```markdown
## Metric Definition Audit - <target>

### Verdict & Summary
- Verdict: `VALID` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Risk Class | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Definition Integrity Checks
- **Numerator / Denominator alignment**: <confirmed or mismatched>
- **Grain & Join safety**: <confirmed, fan-out risk, or unknown>
- **Timezone & Window boundaries**: <UTC half-open or drift found>

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified table grains, or versioned migration notes.
```

## Gotchas

- `AVG()` ignores `NULL` rows silently while `COALESCE(col, 0)` pulls averages down toward zero; choose intentionally based on whether `NULL` means "zero activity" or "missing observation".
- Wrapping a numerator in `COALESCE(..., 0)` without protecting the denominator still crashes or returns `Inf` when the denominator is `0`.
- `BETWEEN start AND end` on timestamps is inclusive on both endpoints and double-counts midnight events across adjacent days or billing windows.
- `COUNT(DISTINCT key)` inside a joined query fixes duplicate IDs but does not fix inflated `SUM(amount)` from a 1-to-many join; pre-aggregate before joining.
