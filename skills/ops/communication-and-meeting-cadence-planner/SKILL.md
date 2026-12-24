---
name: communication-and-meeting-cadence-planner
description: "Designs and audits a project communication cadence, decision log, meeting agenda structure, and escalation rules for internal delivery Use when setting up project status rituals, reducing meeting sprawl, or making decisions and blockers traceable across workstreams Do not use for planning external launch PR and press communications (route to ops/product-launch-communications), designing a role-to-role operational handoff (route to ops/process-handoff-designer), mapping stakeholder authority (route to ops/stakeholder-and-role-map), or auditing bloated release checklists (route to ops/checklist-ceremony-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "communication-cadence,decision-log,meeting-agenda,status-digest,escalation-rules"
  status: "VERIFIED"
---

# Communication and Meeting Cadence Planner

Every meeting and status message must produce a decision, an owner-bound action, or an escalated blocker; otherwise it is ceremony. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Stakeholder and role map with communication needs and escalation path
- Project roadmap, milestone gates, and current meeting calendar
- Existing templates for status digests, decision logs, or agendas

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `inventory_forums` to list existing meetings, recipients, cadence, and stated purpose from supplied calendars.
- - `map_information_needs` to link each stakeholder group to the exact decisions or status facts they need.
- - `check_signal` to flag meetings or digests with no decision owner, action owner, or escalation rule.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory Existing Forums: list meetings, digests, channels, cadence, attendees, and stated purpose with locators; flag `PURPOSELESS_FORUM` where no decision or action is defined.
2. Map Information Needs: use the stakeholder role map to assign each group the minimum status facts, decision notices, and risk alerts they need; avoid duplicating the same content across channels.
3. Design the Cadence: set a compact rhythm (for example weekly written status digest, biweekly decision review, milestone gate review) with an owner, fixed agenda, and time box for each forum.
4. Define the Decision Log Format: specify fields (ID, date, decision, owner, alternatives considered, rationale, supersedes, evidence locator) and who records and publishes each entry.
5. Set Escalation Rules: state how long a blocker can remain open before escalation, who receives it, and the exact payload required, aligning with the role map escalation ladder.
6. Prune Low-Signal Ceremony: remove standing meetings whose output is already covered by the written digest or that lack an accountable decision owner; flag `MEETING_SPRAWL`.
7. Run the Cadence Gate: verify every forum has a purpose, owner, agenda, output artifact, and audience; report `READY`, `BLOCKED`, or `[UNRESOLVED]`.
8. Emit the Cadence Plan: present the forum table, decision log template, status digest template, escalation rules, and audit receipt.

## STOP and escalation
- STOP and flag `PURPOSELESS_FORUM` when a recurring meeting has no decision, action, or escalation output; do not endorse it as a necessary ritual.
- Never invent meeting attendees, approval rights, or escalation owners absent from the stakeholder role map.
- If the role map is missing, mark audience and escalation `[UNRESOLVED]` before designing the cadence.
- Do not send messages, schedule calendar invites, or make decisions; produce the cadence specification only.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Forum inventory and compact cadence table (owner, cadence, agenda, output, audience)
- Decision log template with supersession and evidence fields
- Written status digest template and escalation rules with time bounds
- Cadence audit receipt (`READY` / `BLOCKED` / `[UNRESOLVED]`) with low-signal flags
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the supplied artifacts are incomplete, list the missing locators and mark affected items `[UNRESOLVED]` rather than inferring values.
- If no deterministic verifier is available for a claim, state which checks remain pending and keep the item `[UNRESOLVED]` until evidence is supplied.
- If an owner decision is required but absent, emit `[ESCALATE]` with the exact decision and owner instead of choosing on their behalf.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
