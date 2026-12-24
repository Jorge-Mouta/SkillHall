---
name: work-breakdown-and-task-graph
description: "Decomposes authorized scope into an acyclic task graph with single owners, blocking edges, and verifiable leaf exit evidence Use when turning a charter, PRD, or milestone into assignable work packages, preparing bounded slices for delegation, or auditing a task list for hidden blocking edges and unowned leaves Do not use for delegating already-scoped tasks to worker agents (route to ops/worker-task-delegator), sequencing project-level milestones (route to ops/roadmap-milestone-planner), hardening a technical feature spec (route to code/spec-interview-planner), or designing a software module architecture (route to code/modular-architecture-designer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "work-breakdown,task-graph,dependency-edges,leaf-exit-evidence,delegation-input"
  status: "VERIFIED"
---

# Work Breakdown and Task Graph

Every leaf task must have one owner, a blocking-edge list, and a pass condition a verifier can check; otherwise it is a wish, not a work package. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Authorized scope, charter, PRD, or milestone gate criteria
- Team or worker capacity and any ownership constraints
- Existing repository or artifact inventory to anchor task locators

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_deliverables` to list concrete deliverables implied by the supplied scope and gate criteria.
- - `graph_edges` to produce parent-child and blocking edges between task leaves.
- - `check_leaf_exit` to verify each leaf has one owner, a pass condition, and an evidence artifact.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Anchor to Scope Baseline: list the authorized deliverables and the milestone gate each task graph must satisfy; flag any task with no baseline anchor `UNLINKED_TASK`.
2. Decompose into Work Packages: split each deliverable into parent packages and leaf tasks small enough to finish and verify independently, stopping at the first level where an exit condition is testable.
3. Assign One Owner per Leaf: name one accountable role or worker per leaf and list consulted roles; flag `MULTI_OWNER_LEAF` or `UNOWNED_LEAF`.
4. Record Blocking Edges: specify which leaves must pass before each dependent leaf can start, separating hard technical blockers from soft ordering preferences; flag `DEPENDENCY_CYCLE` on any loop.
5. Define Leaf Exit Evidence: for each leaf write the concrete pass condition and the evidence artifact (test command, diff, signed review, generated file) that closes it.
6. Compute Parallelizable Slices: identify the maximal independent leaves that can be delegated without overlapping writes to the same files or artifacts.
7. Run the Graph Gate: verify acyclicity, single ownership, baseline linkage, and leaf exit evidence for every node; report `READY`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the Task Graph: provide the parent-child tree, adjacency list of blocking edges, parallel slice groups, and an owner-assignment checklist.

## STOP and escalation
- STOP and flag `DEPENDENCY_CYCLE` when blocking edges form a loop; do not propose execution order until an owner breaks it.
- Never split a task into leaves that lack verifiable exit evidence just to make the graph look granular.
- If no owner is supplied for a leaf, mark `UNOWNED_LEAF` and `[UNRESOLVED]`; do not auto-assign it to the requester.
- Do not start executing tasks or delegating work; produce the graph only.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Parent-child work package tree anchored to scope baseline
- Leaf table with single owner, pass condition, and evidence artifact
- Blocking-edge adjacency list, cycle check, and parallelizable slice groups
- Task graph audit receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
