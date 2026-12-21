# Blameless Incident Postmortem Guide

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Core Principles](#core-principles)
- [Required Sections & Quality Bar](#required-sections--quality-bar)
- [UTC Timeline & Metrics (TTD/TTM/TTR)](#utc-timeline--metrics-ttdttmttr)
- [Trigger vs Systemic Root Cause](#trigger-vs-systemic-root-cause)
- [Action-Item Accountability Rules](#action-item-accountability-rules)
- [Anti-Blame Rewrite Table](#anti-blame-rewrite-table)
- [JSON Postmortem Schema](#json-postmortem-schema)

## Severity Taxonomy

- **`CRITICAL`** — Postmortem lacks mandatory structure, contains unresolved placeholders, or has unowned/undated remediation. Causes exit code `1` in strict mode.
  - `MISSING_SECTION`: Missing one of `Impact/Summary`, `Timeline`, `Root Cause`, or `Action Items`.
  - `EMPTY_ACTION_ITEMS`: Action Items section exists but lists zero remediation items.
  - `ACTION_ITEM_MISSING_OWNER`: An action item lacks an explicit owner (`@handle`, `Owner:`, `Team:`, or JSON `owner`/`assignee`).
  - `ACTION_ITEM_MISSING_DUE_OR_PRIORITY`: An action item lacks a due date (`YYYY-MM-DD`, `Qx YYYY`) or explicit priority (`P0`–`P3`, `Due:`, `Priority:`).
  - `PLACEHOLDER_TEXT`: Unresolved `TBD`, `TODO`, `FIXME`, `<insert ...>`, or `[insert ...]`.
- **`MODERATE`** — Weakens accuracy, objectivity, or learning value.
  - `MISSING_UTC_TIMESTAMP`: Timeline lacks `HH:MM` timestamps or omits explicit UTC timezone markers (`UTC`, `Z`, `+00:00`).
  - `BLAMEFUL_LANGUAGE`: Individual-fault phrasing that shifts focus away from systemic safeguards.
- **`MINOR`** — Reduces comparability across incidents.
  - `MISSING_METRICS`: Document omits `TTD`, `TTM`, `TTR` (or equivalent time-to-detect/mitigate/resolve labels).
  - `MISSING_CONTRIBUTING_FACTORS`: Root cause section omits contributing factors or fails to distinguish trigger from systemic cause.

## Core Principles

1. **Systemic over personal:** People act inside systems shaped by tooling, alerts, permissions, and deadlines. Investigate why the system permitted failure.
2. **Evidence over hindsight:** Anchor every claim to UTC timestamps, logs, metrics, or observed customer impact.
3. **Concrete safeguards over vague promises:** Prefer automated checks, rollback guards, canary gates, and runbooks over "remind everyone to check twice."
4. **Honest unknowns:** Mark missing facts as explicit escalations rather than guessing or shipping `TBD` placeholders as final.

## Required Sections & Quality Bar

1. **Impact / Summary**
   - Affected service(s), environment, severity (`SEV-1`–`SEV-4`).
   - Exact customer-visible symptom and measurable blast radius (requests, error rate, duration, affected regions/tenants).
2. **Timeline (UTC)**
   - Ordered chronologically from incident start (or preceding change) through detection, mitigation, and full recovery.
   - Every entry carries an explicit UTC timestamp (`HH:MM UTC`, `HH:MMZ`, or ISO-8601 `+00:00`).
3. **Root Cause & Contributing Factors**
   - Clearly separate **Trigger** (immediate event that tipped the system) from **Root / Systemic Cause** (underlying design, config, or guardrail gap) and **Contributing Factors** (missing alerts, slow rollback, documentation drift).
4. **Metrics (`TTD`, `TTM`, `TTR`)**
   - Derived directly from verified UTC timeline milestones.
5. **Action Items**
   - Specific deliverable + measurable completion criteria + single owner + target date (`YYYY-MM-DD`) or priority (`P0`–`P3`).

## UTC Timeline & Metrics (TTD/TTM/TTR)

Use 24-hour UTC format consistently:

```markdown
- 14:02 UTC — Automated deployment v2.14.0 completed in us-east-1.
- 14:05 UTC — Checkout 5xx error rate crossed 5%; start of customer impact.
- 14:11 UTC — Paging alert fired and on-call acknowledged.
- 14:19 UTC — Traffic shifted back to v2.13.2; error rate returned below 0.5%.
- 14:26 UTC — Backlog drained and incident declared resolved.
```

Metric formulas anchored to incident start (`14:05 UTC`):
- **TTD (Time to Detect):** `14:11 − 14:05 = 6m`
- **TTM (Time to Mitigate):** `14:19 − 14:05 = 14m`
- **TTR (Time to Resolve/Recover):** `14:26 − 14:05 = 21m`

## Trigger vs Systemic Root Cause

| Layer | Question Answered | Example |
| :--- | :--- | :--- |
| **Trigger** | What event initiated the failure sequence? | Config flag `max_pool_size=2` rolled out to production. |
| **Systemic Root Cause** | Why did the system fail catastrophically? | Service lacked minimum-bounds validation on connection pool config at startup. |
| **Contributing Factors** | What delayed detection or recovery? | Canary stage received synthetic health checks only, masking real DB contention. |

## Action-Item Accountability Rules

Every action item must be actionable, verifiable, owned, and scheduled:

```markdown
- [ ] Add startup schema bounds check for `max_pool_size >= 10` — Owner: @payments-platform | Due: 2026-04-15 | Priority: P1
```

Or in a Markdown table:

```markdown
| Action Item | Owner | Due | Priority |
| :--- | :--- | :--- | :--- |
| Add startup bounds check for DB pool size | @payments-platform | 2026-04-15 | P1 |
```

## Anti-Blame Rewrite Table

| Avoid (Blameful) | Prefer (Blameless & Systemic) |
| :--- | :--- |
| `Human error caused the outage.` | `Manual config update bypassed schema validation and reached production unguarded.` |
| `Developer forgot to run migrations.` | `Deployment pipeline did not verify migration state before switching traffic.` |
| `Someone carelessly pushed the bad flag.` | `Feature-flag change lacked peer review and staged percentage rollout.` |
| `Operator negligence delayed rollback.` | `Rollback command required undocumented manual overrides, adding 9 minutes to TTM.` |
| `Engineer should have known the limit.` | `Rate-limit ceiling was undocumented and unalerted at 80% saturation.` |

## JSON Postmortem Schema

`scripts/audit_incident_postmortem.py` accepts structured `.json` files with keys:

```json
{
  "title": "Checkout 5xx Spike",
  "summary": "Affected checkout-api for 21 minutes...",
  "timeline": [
    { "timestamp": "2026-04-01T14:05:00Z", "event": "5xx error rate crossed 5%" }
  ],
  "root_cause": "Missing startup validation on max_pool_size.",
  "contributing_factors": ["Canary only ran synthetic health probes."],
  "metrics": { "ttd": "6m", "ttm": "14m", "ttr": "21m" },
  "action_items": [
    {
      "task": "Add startup config bounds validation",
      "owner": "@payments-platform",
      "due_date": "2026-04-15",
      "priority": "P1"
    }
  ]
}
```
