---
name: runbook-readiness-auditor
description: "Audits incident response and operational maintenance runbooks for missing preconditions, ambiguous steps, absent verification signals, and unpaired rollback or abort criteria Use when before publishing or relying on a runbook during a real incident, deploy freeze, or on-call rotation, you need to test whether a tired operator can execute it safely Do not use for executing the runbook commands against production systems, writing vendor contract SLAs, or authoring a brand-new domain software skill package (route to core/agnostic-skill-authoring)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "runbook-audit,operational-readiness,abort-criteria,pre-flight-checks,rollback-pairing"
  status: "VERIFIED"
---

# Runbook Readiness Auditor

Borrow the falsifiable-contract discipline of portable skill authoring and apply it to human operational runbooks: every step needs preconditions, exact action, verification signal, and an abort path. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Runbook document text (Markdown/wiki export) with step numbers and commands
- Target environment description (production/staging, cloud/self-hosted, required access roles)
- Incident or maintenance scenario the runbook addresses and expected RTO objective
- Known tool access or change-management approval gates required in the environment

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the runbook readiness report to a declared Markdown path when requested.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Check runbook header metadata: named runbook owner role, last-verified test date (flag unverified runs > 6 months old as `STALE_UNVERIFIED` tagged review-age), applicable environment scope (prod vs staging — flag runbooks with ambiguous prod/staging targeting on destructive commands as `ENV_SCOPE_AMBIGUOUS`), prerequisites list (access permissions, VPN/bastion, specific tools and versions, open change ticket requirement), and declared RTO/time budget.
2. Convert every numbered step into a Contract Table row with four mandatory columns: Preconditions to check BEFORE running step, Action (exact command/UI path or named console screen), Success Verification Signal (expected command exit code, log string, metric threshold, or dashboard state proving step worked), and Failure / Abort action if verification fails.
3. Audit command specificity: flag steps containing vague prose (`restart the service appropriately`, `delete old logs`, `scale down as needed`) without target resource name/namespace, parameter values, or time unit as `AMBIGUOUS_ACTION`; flag copy-paste commands containing unbound placeholders (`<host>`, `$VAR`) without pre-step assignment/verification of that variable (`EMPTY_VAR_RISK` — commands like `rm -rf $DIR/` when `$DIR` is unset expand to dangerous root path — flag `UNBOUND_VARIABLE_DESTRUCTION` with high severity!).
4. Pair every state-changing or destructive step (delete, restart, failover, config write, DNS cutover) with a documented rollback/reversal step OR explicitly labeled irreversible action with point-of-no-return confirmation gate (`ROLLBACK_UNPAIRED` if missing; never let an operator discover irreversibility mid-incident).
5. Audit blast-radius verification steps: for any multi-node or shared-resource operation check whether runbook specifies canary/batch size and soak wait (e.g., 1 node first, observe metric for 5 minutes before remaining nodes — mark thresholds as supplied or `[PROPOSED-THRESHOLD]` if absent), and flag global simultaneous restarts without rolling/batch order.
6. Check escalation and decision-gate timing: verify runbook states when to stop troubleshooting and escalate to whom (on-call incident commander, database owner, vendor support case info) with time-box threshold (e.g., escalate if not resolved within 30 minutes of start) and explicit evidence to attach (trace IDs, error logs, timestamps UTC).
7. Compute Readiness Score by blockers count (not vague percentage feel): count `CRITICAL` gaps (unbound variable destructive command, irreversible step with no gate, prod/staging ambiguity on destructive action, zero abort/verification on database mutation) and `MAJOR` gaps (missing access preconditions, vague action, stale untested commands, missing escalation timebox) -> readiness verdict `READY_FOR_REVIEW` only when 0 CRITICAL, `NOT_READY_CRITICAL` when any CRITICAL > 0, `CONDITIONAL_NEEDS_REVISION` for MAJOR gaps.

## STOP and escalation
- STOP before executing any command in the runbook — this is a static readiness audit, never a live runner.
- Never test a destructive step on staging yourself or promise a runbook is safe without an actual operator test — mark operational safety unproven until tabletop or staging drill performed.
- STOP if runbook text is truncated mid-step so preconditions or rollback steps are missing — mark affected steps `[UNRESOLVED]` and block readiness certification.
- ESCALATE via `[ESCALATE]` when runbook contains `UNBOUND_VARIABLE_DESTRUCTION` on a delete/format command.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Readiness Verdict header (`NOT_READY_CRITICAL` / `CONDITIONAL_NEEDS_REVISION` / `READY_FOR_REVIEW` plus counts of CRITICAL and MAJOR findings)
- Step Contract Audit Table (step #, precondition status, action clarity tag, verification signal, rollback/abort pairing status, severity)
- Critical Hazards section (`UNBOUND_VARIABLE_DESTRUCTION`, `ROLLBACK_UNPAIRED`, `ENV_SCOPE_AMBIGUOUS`) with exact runbook quotes
- Minimal `propose_diff` runbook patches (4-column step format, pre-step variable guard checks, canary batch templates with `[PROPOSED-THRESHOLD]` labels)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If console/UI steps refer to screenshots not supplied, mark UI navigation paths `[UNVERIFIED]` and recommend written menu breadcrumbs.
- When RTO target is missing, estimate total sum of step time budgets marked `[ASSUMED]` estimates and require service owner RTO statement.
- For runbooks spanning multi-team handoffs, flag handoff steps lacking named receiving team and confirmation handshake (`unconfirmed handoff`).
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
