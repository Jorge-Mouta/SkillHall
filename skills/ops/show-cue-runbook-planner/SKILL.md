---
name: show-cue-runbook-planner
description: "Builds timed run-of-show cue sheets linking stage action, AV/lighting/media cues, sponsor timing caps, and explicit fallback triggers Use when you are planning a live launch event, keynote demo, awards segment, or virtual show that mixes human presenters with timed media and stage cues Do not use for writing launch press announcements or marketing copy (route to ops/product-launch-communications), planning software production rollback deploys, or scoring musical arrangements."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "show-calling,cue-sheet,run-of-show,fallback-playback,live-production"
  status: "VERIFIED"
---

# Show Cue Runbook Planner

A live show succeeds on timed handoffs and calm fallbacks, not poetic stage directions. Every cue needs a trigger, a duration, an owner, and a pre-decided action when playback or a presenter slips. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Segment list with target durations, presenters/performers, and hard event start/end times
- Media assets (videos with exact runtime, slide decks, music stings, demo environments)
- Technical constraints (venue changeover limits, stream delay, stage crew count)
- Contractual sponsor/title segments and minimum or maximum screen times

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `write_artifact` to save the show-calling runbook and fallback sheet as a shareable cue document when requested.
- - `check_ref` to sum segment durations and cumulative timestamps against the hard event window.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Fix the anchor timeline: T-0 show start and hard out time; compute total available runtime and sum target segment durations, flagging OVERRUN_RISK if segments exceed window.
2. Assign a cumulative timecode range to every segment (for example 00:00-04:30) and insert explicit non-zero changeover/buffer rows between segments — never schedule two cues on the exact same second without handoff allowance.
3. Write one row per cue with Cue ID (Q1, Q2...), absolute timecode, trigger type (GO time, presenter word, music bar, standby verbal), action (LX, SFX, VOG, MEDIA, STAGE), owner role, and duration.
4. Define standby and call language explicitly: Standby Q3 -> Call Q3 on specific trigger (e.g., MC finishes 'welcome our partner'); avoid ambiguous triggers like 'when it feels right'.
5. For pre-rendered video and music cues, record exact asset runtime and end-state rule (hold last frame, fade out audio 3s, cut to title slate) so operators do not improvise end behavior.
6. Specify go/no-go and fallback triggers per high-risk element: live demo failure after 45s -> switch to backup capture video (exact asset name + runtime); media playback freeze > 5s -> host bridge script + MC mic open; sponsor segment hard cap enforced by MC clock cards at minus-60s and minus-15s.
7. Run a cumulative timing reconciliation and output both the master cue table and a one-page fallback matrix with named decision owner (show caller) authorized to skip optional segments.

## STOP and escalation
- STOP if total mandatory segment runtime exceeds hard event window with no optional cuts defined; emit [ESCALATE] for producer scope cut decision instead of squeezing cues into impossible seconds.
- Never schedule safety-critical stage moves (pyrotechnics, lifts, moving set pieces) without a named safety officer and explicit clearance interlock — mark safety sign-off required [UNRESOLVED] until supplied.
- Do not invent video runtimes or asset filenames not supplied; mark missing runtime [UNRESOLVED] and block that row from timing sign-off.
- ESCALATE to producer and technical director when two independent AV channels share one single point of failure with no backup asset cued.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Master timed cue sheet (Timecode, Segment, Cue ID, Trigger, Action, Owner, Duration, End state)
- Buffer and changeover rows plus total runtime reconciliation versus hard window
- Fallback & Go/No-Go matrix (risk trigger, threshold seconds, fallback action, decision owner, backup asset ID)
- Sponsor/contractual timing check (allocated vs required screen seconds, status tags)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If exact media runtimes are unknown, plan segment blocks using estimated runtimes tagged [ASSUMED] and flag media ingest/QC deadline before final timecode lock.
- For virtual-only shows without stage LX cues, omit lighting cues cleanly and keep stream scene-switch and graphics cues explicit.
- If hard end time is fixed by venue curfew but segment order is flexible, rank segments by must-air vs cuttable priority so show caller can trim without re-timing the back half from scratch.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
