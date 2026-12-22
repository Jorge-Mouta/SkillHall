---
name: editorial-calendar-planner
description: "Use when planning a practical multi-channel content editorial calendar with content pillars, dates, owners, dependencies, reuse, approval gates, and channel metrics. Do not use for overall product launch strategy, paid-media buying, or press outreach; it schedules content work and approvals only."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "editorial-calendar,content-ops,multi-channel,content-reuse,approval-workflow"
  status: "VERIFIED"
---

# Editorial Calendar Planner

Build a capacity-aware content calendar with owners, dependencies, reuse, approvals, and metrics. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Channels, cadence, and date range
- Audience segments or content pillars if already defined
- Team roles, capacity, and approvers
- Existing or planned assets, launch dates, and dependencies

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Confirm channels, date range, cadence, and team capacity; if some are missing, state assumptions and use a provisional two-channel calendar.
2. Define or inherit three to five content pillars tied to audience questions and journey stage; label pillars as proposed if not approved.
3. Lay out each item with date, channel, format, working title, owner, status, dependency, and approval gate.
4. Plan reuse explicitly so one anchor asset feeds derivative posts or emails with separate publish dates and owners; avoid copying without adaptation.
5. Sequence approvals and dependencies before publish dates and flag bottlenecks where one reviewer blocks multiple items.
6. Assign one primary metric per channel or item such as qualified visits, newsletter clicks, or demo requests, plus a review checkpoint; do not promise results.
7. Verify no owner is overbooked beyond stated capacity, no item lacks an approver, and all dates respect dependencies; adjust or mark provisional.

## STOP and escalation

- If channels or cadence are missing, produce a provisional calendar with explicit assumptions rather than blocking.
- Stop when asked to create overall launch strategy, set pricing, or contact media; keep the calendar scope.
- If capacity is unknown, mark owners as TBD and cap the plan to a minimum viable cadence.

## Output contract

- Calendar table with date, channel, format, title, owner, status, dependency, approver, and metric
- Content pillars and reuse map
- Approval and dependency risk list with mitigations
- Assumptions, TBD owners, and review checkpoints

## Degraded-mode fallback

- Deliver a provisional four-week calendar for two channels with TBD owners and a capacity-check list.
- If pillars are missing, propose three evidence-light pillars and mark them for validation.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
