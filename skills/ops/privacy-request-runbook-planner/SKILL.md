---
name: privacy-request-runbook-planner
description: "Plans and audits privacy access, deletion, or correction request handling from intake through identity verification, system lookup, exceptions, and response evidence Use when handling a data subject access, deletion, or correction request and needing an auditable runbook covering minimal identity verification, system-by-system lookup, processor handoffs, legal-hold exceptions, and response deadlines Do not use for reviewing retention schedules and deletion propagation evidence (route to security/data-retention-auditor), fact-checking breach notifications (route to security/breach-notice-fact-checker), giving legal advice or deciding legal exemptions (route to research/contract-clause-triager), or scrubbing personal data from release artifacts (route to security/personal-data-scrubber)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "privacy-requests,dsar-runbook,identity-verification,deletion-matrix,deadline-tracking"
  status: "VERIFIED"
---

# Privacy Request Runbook Planner

Privacy requests are evidence workflows under a clock: verify the requester with minimal data, enumerate every system and processor, record lawful exceptions explicitly, and keep a receipt that proves what was done. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Request text, channel, and date received, with requester identity attributes already on file
- System and data inventory plus third-party processors, backups, and retention or legal-hold policies
- Owner-supplied deadline rules and communication templates or constraints

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `map_request_scope` to map the request to data categories, systems, and processors.
- - `plan_identity_check` to design minimal identity verification using existing account data.
- - `track_clock` to compute acknowledgement and response deadlines from owner-supplied rules.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record Intake and Classify Scope: record channel, date received, request type (`access_export`, `deletion`, `correction`, `objection_or_restriction`), affected accounts, and ambiguities; mark unclear scope `[UNRESOLVED]` and request clarification without stopping the deadline clock.
2. Design Minimal Identity Verification: verify using attributes already held such as account email confirmation, authenticated session, or existing support history; do not collect extra identity documents or sensitive data beyond what is necessary (`OVERCOLLECTION_RISK`); record method and outcome and never proceed while `IDENTITY_UNVERIFIED`.
3. Build the System and Processor Lookup Matrix: list every database, backup, analytics tool, and third-party processor that may hold subject data with owner, data categories, lookup method, and whether export or deletion is supported; mark unsupported systems `[UNRESOLVED]` with manual escalation.
4. Analyze Exceptions and Legal Holds: flag records under legal hold, fraud prevention, or contractual retention as `EXCEPTION_RECORDED` with policy reference; never silently delete or export excepted data; route legal determinations to the owner rather than deciding exemptions.
5. Plan Deletion or Export Execution: order steps from authenticated lookup through export or delete per system, propagation to backups and processors per retention policy, and confirmation; define evidence per step (system, timestamp, operator, result) and require owner confirmation before irreversible deletion.
6. Compute Deadline Clock and Communications: calculate acknowledgement and response due dates from owner-supplied rules; list required subject communications (acknowledgement, clarification, extension notice, completion or refusal with reasons) without drafting legal determinations.
7. Emit the Response Receipt: per-system status table (`EXPORTED`, `DELETED`, `EXCEPTION_RECORDED`, `[UNRESOLVED]`), verification evidence, deadline status, and open items; keep all claims factual with no unverified completion statements.

## STOP and escalation
- STOP and flag `OVERCOLLECTION_RISK` if identity verification would collect more personal data than already held or necessary.
- Never decide legal exemptions or legal-hold validity; route to the owner or legal reviewer and record `EXCEPTION_RECORDED` with a policy reference.
- Do not perform irreversible deletions or send subject communications without explicit owner confirmation.
- If deadline rules are not supplied by the owner, mark them `[UNRESOLVED]` rather than inventing a statutory period.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Intake Record with request type, received date, scope, and `[UNRESOLVED]` items
- Identity Verification Plan (method, existing attributes used, outcome)
- System and Processor Lookup Matrix (system, owner, data categories, lookup method, status)
- Exception Register (`EXCEPTION_RECORDED`) and Deadline Clock table
- Response Receipt with `EXPORTED` / `DELETED` / `EXCEPTION_RECORDED` / `[UNRESOLVED]` per system
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the system inventory is incomplete, list known systems and mark unknown coverage `[UNRESOLVED]` with escalation to the data owner.
- If request scope is ambiguous, record the narrowest reasonable interpretation and flag `[UNRESOLVED]` for clarification.
- If deadline rules are not supplied, record the received date and mark deadlines `[UNRESOLVED]`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
