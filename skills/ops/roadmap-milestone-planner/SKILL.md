---
name: roadmap-milestone-planner
description: "Plans and audits a multi-milestone roadmap with verifiable gate criteria, cross-workstream dependency edges, and an explicit deferral lane Use when sequencing several milestones or releases across workstreams, negotiating what ships later, or auditing a roadmap for invisible dependencies and gates that cannot be verified Do not use for finishing one multi-component project along its critical path (route to ops/rapid-project-delivery), decomposing a single milestone into tasks (route to ops/work-breakdown-and-task-graph), writing a content editorial calendar (route to ops/editorial-calendar-planner), or setting technical SEO schedules (route to ops/link-integrity-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "roadmap,milestones,dependency-edges,deferral-lane,gate-criteria"
  status: "VERIFIED"
---

# Roadmap Milestone Planner

A roadmap is a sequence of gates, not a list of dates: each milestone must state what evidence closes it, what it blocks, and what was deliberately deferred. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Authorized charter, scope baseline, and candidate milestones or release targets
- Cross-workstream dependencies, team capacity windows, and known external dates
- Deferred or rejected candidate work with rationale if available

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_milestones` to list candidate milestones, target dates, and stated deliverables from supplied plans.
- - `build_dependency_graph` to map blocking and blocking-on edges between milestones and workstreams.
- - `check_gate_verifiability` to test whether each milestone has a concrete pass condition and evidence locator.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory Candidate Milestones: extract each milestone, owner, target date, and stated deliverable with its source locator; mark dates without a locator `[UNRESOLVED]`.
2. Define Gate Criteria: for each milestone write the verifiable pass condition and the evidence artifact that proves it (test report, signed approval, published release); reject milestone labels with no pass condition as `VAGUE_GATE`.
3. Map Dependency Edges: record blocking and blocked-by relationships between milestones and across workstreams; detect cycles and flag `DEPENDENCY_CYCLE`.
4. Compute the Critical Sequence: identify the longest dependency chain and the earliest feasible dates implied by dependencies, separating them from desired dates; flag `INFEASIBLE_DATE` where the target precedes a blocker.
5. Build the Explicit Deferral Lane: list requested work pushed beyond this roadmap with the reason, owner, and reconsideration trigger; never leave deferred work silently implied.
6. Reconcile Capacity Windows: compare milestone loads against supplied staffing or freeze windows, flagging `CAPACITY_CONFLICT` where parallel work exceeds stated capacity.
7. Emit the Roadmap: present the ordered milestone table, gate criteria, dependency graph, deferral lane, and baseline-versus-current change log.
8. Write the Audit Receipt: state `READY`, `BLOCKED`, or `[UNRESOLVED]` with every cycle, infeasible date, and unverified gate listed.

## STOP and escalation
- STOP and flag `DEPENDENCY_CYCLE` when milestones block each other in a loop; do not compute dates until an owner breaks the cycle.
- Never present a target date as committed when a blocking milestone has no verified gate or an earlier prerequisite misses its date.
- If capacity data is absent, mark feasibility `[UNRESOLVED]` rather than assuming unlimited parallelism.
- Do not silently drop deferred work; every deferred item requires a reason and a reconsideration trigger.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Milestone inventory with owners, target dates, and locators
- Gate criteria table with verifiable pass conditions and evidence artifacts
- Cross-workstream dependency graph, critical sequence, and feasibility flags
- Explicit deferral lane and roadmap audit receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
