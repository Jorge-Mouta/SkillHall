---
name: project-charter-writer
description: "Authors and audits a one-page project charter that authorizes work with a named owning role, measurable outcome, explicit non-goals, decision rights, constraints, and exit criteria Use when starting a new project, re-authorizing a drifting one, or auditing a charter before kickoff so the team knows who can approve scope, budget, and cancellation Do not use for writing a feature PRD (route to writing/technical-prd-architect), hardening a single technical specification (route to code/spec-interview-planner), designing a role-to-role operational handoff (route to ops/process-handoff-designer), or running day-to-day critical-path execution (route to ops/rapid-project-delivery)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "project-charter,authorization,decision-rights,non-goals,exit-criteria"
  status: "VERIFIED"
---

# Project Charter Writer

A charter is an authorization contract, not a product description: if no named owner can approve scope or stop the work, the project is not authorized. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Requested outcome, sponsor or authorizing owner, and stated deadline or budget ceiling
- Existing briefs, PRDs, research notes, or prior decision records
- Known constraints, in-flight commitments, and the intended kickoff audience

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_authority` to locate named owners, approvers, and any stated budget or deadline ceilings in the supplied briefs.
- - `check_measurability` to test each stated outcome and exit criterion for a verifiable pass condition.
- - `diff_scope` to compare the charter against supplied PRDs or roadmaps for unowned additions and silent contradictions.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build an Authority Inventory: extract the sponsor, accountable owner, decision approvers, and any stated budget or date ceilings from supplied artifacts; mark any missing role `[UNRESOLVED]` rather than inventing a name.
2. Define the Outcome and Exit Criteria: write one measurable end state plus a short list of verifiable exit conditions with evidence sources; reject vague adjectives such as improved or better without a metric or test.
3. Write Explicit Non-Goals: list plausible work deliberately excluded from this project and name the neighboring artifact or team that owns it, so scope creep has an explicit refusal point.
4. Record Decision Rights: map who approves scope changes, budget use, technical trade-offs, and cancellation, plus the escalation path when approvers disagree.
5. Capture Constraints and Assumptions: state hard constraints (deadlines, compliance, staffing, platform boundaries) and link volatile assumptions to the project assumption and risk ledger.
6. Run the Charter Completeness Gate: check that every field has a named owner, locator, or explicit `[UNRESOLVED]` tag; flag `UNAUTHORIZED_CHARTER` when no accountable owner exists.
7. Emit the Sign-Off Packet: present the charter plus an open-questions list and the exact approvals required before kickoff; do not mark the project authorized until sign-off evidence is supplied.
8. Write the Audit Receipt: state overall status `AUTHORIZED`, `BLOCKED`, or `[UNRESOLVED]` with locators for each verified claim.

## STOP and escalation
- STOP and flag `UNAUTHORIZED_CHARTER` when no accountable owner or decision approver is named; do not draft a kickoff plan as if authorized.
- Never fabricate budget figures, sponsor names, deadlines, or approval evidence that are absent from supplied artifacts.
- If an outcome cannot be tied to a measurable exit condition, mark it `[UNRESOLVED]` and require an owner decision before proceeding.
- Do not approve scope changes, budget, or cancellation; the charter records authority, it does not exercise it.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Authority Inventory (sponsor, owner, approvers, ceilings, locators)
- One-page project charter (outcome, exit criteria, non-goals, decision rights, constraints)
- Open-questions and sign-off packet naming exact required approvals
- Charter audit receipt with `AUTHORIZED` / `BLOCKED` / `[UNRESOLVED]` and evidence locators
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
