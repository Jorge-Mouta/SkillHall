# Technical PRD Template & Quality Rules

Reference specification, severity taxonomy, and annotated template for `technical-prd-architect`.

## Table of Contents

- [PRD Audit Severity Taxonomy](#prd-audit-severity-taxonomy)
- [Required PRD Sections](#required-prd-sections)
- [Quantified Success Metrics](#quantified-success-metrics)
- [Testable Acceptance Criteria](#testable-acceptance-criteria)
- [Non-Goals and Scope Discipline](#non-goals-and-scope-discipline)
- [Annotated Technical PRD Template](#annotated-technical-prd-template)

## PRD Audit Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Structural or clarity blockers that prevent engineering kickoff or deterministic QA sign-off. | Missing Problem/Context section, missing Explicit Non-Goals section, missing Acceptance Criteria section, unresolved `TBD`/`TODO`/`FIXME`/`XXX` placeholders. | Block `READY` verdict; exit code `1` in strict mode; resolve before kickoff. |
| `MODERATE` | Underspecified requirements or unmeasurable goals that invite scope drift or launch ambiguity. | Missing Goals/Success Metrics section, missing User Flows/Requirements section, missing Edge Cases/Risks section, empty/stub required section, vague unmeasurable success metrics lacking numeric targets. | Refine before sprint commitment with stakeholder confirmation. |
| `MINOR` | Hygiene and readability gaps worth tightening during final polish. | Missing Open Questions section, unstructured prose Acceptance Criteria (no bullets, numbered checks, or Given/When/Then). | Clean up during final PRD review pass. |

Never fabricate numbers, baselines, or stakeholder approvals to turn a `MODERATE` or `CRITICAL` finding green. Escalate when required facts are missing.

## Required PRD Sections

1. **Problem / Context (`CRITICAL` if missing):** Explains the user persona, current workflow friction, business impact, and supporting evidence.
2. **Goals & Success Metrics (`MODERATE` if missing):** Pairs each desired outcome with a quantifiable KPI, baseline, target value, and measurement window.
3. **Explicit Non-Goals / Out of Scope (`CRITICAL` if missing):** Names adjacent requests or future phases deliberately excluded from this release.
4. **User Flows / Functional Requirements (`MODERATE` if missing):** Walks through primary user journeys and observable system behaviors.
5. **Acceptance Criteria (`CRITICAL` if missing):** Enumerates objective, testable pass/fail criteria covering both happy paths and error states.
6. **Edge Cases / Failure Modes / Risks (`MODERATE` if missing):** Documents empty states, permission denials, timeouts, partial failures, backward compatibility, and mitigations.
7. **Open Questions (`MINOR` if missing):** Records resolved decisions with owner and date, or escalates genuinely unresolved items before declaring `READY`.

## Quantified Success Metrics

Every goal needs three parts: **metric**, **numeric target** (plus baseline when known), and **time window**.

| Weak (Flagged) | Strong (Engineering-Ready) |
| :--- | :--- |
| "Improve export performance" | "Cut p95 CSV export latency for 10k rows from 12s to <= 3s within 30 days of launch." |
| "Increase user adoption" | "Reach >= 25% weekly active workspace adoption within 60 days of general availability." |
| "Reduce support tickets" | "Lower billing-retry support tickets by 40% (from 120/month to <= 72/month) over 2 consecutive cycles." |
| "Seamless error recovery" | "Maintain >= 99.5% automated retry success rate with clear inline error states on 100% of 4xx/5xx paths." |

Avoid bare qualitative adjectives (`faster`, `better`, `higher`, `lower`, `seamless`, `delightful`, `scalable`, `significant`, `improve`, `increase`, `reduce`, `more`) without an accompanying numeric threshold.

## Testable Acceptance Criteria

Good acceptance criteria can be executed by QA or translated directly into automated tests without guessing intent:

- Use **Given / When / Then** or crisp checklist bullets (`- [ ] ...`).
- Cover both **positive behavior** and **negative/error behavior**.
- Avoid ambiguous words (`fast`, `intuitive`, `properly`, `gracefully`, `as expected`).
- Tie every criterion to an observable response, UI state, status code, or persisted record.

Example:
- [ ] **Given** an authenticated editor with 500 selected rows, **when** they click Export CSV, **then** a download starts within 3 seconds containing a header row plus 500 UTF-8 rows.
- [ ] **Given** a read-only viewer, **when** they invoke the export endpoint directly, **then** the API returns HTTP `403` and logs zero export jobs.
- [ ] **Given** a transient storage timeout, **when** export generation fails, **then** the UI displays a retryable error message without losing the user's filter state.

## Non-Goals and Scope Discipline

Non-Goals protect delivery schedules by capturing explicit boundaries:

- Name plausible adjacent features stakeholders might assume are included (e.g., scheduled recurring exports, PDF rendering, custom column mapping).
- Explain briefly *why* each item is excluded (deferred to Phase 2, covered by another team, low ROI).
- Do not list absurd strawman non-goals ("We will not build a mobile game").

## Annotated Technical PRD Template

```markdown
# PRD: <Concise Feature Title>

**Status:** Draft | Ready | Blocked
**Owner:** <Name or Role>
**Last Updated:** <YYYY-MM-DD>

## Problem & Context
<2-4 concise sentences naming who is affected, current friction, and concrete evidence.>

## Goals & Success Metrics
- <Goal 1>: <Metric name> moves from <baseline> to <numeric target> within <window>.
- <Goal 2>: <Reliability/adoption/latency metric> stays <= / >= <numeric threshold>.

## Explicit Non-Goals
- <Excluded capability 1> (deferred to Phase 2 / out of scope).
- <Excluded capability 2> (handled by separate workflow).

## User Flows & Functional Requirements
1. <Primary user flow step-by-step.>
2. <Secondary flow or administrative action.>

## Acceptance Criteria
- [ ] Given <state>, when <action>, then <observable outcome>.
- [ ] Given <invalid/error state>, when <action>, then <safe failure outcome>.

## Edge Cases & Failure Modes
- **Empty state:** <expected behavior when zero items exist>.
- **Permissions / auth:** <expected behavior for unauthorized callers>.
- **Partial failure / timeout:** <retry, idempotency, or rollback behavior>.

## Rollout Plan & Monitoring
- Stage 1 (internal/canary): <cohort % and pass threshold>.
- Stage 2 (general availability): <go/no-go metrics and rollback trigger>.

## Open Questions
- None (all resolved before kickoff).
  - *Resolved:* <Decision> — <Owner>, <YYYY-MM-DD>.
```
