---
name: creative-revision-triage
description: "Turns messy, multi-stakeholder creative feedback into a deduplicated, conflict-tagged revision order with approver authority and scope-change boundaries Use when a creative deliverable has feedback from a client, marketing lead, founder, and legal reviewer in mixed formats and needs one actionable revision pass without chaos Do not use for triaging software support tickets (route to ops/customer-feedback-triage), editing prose line-by-line directly, or redesigning visual composition from scratch (route to arts/visual-composition-critic)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "creative-feedback,revision-triage,stakeholder-conflict,approval-gates,art-ops"
  status: "VERIFIED"
---

# Creative Revision Triage

Five stakeholders leaving contradictory notes on five channels is an operations problem before it is an art problem. Deduplicate by underlying issue, resolve authority order explicitly, and separate fix-what's-broken from change-the-brief. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Raw feedback items from email, chat, annotated PDFs, or review calls with author names and timestamps
- Stakeholder authority map or RACI (who is approver, who is consultant, who is informed)
- Original creative brief and agreed scope/deliverables list
- Current deadline and revision round cap (e.g., Round 2 of 3 included rounds)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to draft exact change instructions for artists referencing frame/board IDs and specific regions.
- - `check_ref` to verify every revision item traces back to source feedback IDs and authority level.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Index every raw comment into Feedback IDs (F01, F02...) preserving author, timestamp, channel, target artboard/frame, and verbatim ask.
2. Cluster feedback items that point to the same underlying element (for example hero headline size and hero layout crowding) into one Revision Issue ID (R1, R2...) with all source F-IDs attached so nothing is double-counted.
3. Flag direct contradictions between authors on the same target (marketing wants bright lime CTA, brand lead demands no neon) as CONFLICT_AUTHORITY rather than averaging instructions into a muddled compromise.
4. Resolve conflicts by documented authority tier: Contracted Client Approver / Brand Owner > Project Approver (account director) > Consultant stakeholders > Individual reviewers; if authority map is missing, do not guess — mark [UNRESOLVED] for named approver decision.
5. Classify each Revision Issue by scope: IN_SCOPE_FIX (fixes brief mismatch, typo, production spec, or approved brand rule), BRIEF_CHANGE (alters agreed concept, deliverable count, or narrative direction — requires scope/cost impact note), or SUBJECTIVE_PREFERENCE (low-priority polish unless approver mandates).
6. Order the revision pass: P0 blockers (contradictions resolved, brand/legal/accuracy must-fixes), P1 brief-aligned clarity/legibility issues, P2 subjective polish; cap P2 items if deadline or revision round is tight and label deferrals explicitly.
7. Emit a clean artist-facing worklist of only actionable instructions (removing raw emotional language), plus a separate decision memo listing approvals needed before production starts.

## STOP and escalation
- STOP before executing BRIEF_CHANGE items as free revisions when round cap is exceeded or scope expands — require written approver sign-off on scope impact.
- Do not average or blend contradictory instructions (e.g., half-lime CTA); surface both sides and escalate to the named approver.
- Never put unfiltered internal blame or insulting stakeholder comments into the artist-facing worklist.
- ESCALATE when the designated final approver has not commented and lower-authority reviewers demand mutually exclusive changes after deadline.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Consolidated Revision Worklist (R-ID, artboard/region, actionable instruction, priority P0/P1/P2, scope tag IN_SCOPE_FIX / BRIEF_CHANGE / SUBJECTIVE_PREFERENCE, source F-IDs)
- Conflict & Authority Decision Table (contradictory asks side by side, governing approver, status)
- Scope & Round Impact Summary (round used vs cap, out-of-scope items requiring commercial sign-off)
- Pre-production Approvals Needed list with named owners
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If stakeholder roles are not supplied, infer no authority ranking — group by named person and mark conflict resolution pending designated approver nomination [UNRESOLVED].
- For audio/video feedback without transcripts, request timestamps or speaker labels and tag untranscribed feedback items as unlogged pending notes.
- When annotated PDFs lack page labels, reference page index plus visual region description (e.g., p.3 top-left product card) to avoid ambiguous anchors.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
