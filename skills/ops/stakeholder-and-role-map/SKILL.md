---
name: stakeholder-and-role-map
description: "Maps project stakeholders and decision roles with influence, responsibility, communication needs, and an explicit escalation path Use when kicking off a project with multiple teams, resolving duplicate approvals or unowned decisions, or auditing a role map before delegating work Do not use for designing a human operational handoff between shifts (route to ops/process-handoff-designer), writing a project charter (route to ops/project-charter-writer), running external launch communications (route to ops/product-launch-communications), or planning internal meeting cadence and agendas (route to ops/communication-and-meeting-cadence-planner)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "stakeholders,raci,decision-rights,escalation-path,communication-needs"
  status: "VERIFIED"
---

# Stakeholder and Role Map

A stakeholder map is a decision-routing artifact: every material decision needs one accountable role, and every affected group needs a stated communication channel. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Project charter or brief with named sponsor and owner
- Team roster, participating departments, and external counterparties
- Known approval gates, review forums, and current escalation complaints

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `collect_roles` to extract named people, teams, and stated responsibilities from supplied rosters and briefs.
- - `classify_influence` to assign influence, interest, and decision authority per role with the supporting locator.
- - `check_coverage` to detect decisions with zero or multiple accountable owners and stakeholders with no communication channel.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build a Stakeholder Inventory: list every named person, team, and external party from supplied artifacts with their role and source locator; mark inferred roles `[UNRESOLVED]` until confirmed.
2. Classify Influence and Interest: assign high, medium, or low influence and interest with a one-line rationale and evidence locator for each stakeholder.
3. Assign Decision Roles: for each material decision (scope, architecture, budget, schedule, release, cancellation), name exactly one accountable role and list consulted and informed roles; flag `DUPLICATE_ACCOUNTABILITY` or `ORPHAN_DECISION`.
4. Map Communication Needs: record what each stakeholder group needs to see, at what cadence, and through which channel, separating internal delivery status from external announcements.
5. Define the Escalation Path: specify the ordered chain for blocked decisions, disagreement between approvers, and risk acceptance, including maximum time before escalation.
6. Check Conflicts and Bottlenecks: identify single-person approval bottlenecks, conflicting authority claims, and teams with high impact but no seat in decisions; tag `BOTTLENECK_RISK`.
7. Emit the Role Map: present the inventory, influence matrix, decision-rights table, communication matrix, and escalation ladder with owner confirmations marked `PENDING` until signed.
8. Write the Audit Receipt: summarize overall status `READY`, `BLOCKED`, or `[UNRESOLVED]` with every unverified role locator.

## STOP and escalation
- STOP and flag `ORPHAN_DECISION` when a material decision has no accountable role; do not default accountability to the project owner without approval.
- Never invent stakeholder names, titles, or approval authority absent from supplied artifacts.
- Do not exercise decision authority or send communications; produce the map and escalation path only.
- If two roles claim the same approval right, flag `DUPLICATE_ACCOUNTABILITY` and require an owner resolution before kickoff.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Stakeholder inventory with influence, interest, and locators
- Decision-rights table (one accountable role per decision, plus consulted and informed)
- Communication needs matrix and ordered escalation ladder
- Role map audit receipt with `READY` / `BLOCKED` / `[UNRESOLVED]` and bottleneck flags
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
