---
name: scope-change-impact-assessor
description: "Assesses scope change requests against charter, roadmap, task graph, estimates, risks, and budget, producing an approve, defer, or reject decision packet Use when a stakeholder requests new or changed work mid-project and the team needs the full schedule, effort, budget, and risk delta before deciding Do not use for managing infrastructure configuration drift (route to ops/config-drift-auditor), auditing software dependency changes (route to code/dependency-risk-reviewer), planning a deploy rollback (route to ops/release-rollback-planner), or writing the original charter (route to ops/project-charter-writer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "scope-change,impact-analysis,decision-packet,baseline-delta,approval-owner"
  status: "VERIFIED"
---

# Scope Change Impact Assessor

A scope change is never free: it moves at least one of schedule, effort, budget, risk, or something explicitly deferred, and the decision owner must see that delta before saying yes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Change request description, requester, and stated reason
- Approved baseline: charter, roadmap, task graph, estimates, budget, and risk ledger
- Decision rights map naming the scope and budget approvers

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `diff_baseline` to compare the requested change against the approved charter, roadmap, and task graph.
- - `trace_impact` to propagate the change into affected tasks, milestones, estimates, budget, and risks.
- - `build_decision_packet` to assemble approve, defer, and reject options with explicit trade-offs and approval owner.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Log the Change Request: record ID, requester, date, requested behavior, stated reason, and source locator; mark missing justification `[UNRESOLVED]`.
2. Check Authorization Baseline: compare the request to the charter outcome and non-goals; flag `NON_GOAL_CONFLICT` if it contradicts an explicit non-goal and `UNOWNED_SCOPE_CREEP` if it was added without a request record.
3. Map Affected Artifacts: list every task, milestone gate, dependency edge, estimate, budget line, and assumption or risk entry the change touches, with locators.
4. Compute Trade-Off Deltas: state the effort range delta, milestone date or gate impact, budget headroom impact, and new or falsified risks; if inputs are missing, mark the delta `[UNRESOLVED]` rather than claiming zero impact.
5. Identify Displacement Options: specify what comparable work must be deferred, removed, or re-scoped to absorb the request without breaching the approved ceiling or target date.
6. Prepare Decision Options: present approve-with-displacement, defer-with-trigger, and reject options, each with its consequences and the exact approval owner required.
7. Run the Impact Gate: verify that every claimed delta traces to an artifact and that the approval owner is named; report `PACKET_READY`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the Decision Packet: deliver the change log entry, impact table, displacement options, and a recommendation marked `PENDING_OWNER_DECISION` until approved.

## STOP and escalation
- STOP and flag `NON_GOAL_CONFLICT` when the request contradicts an explicit charter non-goal; require a charter revision or rejection.
- Never claim zero impact without tracing every affected task, milestone, estimate, and risk.
- If the scope or budget approver is unnamed, mark `BLOCKED` and emit `[ESCALATE]` instead of recommending approval.
- Do not approve, reject, or implement the change; produce the decision packet only.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Change request log entry (ID, requester, rationale, locator)
- Baseline conflict findings and affected-artifact impact table
- Effort, schedule, budget, and risk deltas with displacement options
- Approve / defer / reject decision packet marked `PENDING_OWNER_DECISION` with approval owner
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
