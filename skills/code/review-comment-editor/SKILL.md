---
name: review-comment-editor
description: "Turns raw reviewer notes and diff findings into concise, severity-labeled pull-request review comments with exact locations and minimal actionable patch sketches Use when you have raw review observations on a diff and need review feedback authors can act on without confusion, noise, or condescending prose Do not use for auditing a diff for regressions from scratch without review inputs (route to code/diff-regression-auditor), editing long-form prose (route to writing/anti-slop-editor), or approving and merging PRs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "code-review,pr-comments,severity-triage,diff-feedback,review-tone"
  status: "VERIFIED"
---

# Review Comment Editor

Good review comments separate correctness blockers from personal taste and show the smallest concrete fix. Strip sarcasm, speculation stated as fact, and vague 'this is messy' feedback. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Unified diff or code snippets with file paths and line numbers
- Raw reviewer notes (could be terse, emotional, ambiguous, or contradictory across reviewers)
- Team review severity conventions (blocking vs non-blocking/nit) if defined
- Project style or architecture conventions referenced by reviewers

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to show minimal inline code suggestions that fix the flagged issue without unrelated refactoring.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Parse raw notes into atomic comments, each anchored to exact file path and diff line range; split comments mixing two unrelated files or unrelated concerns into separate items.
2. Assign severity label to every item: `BLOCKING` (correctness bug, data loss, security hole, contract break, race condition), `IMPORTANT` (maintainability risk that causes near-term bugs — should fix or explicitly acknowledge before merge), `NIT` (naming/style preference — non-blocking), or `QUESTION` (clarification needed from author to judge correctness).
3. Separate objective findings from taste: rewrite subjective preferences as `NIT` with explicit 'non-blocking' framing so authors never think style preference blocks their PR.
4. Rewrite each body in 3 tight parts: Observation (what the code currently does, stated neutrally with exact variable/branch names — no mind-reading of author intent), Impact (specific scenario or input that triggers the failure), and Ask / Minimal Fix (one concrete suggested change).
5. Add minimal `propose_diff` suggestion blocks (1-10 lines) ONLY for `BLOCKING` or `IMPORTANT` items where the fix is unambiguous from local context; if a correct fix depends on product behavior not visible in diff, ask `QUESTION` instead of guessing a patch.
6. Deduplicate overlapping reviewer comments and surface cross-reviewer contradictions (Reviewer A says 'inline this helper', Reviewer B says 'extract more helpers') into one clarifying note tagged `NEEDS_CONSENSUS` rather than making author chase both.
7. Output clean review-ready comment list in inline-comment format (path:line, severity tag, body) plus a 3-line review summary count by severity with no approval/merge action.

## STOP and escalation
- STOP before claiming a bug is confirmed if input-only reviewer opinion and diff cannot prove execution reaches it — tag as QUESTION or state assumption explicitly.
- Never include insults, personal attacks, 'obviously', 'as everyone knows', or sarcasm in output comments.
- STOP before posting comments to GitHub or approving/requesting changes on behalf of user — output review text only.
- ESCALATE to maintainer when reviewers disagree on an architectural direction that exceeds local comment scope.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Inline Review Comment list formatted `path/to/file:line | SEVERITY | body`
- Minimal `propose_diff` suggestion blocks inside applicable comments
- Merged `NEEDS_CONSENSUS` notes resolving contradictory reviewer asks
- Severity Summary counts (`BLOCKING` / `IMPORTANT` / `NIT` / `QUESTION`) and external posting note (not posted)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If diff line numbers are missing in raw notes, reference the nearest quoted code line and mark exact line number `[LINE-TBD]` in draft (never invent line numbers) — replace with exact line once diff supplied.
- When reviewer uses team-specific jargon not defined, preserve domain term in observation and paraphrase concrete code behavior alongside it.
- For generated code diffs (lockfiles, codegen output), group findings and point author to generator/template source instead of leaving 50 inline nits on generated files.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
