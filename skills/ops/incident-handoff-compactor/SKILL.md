---
name: incident-handoff-compactor
description: "Compacts long multi-hour incident channels and timeline logs into a self-contained shift handoff packet that preserves active mitigations, change freezes, open hypotheses with evidence status, and next checkpoints Use when an incident crosses shift boundaries or context compaction and the incoming responder or agent session must continue safely without reading thousands of chat lines Do not use for writing post-incident retrospective analysis after resolution (route to ops/incident-postmortem-writer), designing recurring handoff SLAs, or executing incident commands."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "incident-handoff,shift-continuity,state-compaction,context-contracts,open-hypotheses"
  status: "VERIFIED"
---

# Incident Handoff Compactor

Apply context-contract compaction to live incidents: drop resolved dead-end chatter, never drop active mitigations, temporary config hacks that must be reverted, open hypotheses, or pending approvals. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Raw incident channel export or timeline notes (messages with timestamps UTC, author roles, and links)
- Current incident severity, incident commander (IC) on duty, incident ticket/bridge identifiers
- Active change/deploy freeze state and list of applied mitigations with timestamps
- Target packet budget (e.g., <= 800 words or <= 1,500 tokens)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the handoff packet and unresolved-state ledger to a declared file path.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Anchor temporal baseline at packet generation time: record `Handoff packet cut-off: <YYYY-MM-DD HH:MM UTC>`, source window covered (first message timestamp to cut-off), incident ID, current severity (and timestamp of last severity change), current IC role holder (and next on-call IC taking over with handoff time).
2. Extract Non-Negotiable Current State block (never cut for brevity): active customer/user impact stated factually with metric numbers and measurement window (distinguish user-reported impact from synthetic monitor impact), current system state (degraded/partially mitigated/stable), and any active production risk warnings.
3. Inventory ALL Active Mitigations & Temporary Changes in force with exact values and timestamps: config overrides (e.g., `feature_flag_X=false`), traffic weights (`region B 10%`), scaled replica counts, throttling limits, manual circuit breakers, or ad-hoc firewall rules — mark each with owner and **explicit REVERT_REQUIRED tag** if temporary hack that differs from normal baseline, noting whether revert is safe now or still load-bearing (`LOAD_BEARING_DO_NOT_REVERT_YET`).
4. Track Deploy & Change Freeze Status: whether code/config changes are frozen, who authorized freeze, freeze expiry/exception rule, and last deploy SHA/timestamp before/during incident (pin exact commit SHA so responders don't conflate pre-incident vs post-deploy).
5. Build Open Hypotheses Ledger with Evidence Status: each hypothesis H1, H2... with current status (`LEADING_CANDIDATE` / `ACTIVE_TESTING` / `DISPROVEN` / `UNRESOLVED`) — keep `DISPROVEN` hypotheses in ONE compact 'already ruled out (do not re-test blindly)' line WITH the disproving evidence locator so incoming team does not waste 2 hours repeating dead ends (compress detail of disproven paths to one line each, do NOT delete that they were ruled out!).
6. List Pending Actions, Approvals & Scheduled Checkpoints with owners and exact times: pending approval (who holds decision — e.g., VP Eng change exception for rollback), scheduled tasks (background backfill ETA, vendor maintenance window end, TLS/DNS propagation check at exact UTC time), and immediate next verification checkpoint (command/metric to check and expected healthy value).
7. Enforce budget via layered trimming order (cut first -> cut last): (1) greetings, duplicated bot alerts (collapse identical repeating alert to `Alert X fired N times from T1 to T2` preserving first/last timestamps and count N!), off-topic jokes, verbatim paste of resolved stack traces (replace with link to log snapshot + top 1 frame signature); (2) resolved intermediate dead-end reasoning compressed to 1-line ruled-out notes; (3) background impact narrative -> NEVER cut sections Current State, Active Mitigations, Open Hypothesis Verdicts, Pending Decisions/Checkpoints. Measure word/token estimate (`chars/4`) against budget via `verify_state`.
8. Add Post-Compaction Re-Anchor instruction for incoming session: before issuing or executing any new incident command, re-read latest 30 minutes of live incident log/metrics AND verify current state of listed active mitigations still matches packet (state in packet may be stale by cut-off gap!).

## STOP and escalation
- STOP before dropping an active temporary production workaround from packet because it feels 'minor' — unrecorded manual overrides are top causes of recurrence after shifts.
- Do not invent ETAs, root causes, or user impact numbers missing from log — mark ETAs as uncommitted estimates or `[UNRESOLVED]`.
- STOP if log timestamps have mixed timezones without offsets — convert only unambiguous ISO timestamps and flag ambiguous local timestamps `[TZ-UNVERIFIED]` rather than ordering events wrongly.
- ESCALATE to Incident Commander (`[ESCALATE]`) if handoff log reveals a severe unresolved customer impact or pending escalation with no owner acknowledged in thread.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Packet Header (incident ID, severity, IC outgoing -> incoming, cut-off UTC timestamp, log window)
- Current Impact & System State (metric numbers, windows, source locators)
- Active Mitigations & Temporary Overrides table (setting, applied at, owner, status `LOAD_BEARING` vs `REVERT_WHEN_SAFE`)
- Change Freeze & Last Known Deploy (commit SHA, freeze status)
- Open Hypotheses Ledger (H1..Hn with `LEADING`/`TESTING`/`DISPROVEN` status + 1-line ruled-out blockers summary)
- Pending Decisions, Approvals & Checkpoints (owner, exact UTC time/ETA status) + Budget & Re-Anchor Note
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If message timestamps span DST/local non-UTC strings, preserve raw strings and mark converted UTC order approximate until checked.
- When only screenshots or partial exports exist, note missing chat interval as coverage gap in header (`messages between T1 and T2 not supplied — coverage [UNRESOLVED]`).
- If over budget even after cutting to mandatory sections, emit minimal tagged-line format (`MITIGATION: <key>=<val> | OWNER: <role> | STATUS: LOAD_BEARING`) and flag overflow by exact words above cap.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
