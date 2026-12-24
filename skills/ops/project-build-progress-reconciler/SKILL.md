---
name: project-build-progress-reconciler
description: "Reconciles reported project progress against observed commits, closed definition-of-done gates, CI results, and issue logs, flagging vapor progress and critical-path drift Use when preparing a status report, auditing a claim that a milestone is nearly done, or detecting silent slippage before it reaches the deadline Do not use for driving critical-path execution of a multi-component project (route to ops/rapid-project-delivery), auditing artifact provenance for a release (route to ops/artifact-provenance-auditor), verifying post-deploy traffic health (route to ops/deployment-health-verifier), or triaging individual issues (route to ops/issue-and-blocker-triage)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "progress-reconciliation,evidence-backed-status,critical-path-drift,vapor-progress,status-audit"
  status: "VERIFIED"
---

# Project Build Progress Reconciler

Reported percent complete is not evidence: progress is the count of verifiable gates closed on the current revision along the critical path. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Baseline task graph, roadmap milestone gates, and current status report
- Observed evidence: commits, CI logs, gate evidence artifacts, and review approvals
- Issue and blocker log plus current revision or digest

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `collect_evidence` to gather commits, CI results, gate artifacts, and issue status with revision locators.
- - `reconcile_gates` to compare each claimed completed item against its closed definition-of-done gate.
- - `compute_drift` to measure critical-path slippage and identify work with no verifiable evidence.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Snapshot the Baseline: record the current milestone gates, critical-path leaves, and claimed percent complete or status from the supplied report with locators.
2. Collect Observed Evidence: list commits, CI results, gate evidence artifacts, review approvals, and issue closure records with revision digests; mark missing evidence `[UNRESOLVED]`.
3. Reconcile Each Completion Claim: compare claimed done items against the definition-of-done gate for each leaf; label `EVIDENCE_BACKED`, `PARTIAL`, or `VAPOR_PROGRESS` when no gate artifact exists.
4. Check Revision Alignment: confirm evidence artifacts cover the current revision or digest; flag `STALE_EVIDENCE` for logs from earlier revisions.
5. Measure Critical-Path Drift: identify which critical-path leaves remain open, which blockers affect them, and how many checkpoints have slipped since the baseline.
6. Audit Non-Critical Activity: note work completed off the critical path separately so busy-looking activity is not mistaken for milestone progress.
7. Compute Honest Status: state done, in-progress, and blocked counts derived only from verified gates, and compare them to the reported status with an explicit delta.
8. Emit the Reconciliation Receipt: present the claim-versus-evidence table, drift summary, and overall status `ON_TRACK`, `AT_RISK`, `OFF_TRACK`, or `[UNRESOLVED]`.

## STOP and escalation
- STOP and flag `VAPOR_PROGRESS` when a claimed completed item has no closed gate evidence on the current revision.
- Never repeat a reported percent complete as fact without reconciling it against observed gate evidence.
- If evidence locators or revision digests are absent, mark status `[UNRESOLVED]` instead of assuming the report is accurate.
- Do not update the baseline, reassign owners, or approve a revised date; report the measured drift for the decision owner.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Baseline and observed-evidence snapshot with revision digests
- Claim-versus-evidence table (`EVIDENCE_BACKED` / `PARTIAL` / `VAPOR_PROGRESS` / `STALE_EVIDENCE`)
- Critical-path drift summary and off-critical-path activity note
- Honest status receipt (`ON_TRACK` / `AT_RISK` / `OFF_TRACK` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
