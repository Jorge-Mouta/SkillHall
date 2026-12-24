---
name: shoot-coverage-auditor
description: "Audits a proposed photo edit or contact-sheet selection against shoot requirements and capture distribution to expose coverage gaps and cherry-picked angles Use when you have a larger captured shot log and a proposed shortlist (selects, portfolio set, lookbook spread) and want to verify required subjects, angles, focal lengths, and lighting setups are represented Do not use for critiquing the composition of a single chosen photograph, planning the initial shot list before a shoot, or running statistical clinical trial analysis."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "arts"
  tags: "shot-coverage,selection-bias,contact-sheet,focal-coverage,photo-edit"
  status: "VERIFIED"
---

# Shoot Coverage Auditor

A contact sheet can look strong while hiding systematic gaps or cherry-picking one flattering angle. Compare the selected set's distribution against what was captured and what the brief required. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Full shoot log or metadata table of captured frames (frame ID, subject/scene, angle, focal length, lighting setup, orientation)
- Proposed shortlist of selected frame IDs (selects or portfolio cut)
- Brief requirements specifying required subjects, minimum coverage per angle/look, or deliverable count
- Optional client rejection notes or mandatory exclusions

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to count and cross-tabulate selected frames against full shoot categories.
- - `propose_diff` to propose exact swap-ins (remove redundant frame, add missing coverage frame) by frame ID.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Reconcile selected frame IDs against the full shoot log; list any selected IDs not found in the log as UNKNOWN_FRAME and any brief-mandated exclusions that slipped into the shortlist.
2. Build coverage cross-tabs for the full shoot versus the shortlist across subject/look, camera angle (front, 3/4 left, 3/4 right, profile, top-down, detail), orientation (landscape vs portrait), and focal-length bucket (wide <35mm, standard 35-70mm, telephoto >70mm equivalent).
3. Compute selection share per category (selected count / captured count) and flag buckets with captured >= 3 frames and selection share = 0% as DROPPED_CATEGORY and shares 3x above overall selection rate as OVER_CONCENTRATED.
4. Measure redundancy: count near-duplicate selections (same subject, same angle bucket, same lighting setup within a 2-frame burst) and flag slots consumed by bursts that crowd out required categories.
5. Check brief minimums per requirement (for example at least 1 portrait orientation per 2 looks, detail shot per product, wide context shot per location); list each unmet minimum explicitly with shortfall count.
6. Distinguish honest artistic curation from misleading selection: flag when selected examples represent one lighting condition (only golden hour, only success take) while caption implies typical/full-day coverage.
7. Produce a swap proposal via `propose_diff` naming specific redundant frame IDs to drop and specific captured frame IDs from the log to add so every requirement is met.

## STOP and escalation
- STOP before inventing frame IDs or camera settings not present in the shoot log; mark missing capture metadata [UNRESOLVED].
- Do not veto artistic hero selections solely on statistical representativeness when brief explicitly asks for best-hero gallery — separate HERO_CURATION from REPRESENTATIVE_COVERAGE goals.
- STOP if shoot log has fewer than the required minimum frames in a category (cannot select what was never shot); report CAPTURE_GAP instead of SELECT_GAP.
- ESCALATE when client contract deliverables (minimum counts or mandatory shots) cannot be met even from the full captured log.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Selection versus capture distribution table by angle, focal bucket, orientation, and subject/look
- Coverage gap classifications (DROPPED_CATEGORY, OVER_CONCENTRATED, REDUNDANT_BURST, CAPTURE_GAP, UNKNOWN_FRAME) with counts
- Brief minimum compliance checklist (met or shortfall of N frames)
- Concrete swap list (drop frame IDs -> add frame IDs) via `propose_diff` and curation-mode note
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If focal length or lighting fields are missing for part of the log, run cross-tabs on populated fields and label partial coverage dimensions [UNRESOLVED].
- For logs exceeding context size, summarize counts by the required cross-tab dimensions first and request raw rows only for conflicting buckets.
- When shoot logs give continuous frame numbers without explicit burst IDs, group adjacent frame numbers within 3 frames of same subject/angle as PROBABLE_BURST and label it an inference.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
