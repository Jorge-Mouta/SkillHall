---
name: rapid-project-delivery
description: "Complete a multi-component project by defining the finish line, choosing a thin verified end-to-end slice, sequencing dependencies along the critical path and integrating independent work until the authorized outcome is usable. Use when several interacting components must be finished or stabilized, especially when dependencies are unclear or delivery risks serialization, scope drift or premature partial results. Do not use for a small isolated edit, pure delegation briefs, token budgeting, single-bug diagnosis, pre-release safety audits or rollback planning."
license: MIT
metadata:
  category: ops
  version: "1.0.0"
  spec: "agentskills.io/v1"
  status: "VERIFIED"
  tags: "project-delivery,critical-path,parallel-ownership,acceptance-verification,orchestration"
---

# Rapid Project Delivery

Deliver one verified end-to-end usable slice, then the remaining ordered acceptance criteria. Keep the finish line, evidence, and status explicit. Avoid bureaucracy; take the shortest path that preserves verification.

Layer 1 static contract verification only. Empirical effectiveness is [UNVALIDATED-DRAFT] pending paired execution and Gate 7; no benchmark is claimed.

## Inputs
- Authorized outcome: a usable local deliverable, or a live/deployed/published outcome.
- Workspace/components, ownership boundaries, existing checks or CI.
- Acceptance criteria, constraints, non-goals, and any user-supplied timebox.
- Baseline: revision, build/test commands, known failures, environment limits.

Resolve routine reversible choices from existing specifications. Ask only for a material missing decision or authorization; continue independent work while blocked if possible. Record assumptions affecting acceptance.

## Abstract Capability Contract

- `read_target` and `search_corpus`: inspect applicable instructions, current state, existing specifications and the relevant dependency paths.
- `propose_diff` and `write_artifact`: deliver concrete authorized slices through their actual callers.
- `run_verifier` and `verify_state`: execute meaningful checks and confirm results against the finish line.
- `emit_report`: report evidence, remaining blockers and completion status.

Use the existing delegation, debugging or release-safety skill when that distinct task is needed. Retain the delivery objective and integration responsibility here.

## Execution Protocol
1. **Anchor outcome.** Confirm authorized outcome, finish line, non-goals, and whether live verification is required.
2. **Baseline.** Record revision, runnable checks, observed failures, and environment constraints before edits.
3. **Order work.** Map work to acceptance criteria and identify prerequisite edges. Prioritize unblocking tasks and the dependency chain controlling completion; use measured duration where available, leave unknown durations unknown. Mark independent branches that can progress concurrently. Recompute the sequence when a dependency completes or fails.
4. **Slice first.** Choose the thinnest end-to-end path that yields a usable outcome; verify it first, preferably from normal entry point through persistence/API or output. A slice is a checkpoint, not completion of the full objective.
5. **Parallelize safely.** When authorized and helpful, delegate independent work to the smallest capable permitted worker tier via worker-task-delegator. Integrate at concrete dependency boundaries. Serialize conflicting writes or isolate them. Keep one integration owner and verify returned work.
6. **Integrate continuously.** Verify each increment against the slice and affected criteria. Keep one current checklist or existing project status with open/blocked/verified criteria and evidence pointers. Reuse existing checks; execute affected normal entry points and meaningful connected paths. Fix recoverable failures before moving the finish line or calling a slice done.
7. **Finish remaining criteria.** Work in dependency order; keep the usable slice green and continue directly until the authorized finish line is met. Move unrelated enhancements to the backburner. Do not stop at a passing milestone.
8. **Optional timebox/backburner.** If the user supplies a time or resource cap, honor it. Use bounded investigation for uncertain dependencies; after a failed route, try a concrete repair or replacement within scope. Park noncritical work, and do not invent deadlines or use timebox expiry as verification.
9. **Verify evidence.** For each criterion, record observable evidence (command/result, artifact, or live target observation). If live is requested, verify the actual deployed target in addition to the build.
10. **Report verdict.** `SHIPPED` only when all required criteria for the authorized outcome have observed acceptance evidence. `PARTIAL` when a usable slice is verified but required work remains; it is not acceptance of the full outcome. `NOT-SHIPPED` when no usable slice has been verified. A failed or unverified live criterion precludes `SHIPPED` even with a passing local build.

## STOP and Escalation

Continue until all acceptance criteria are met, the user requests a pause, or a genuine blocker prevents progress. A blocked dependency calls for a bounded recovery attempt and independent authorized work where possible.

- Stop the dependent action when material required authorization or access is absent, or proceeding would make a destructive or irreversible change outside existing authorization. Do not repeat approval for actions already authorized.
- Stop at an actual user-imposed hard limit or unrecoverable dependency failure; record state, evidence, remaining criteria and the next action.
- Do not silently downgrade the outcome, weaken an acceptance test, skip a failed check, or interpret timebox expiry as success.
- For a live outcome, verify the deployed revision and meaningful live behavior after the authorized release procedure; a locally passing build is insufficient.

Escalation payload: `[ESCALATE] REASON: <text> | BLOCKED_STEP: <step> | EVIDENCE: <raw result> | REQUIRED_DECISION: <decision>`.

## Degraded-Mode Fallbacks
- No worker-task-delegator or parallel capacity: run the critical path sequentially; keep independent work listed.
- No CI: use reproducible local checks and record exact commands and results.
- No live access: verify the build where possible; mark the overall outcome `PARTIAL` or `NOT-SHIPPED` according to slice evidence and state the actual live blocker.
- After compaction, session handoff or lost context: re-read the owning specification, current status and changed paths; verify raw stored results and the remaining acceptance criteria before resuming.
- Incomplete evidence at a genuine stop: report `PARTIAL` or `NOT-SHIPPED` with the missing check and next action; keep independent checks moving while possible.

## Output Contract
Return compactly:
- **Baseline:** revision and initial state, including existing failures.
- **Finish line:** authorized outcome and ordered acceptance criteria.
- **Slice/schedule:** verified end-to-end slice, critical path, parallel ownership.
- **Evidence:** criterion -> observed check/result; build and, when requested, deployed target.
- **Completion status:** exactly one of `SHIPPED`, `PARTIAL`, `NOT-SHIPPED`, with reason.
- **Blocker and next action:** decision/owner needed or concrete next step.
- **Residual work/backburner:** only if applicable; no invented estimates.

## Fixtures
Use `fixtures/trigger-suite.json` for positive/negative triggers, including the small-task near-miss. Use `fixtures/eval-suite.json` for slice ordering, live verification, blocked/incomplete verdicts, and timebox evidence rules. These are static fixtures, not empirical benches.
