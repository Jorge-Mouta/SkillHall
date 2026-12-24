---
name: build-definition-of-done-gate
description: "Converts work packages into machine-checkable definition-of-done gates with exact commands, expected outputs, evidence artifacts, and fail-closed criteria Use when turning a task graph or PRD acceptance criteria into executable per-slice gates, or auditing a done checklist that relies on subjective judgments Do not use for auditing an existing bloated release checklist for ceremony (route to ops/checklist-ceremony-auditor), writing feature acceptance criteria in a PRD (route to writing/technical-prd-architect), designing incident runbooks (route to ops/runbook-readiness-auditor), or actually running the build commands (route to ops/rapid-project-delivery)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "definition-of-done,acceptance-gates,verifiable-commands,evidence-artifacts,fail-closed"
  status: "VERIFIED"
---

# Build Definition of Done Gate

A slice is done only when a deterministic check produces the expected output and its evidence artifact; 'looks finished' is not a pass condition. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Task graph leaves, PRD acceptance criteria, or milestone gate criteria
- Available verifiers, test commands, and CI configuration
- Repository paths, artifact conventions, and sign-off rules

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `map_acceptance` to connect each acceptance criterion to one or more verifiable commands or evidence artifacts.
- - `specify_commands` to write exact commands, expected outputs, and failure conditions for each gate.
- - `check_fail_closed` to verify that missing or failed evidence blocks the done status rather than producing a pass.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory Acceptance Claims: extract every stated completion claim from the supplied task leaves, PRD, and milestone gates with source locators; flag subjective claims such as works well as `VAGUE_CRITERION`.
2. Bind Each Claim to a Check: specify the exact verifier command, expected output or exit condition, and evidence artifact (test log, generated report, signed review, catalog digest) that proves the claim.
3. Add Fail-Closed Rules: state that a missing command, skipped verifier, unparsed output, or timeout yields `GATE_FAILED` or `[UNRESOLVED]`, never a pass.
4. Define Scope of Evidence: record the exact paths, versions, or digests the evidence must cover so a green check on the wrong target cannot close the gate.
5. Check Separation of Duties: identify which gates require independent review or owner sign-off in addition to deterministic checks, and name the approving role.
6. Prune Non-Verifiable Steps: remove or rewrite ritual steps that produce no evidence, distinguishing mandatory safety gates from optional hygiene.
7. Run the Gate Definition Check: verify every leaf has a command or artifact, expected output, fail-closed condition, and named evidence owner; report `READY`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the DoD Gate Sheet: present the per-leaf gate table, fail-closed rules, evidence conventions, and audit receipt.

## STOP and escalation
- STOP and flag `VAGUE_CRITERION` when a completion claim has no deterministic check or named evidence artifact.
- Never mark a gate satisfied by an unrun command, a skipped verifier, or a log from a different revision.
- If a required verifier is unavailable, mark `[UNRESOLVED]` and require an owner-approved alternative before proceeding.
- Do not execute production commands or declare a slice done; define the gate and record actual results only when supplied.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Acceptance claim inventory with locators and `VAGUE_CRITERION` flags
- Per-leaf gate table (exact command, expected output, evidence artifact, owner)
- Fail-closed rules and evidence scope (paths, versions, digests)
- Gate definition receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
