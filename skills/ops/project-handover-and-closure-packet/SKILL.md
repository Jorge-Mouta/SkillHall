---
name: project-handover-and-closure-packet
description: "Assembles a delivery-to-operations handover and project closure packet with asset inventory, known limitations, open issues, owner acceptance, and archived decisions Use when closing a project and transferring ownership to operations, support, or maintenance, or auditing whether a handover is complete before closing the charter Do not use for designing a role-to-role operational handoff process (route to ops/process-handoff-designer), compacting an active incident channel for a shift change (route to ops/incident-handoff-compactor), planning customer-facing onboarding (route to ops/customer-onboarding-planner), or writing a project retrospective (route to ops/project-retrospective-decision-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "project-handover,closure-packet,asset-inventory,owner-acceptance,open-issues"
  status: "VERIFIED"
---

# Project Handover and Closure Packet

A project is not closed when the code ships; it is closed when a named receiving owner accepts the assets, limits, runbooks, and residual issues. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Charter exit criteria, acceptance sign-off packet, and delivered artifact inventory
- Runbooks, documentation, support triage rules, and known limitations
- Open issues, deferred work, decision log, and named receiving owner

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `inventory_assets` to list delivered artifacts, repositories, dashboards, runbooks, and docs with locators.
- - `collect_residuals` to gather known limitations, open issues, deferred work, and support handoff rules.
- - `check_acceptance` to verify a named receiving owner and explicit acceptance evidence for every transferred asset.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Anchor to Charter Exit Criteria: list the authorized outcome and exit conditions with evidence locators; flag any unmet condition `UNMET_EXIT_CRITERION`.
2. Build the Asset Inventory: enumerate delivered artifacts, repositories, runbooks, dashboards, documentation, and access requirements with exact locators and version or digest.
3. Document Known Limitations and Residual Issues: list every known limitation, open issue with owner and SLA, and deferred work item with reconsideration trigger; never hide residuals to make closure look clean.
4. Verify Operational Readiness: check that runbooks, monitoring alerts, support triage rules, and rollback references exist for the delivered system; flag `MISSING_OPS_READINESS`.
5. Confirm Receiving Owner Acceptance: name the receiving operations or support owner and record signed acceptance evidence with date and revision; flag `UNACCEPTED_HANDOVER`.
6. Archive Decision and Evidence Trail: bundle the charter, ADRs, decision log entries, acceptance sign-offs, and key evidence locators into a closure index.
7. Run the Closure Gate: verify exit criteria, asset inventory, residuals, ops readiness, and receiving owner acceptance; report `CLOSED`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the Closure Packet: present the asset table, residual list, ops readiness checklist, acceptance receipt, and closure index.

## STOP and escalation
- STOP and flag `UNACCEPTED_HANDOVER` when no named receiving owner has signed acceptance; do not close the charter.
- Never declare a project closed while an authorized exit criterion remains unmet or `UNMET_EXIT_CRITERION` is present.
- Do not hide open issues, known limitations, or deferred work; every residual requires an owner and next step.
- If no receiving owner is named, mark `[UNRESOLVED]` and emit `[ESCALATE]` rather than assigning ownership silently.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Charter exit-criteria check and delivered asset inventory with locators and digests
- Known limitations, open issues, and deferred work register with owners
- Operational readiness checklist and receiving owner acceptance receipt
- Closure index and packet status (`CLOSED` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
