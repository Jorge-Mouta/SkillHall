---
name: project-retrospective-decision-auditor
description: "Audits a completed project against charter outcome, estimates, assumptions, scope changes, and observed evidence, producing owner-bound process actions Use when closing a project and extracting reusable decisions and process improvements, or auditing a retrospective draft for vague lessons and missing owners Do not use for writing a blameless engineering incident postmortem with TTD/TTM/TTR metrics (route to ops/incident-postmortem-writer), reconciling in-flight progress before delivery (route to ops/project-build-progress-reconciler), assembling a handover packet (route to ops/project-handover-and-closure-packet), or evaluating employee performance."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "project-retrospective,estimate-vs-actual,decision-audit,owner-bound-actions,blameless"
  status: "VERIFIED"
---

# Project Retrospective Decision Auditor

A retrospective compares the original authorization and estimates against observed evidence, then converts each deviation into a specific, owner-bound process change — without blame or vague lessons. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Original charter, roadmap baseline, estimates, assumptions, risks, and budget plan
- Approved scope changes, observed actuals, gate evidence, and issue log
- Handover and closure packet, plus any draft retrospective notes

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `load_baseline` to extract the original charter outcome, estimates, assumptions, and baseline dates.
- - `compare_actuals` to align observed actuals, scope changes, and gate evidence against the baseline.
- - `extract_actions` to turn each material deviation into an owner-bound, verifiable process action.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Load the Original Baseline: record the charter outcome, exit criteria, low/likely/high estimates, assumptions, risk ledger, and baseline dates with locators.
2. Collect Observed Actuals: list delivered scope, actual effort, dates, budget use, closed gates, open residuals, and approved scope changes with evidence locators.
3. Compare Outcome vs Charter: state whether each exit criterion was met, partially met, or unmet with evidence; separate delivered value from process quality.
4. Reconcile Estimates and Assumptions: compare actual effort against the low/likely/high range and mark each assumption `VERIFIED`, `FALSIFIED`, or `[UNRESOLVED]` with its falsification signal.
5. Trace Scope Changes and Decisions: list approved changes, their deltas, and major decisions with rationale and supersession; identify which decisions held up and which were reversed.
6. Derive Blameless Root Causes: for each material deviation, name the system or process cause (missing signal, unpriced dependency, unclear ownership) and avoid attributing blame to individuals.
7. Write Owner-Bound Actions: convert each root cause into a concrete process action with a named owner, due date, and verification criterion; flag `VAGUE_ACTION` for lessons like communicate better.
8. Emit the Retrospective Receipt: present the baseline-versus-actual table, assumption outcomes, decision audit, action register, and completeness status `READY` / `BLOCKED` / `[UNRESOLVED]`.

## STOP and escalation
- STOP and flag `VAGUE_ACTION` when a proposed lesson has no owner, due date, or verifiable change.
- Never fabricate actual effort, dates, or budget numbers absent from supplied evidence.
- Do not use the retrospective to evaluate or blame individuals; keep findings anchored to process and decision evidence.
- If the original baseline is missing, mark comparison `[UNRESOLVED]` rather than reconstructing a convenient baseline.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Baseline-versus-actual table (outcome, effort, dates, budget, gates, locators)
- Assumption outcome table (`VERIFIED` / `FALSIFIED` / `[UNRESOLVED]`) and scope-change decision audit
- Blameless process root causes for material deviations
- Owner-bound action register with due dates and receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
