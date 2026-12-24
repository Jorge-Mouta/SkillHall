---
name: feature-flag-lifecycle-auditor
description: "Audits feature-flag definitions, defaults, kill-switch paths, and cleanup debt to find dead toggles, unsafe defaults, and flags that cannot actually stop a failing feature Use when reviewing feature flags or experiment toggles in code and config before a rollout, incident, or cleanup sprint and needing evidence that defaults are safe, kill switches work independently, and stale flags get retired Do not use for comparing declared versus observed environment configuration drift (route to ops/config-drift-auditor), planning deployment rollback (route to ops/release-rollback-planner), auditing CI or infrastructure config security (route to ops/infra-ci-auditor), or writing metric definitions (route to data/metric-definition-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "feature-flags,kill-switch,flag-debt,rollout-safety,cleanup-register"
  status: "VERIFIED"
---

# Feature Flag Lifecycle Auditor

A flag is an operational control only if its default is safe, its off-path is reachable without redeploying, and someone can delete it later; audit all three, not just whether the flag exists. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Flag registry or flag names plus code references (definition sites, evaluation sites, default values)
- Config files, environment defaults, and rollout or experiment notes
- Owner assignments and incident history if supplied

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `map_flag_references` to enumerate every definition and evaluation site of each flag across supplied code and config.
- - `trace_defaults` to trace code-level and config-level defaults for each flag and resolve conflicts.
- - `audit_lifecycle` to classify each flag by lifecycle stage and cleanup eligibility.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build the Flag Inventory: list every flag with definition site, evaluation sites, code default, config default, owner, and intended stage (`permanent_ops_kill_switch`, `temporary_rollout`, `experiment`, or `unknown`); mark missing owners `[UNRESOLVED]`.
2. Check Default Safety: verify each flag code default is safe (off or conservative) and config cannot silently enable it in production without an explicit rollout; flag `UNSAFE_DEFAULT` when code defaults to on or `UNKNOWN_DEFAULT` when the default cannot be resolved.
3. Check Kill-Switch Independence: verify a failing feature can be disabled by flipping the flag alone without a code deploy and that the off-path does not call the same failing code path as the on-path; flag `KILL_SWITCH_BYPASSED` or `NO_KILL_SWITCH`.
4. Find Dead and Stale Flags: detect flags defined but never evaluated (`DEAD_FLAG`), flags that always evaluate true or false at every call site (`HARDCODED_FLAG`), temporary rollout flags past their stated expiry or marked complete (`STALE_ROLLOUT_FLAG`), and duplicate flags controlling the same branch (`DUPLICATE_FLAG_CONTROL`).
5. Check Coupling and Removal Blockers: list removal blockers (test references, analytics events, external config dependencies) and flags that gate multiple unrelated features (`MULTI_PURPOSE_FLAG`); classify each flag as `KEEP`, `RETIRE_NOW`, or `RETIRE_AFTER_DEPENDENCY_REMOVAL`.
6. Produce the Lifecycle Register: table with flag name, stage, code default, config default, evaluation sites, kill-switch verdict, lifecycle finding, owner, and cleanup action; require owner confirmation before deleting any flag from production config.
7. Emit the Verification Receipt: confirm every flag in the supplied inventory appears once with status `SAFE`, `AT_RISK`, or `[UNRESOLVED]`; do not claim runtime behavior beyond supplied code and config evidence.

## STOP and escalation
- STOP before recommending deletion of any flag that still has active evaluation sites or external config references; classify it for dependency removal first.
- Never claim a kill switch works without tracing the off-path in code and config.
- Do not modify production flag values or delete flags; emit audit findings and require owner confirmation.
- If code or config for a flag is not supplied, mark its default and kill-switch verdict `[UNRESOLVED]`.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Flag Inventory (name, definition site, evaluation sites, code default, config default, owner, stage)
- Default and kill-switch verdicts (`UNSAFE_DEFAULT`, `UNKNOWN_DEFAULT`, `KILL_SWITCH_BYPASSED`, `NO_KILL_SWITCH`)
- Lifecycle findings (`DEAD_FLAG`, `HARDCODED_FLAG`, `STALE_ROLLOUT_FLAG`, `DUPLICATE_FLAG_CONTROL`, `MULTI_PURPOSE_FLAG`)
- Cleanup register (`KEEP` / `RETIRE_NOW` / `RETIRE_AFTER_DEPENDENCY_REMOVAL`) and verification receipt with `SAFE` / `AT_RISK` / `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only a flag registry is supplied without code or config, audit inventory completeness and mark default and kill-switch verdicts `[UNRESOLVED]`.
- If expiry dates for temporary rollout flags are missing, flag them for owner-supplied dates instead of guessing staleness.
- If evaluation sites are behind generated code or dynamic lookup, list unresolved reference paths as `[UNRESOLVED]`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
