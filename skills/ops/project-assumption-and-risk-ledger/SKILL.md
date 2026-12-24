---
name: project-assumption-and-risk-ledger
description: "Maintains a project assumption and risk ledger with expiry dates, falsification signals, pre-mortem failure modes, owners, and mitigations Use when kicking off a project, reviewing an estimate or roadmap, or auditing whether unverified assumptions have silently become treated as facts Do not use for auditing third-party package dependency risk (route to code/dependency-risk-reviewer), planning a deploy rollback (route to ops/release-rollback-planner), assessing vendor security assurance (route to security/vendor-assurance-verifier), or writing a project charter (route to ops/project-charter-writer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "assumption-ledger,risk-register,pre-mortem,falsification-signal,owner-mitigation"
  status: "VERIFIED"
---

# Project Assumption and Risk Ledger

An assumption is a bet with an expiry date and a falsification signal; without both, it will be treated as a fact long after it stops being true. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Charter, roadmap, estimates, and current scope or delivery plan
- Known external dependencies, shared resources, and compliance or vendor commitments
- Any prior incident, variance, or postmortem evidence relevant to failure modes

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_assumptions` to list implicit and explicit beliefs that deliverables, dates, or estimates depend on.
- - `run_premortem` to generate concrete failure modes from the supplied plan and ask what would make the project fail.
- - `check_signals` to verify each entry has an owner, expiry date, falsification signal, mitigation, and status.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract Explicit and Implicit Assumptions: scan the charter, roadmap, estimates, and task graph for conditions taken for granted (stable requirements, reviewer availability, vendor delivery, environment access); mark source locators and flag unowned items `UNOWNED_ASSUMPTION`.
2. Run a Pre-Mortem: assume the project failed at its target date, then list plausible failure modes with triggering conditions and affected milestones; tie each to a supplied artifact rather than generic doom lists.
3. Separate Assumptions from Risks: record assumptions as beliefs currently treated as true with a verification step, and risks as uncertain events with probability and impact; never merge the two into one unstructured list.
4. Assign Expiry and Falsification Signals: for every assumption write the date or milestone by which it must be checked and the exact observable signal that would falsify it (missed vendor delivery, changed schema, reviewer reassignment).
5. Define Mitigations and Triggers: for each risk write a preventive action, a contingency response, a named owner, and a trigger threshold that forces escalation or plan change.
6. Check Ledger Completeness: verify each entry has an ID, owner, expiry or review date, falsification signal or trigger, mitigation, and status `OPEN` / `VERIFIED` / `FALSIFIED` / `MITIGATED`; flag `MISSING_SIGNAL`.
7. Link to Estimates and Milestones: cross-reference each ledger entry to the estimates, tasks, and milestones that depend on it so a falsified assumption triggers an immediate impact review.
8. Emit the Ledger and Receipt: present the assumption table, risk table, pre-mortem findings, and overall status `READY` / `BLOCKED` / `[UNRESOLVED]`.

## STOP and escalation
- STOP and flag `MISSING_SIGNAL` when an assumption has no falsification signal or expiry date; do not accept it as managed.
- Never treat an unverified assumption as a confirmed fact or convert a risk into a dated commitment without owner approval.
- If no owner is named for a ledger entry, mark `UNOWNED_ASSUMPTION` and `[UNRESOLVED]` instead of assigning it silently.
- Do not approve risk acceptance or cancel work; escalate the decision to the named owner.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Assumption table (ID, belief, locator, owner, expiry, falsification signal, status)
- Risk table (ID, failure mode, probability, impact, trigger, mitigation, owner)
- Pre-mortem failure-mode list linked to affected milestones and estimates
- Ledger completeness receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`) with impact cross-references
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
