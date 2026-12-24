---
name: acceptance-signoff-and-cutover-planner
description: "Produces a fail-closed go/no-go acceptance and cutover plan with UAT sign-off evidence, freeze window, cutover sequence, and rollback triggers Use when preparing to hand a finished build to users or production, collecting acceptance sign-offs, or auditing a cutover plan before executing a high-impact release Do not use for planning rollback runbooks and canary criteria alone (route to ops/release-rollback-planner), verifying post-deploy traffic health (route to ops/deployment-health-verifier), assembling a public changelog (route to writing/changelog-release-notes), or preparing a GitHub Release asset (route to ops/github-release-publisher)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "acceptance-signoff,go-no-go,cutover-plan,freeze-window,rollback-triggers"
  status: "VERIFIED"
---

# Acceptance Sign-Off and Cutover Planner

Go/no-go is an evidence gate, not a vote: acceptance criteria, sign-off owners, cutover steps, and rollback triggers must all be named before the freeze window opens. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Charter exit criteria, PRD acceptance criteria, and milestone gate evidence
- UAT results, known open issues, and release readiness reports
- Staged rollout or rollback plan and named approval owners

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `collect_acceptance` to gather UAT results, gate evidence, and named sign-off owners.
- - `sequence_cutover` to order pre-freeze checks, migration or switch steps, verification probes, and rollback points.
- - `check_go_no_go` to verify every failing criterion blocks the release rather than being waived silently.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Anchor to Exit Criteria: list the charter and PRD acceptance conditions with their evidence locators; mark any criterion without a supplied artifact `[UNRESOLVED]`.
2. Collect Sign-Off Evidence: for each acceptance owner (product, security, operations, support), record whether signed evidence exists, its date, and the exact revision or digest it covers.
3. Inventory Open Blockers: list unresolved issues and blockers from the issue log that affect the release and state whether each blocks go-live or is explicitly accepted by an owner.
4. Define the Freeze Window: specify the change-freeze start, permitted emergency changes, and who can authorize an unfreeze.
5. Sequence the Cutover: write ordered steps with owner, expected output, verification probe, and rollback point for each step, including data migration or DNS switches if supplied.
6. Set Rollback Triggers: define measurable fail conditions (health probe failure, error-rate threshold, parity mismatch) and the exact rollback command or runbook reference with a named decision owner.
7. Produce the Go/No-Go Packet: state `GO`, `NO_GO`, or `[UNRESOLVED]` derived solely from supplied evidence, with any waiver marked `WAIVER_PENDING_OWNER` and never silently applied.
8. Emit the Cutover Plan: deliver the acceptance matrix, freeze window, ordered cutover table, rollback triggers, and sign-off receipt.

## STOP and escalation
- STOP and flag `NO_GO` when any critical acceptance criterion lacks signed evidence or a critical-path blocker remains open.
- Never waive a failed safety or acceptance criterion on your own; mark `WAIVER_PENDING_OWNER` and escalate to the named approver.
- Do not execute cutover steps, migrations, or rollback commands; produce the plan and decision packet only.
- If rollback triggers or a rollback runbook are absent, mark `NO_GO` until the named owner supplies them.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Acceptance matrix (criterion, owner, evidence locator, revision, sign-off status)
- Open blocker inventory and waiver status (`WAIVER_PENDING_OWNER` where applicable)
- Freeze window and ordered cutover table with verification probes and rollback points
- Go/no-go decision packet (`GO` / `NO_GO` / `[UNRESOLVED]`) and rollback trigger list
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
