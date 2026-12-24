---
name: issue-and-blocker-triage
description: "Triages project issues and blockers into a severity-ranked log with single owners, blocking edges, response SLAs, and escalation rules Use when a delivery has accumulating defects, stalled decisions, or blocking dependencies and the team needs a traceable issue log instead of scattered chat mentions Do not use for triaging customer feedback into evidence-backed product issues (route to ops/customer-feedback-triage), diagnosing nondeterministic test failures (route to ops/ci-flakiness-triage), debugging a live stack trace (route to code/systematic-bug-debugger), or running incident shift handoffs (route to ops/incident-handoff-compactor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "issue-triage,blocker-log,severity,escalation-sla,owner-assignment"
  status: "VERIFIED"
---

# Issue and Blocker Triage

An issue is a defect or deviation; a blocker is an issue that stops a named work package from closing — conflating the two hides critical-path risk. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Raw issue reports, chat excerpts, CI failures, or review findings
- Task graph, milestone gates, and stakeholder escalation rules
- Named owners and any existing severity or SLA definitions

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_issues` to list distinct issues with raw locators and observed symptoms.
- - `classify_severity` to assign severity, blocker status, and affected work packages from supplied evidence.
- - `check_sla` to verify each entry has an owner, next action, response SLA, and escalation trigger.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Deduplicate and Log Issues: merge duplicate reports by symptom and affected artifact, assign an ID, and attach the raw locator for each; mark unclear reports `[UNRESOLVED]`.
2. Separate Issues from Blockers: label each entry `ISSUE` or `BLOCKER` and name the exact work package or gate it stops; an entry with no affected work package is an issue, not a blocker.
3. Assign Severity from Impact: classify severity using supplied impact criteria (critical path, gate failure, security, or minor deviation) and record the evidence behind the rating.
4. Assign One Owner and Next Action: name a single accountable owner for investigation or resolution, a concrete next action, and a due or review checkpoint; flag `UNOWNED_ISSUE`.
5. Attach SLA and Escalation Trigger: set response and resolution bounds from supplied rules and specify when the item escalates to the named decision owner; flag `MISSING_ESCALATION`.
6. Link to Risks and Assumptions: connect issues that falsify an assumption or activate a risk to the corresponding ledger entry so mitigation is triggered.
7. Produce the Triage Log: present the ranked table, blocking-edge summary, escalation queue, and count of items by status `OPEN` / `IN_PROGRESS` / `RESOLVED` / `[UNRESOLVED]`.
8. Emit the Audit Receipt: state `READY`, `BLOCKED`, or `[UNRESOLVED]` with every unowned item and missing SLA listed.

## STOP and escalation
- STOP and flag `UNOWNED_ISSUE` or `MISSING_ESCALATION` when a critical-path blocker has no owner or escalation bound.
- Never label an item a blocker without naming the work package or gate it stops.
- Do not invent owner names, severity definitions, or SLA windows absent from supplied artifacts.
- Do not fix defects or make product decisions; produce the triage log and escalation queue only.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Deduplicated issue log (ID, symptom, locator, severity, `ISSUE` or `BLOCKER`)
- Affected work-package and gate mapping with blocking-edge summary
- Owner, next action, response SLA, and escalation trigger per entry
- Triage audit receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`) and escalation queue
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
