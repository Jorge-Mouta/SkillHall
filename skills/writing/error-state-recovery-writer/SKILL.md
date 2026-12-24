---
name: error-state-recovery-writer
description: "Writes user-facing error, empty, permission-denied, offline, and partial-failure states with a clear recovery action while preserving user input and avoiding blame or raw exception text Use when authoring or reviewing UI states where something went wrong or nothing is shown yet and users need plain-language explanation, preserved input, and an exact next action for error, empty, permission, offline, or partial-success cases Do not use for writing developer-facing API error code catalogs (route to writing/error-catalog-writer), designing multi-step form journeys (route to design/form-flow-designer), marketing or hero microcopy (route to writing/product-microcopy-architect), auditing WCAG markup (route to design/wcag-a11y-auditor), or scrubbing personal data from artifacts (route to security/personal-data-scrubber)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "error-copy,empty-states,recovery-actions,plain-language,input-preservation"
  status: "VERIFIED"
---

# Error State & Recovery Writer

Every error state answers three things in plain words: what happened, that it is not the user's fault, and exactly what to do next; every empty state separates first-run from no-matches and keeps input intact. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- State trigger and technical cause, affected screen or component, and the user action that failed
- Whether user input exists and can be preserved, plus available recovery paths (retry, edit, request access, contact, browse)
- Brand voice constraints and any existing copy for the state

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `classify_state` to classify each UI state as first-run empty, filtered empty, validation error, permission-denied, offline, server error, partial success, or rate-limited.
- - `write_state_copy` to write headline, body, and action labels within length limits.
- - `audit_recovery` to check input preservation and next-step availability for each state.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Classify Each State Precisely: distinguish first-run empty (offer create or start action), filtered no-results empty (offer clear filters or broaden query), validation error (point to the exact field and fix), permission-denied (state which access is missing and who can grant it), offline (say saved locally or retry when online), server failure (say nothing was lost when true, offer retry), rate-limited (say when to retry), and partial success (say what succeeded and what remains); never collapse these into one generic message.
2. Lead with What Happened in Plain Language: one short headline and one or two sentence body stating the outcome without jargon, raw exception strings, status codes alone, or blame; flag `VAGUE_ERROR`, `RAW_ERROR_LEAK`, or `BLAME_COPY`.
3. State Input and Data Outcome: explicitly say whether user input was preserved, saved as draft, or lost, and never claim saved if not true; if input would be lost, flag `INPUT_LOSS_RISK` and require preserving it in the UI.
4. Give Exactly One Primary Recovery Action: provide a concrete verb-first action label such as Retry, Clear filters, Request access, Save draft, or Go back, plus at most one secondary option; flag `DEAD_END_STATE` for recoverable errors that only offer OK or Dismiss.
5. Set Calm, Accessible Tone: use specific, calm wording without hype or exclamation stacking, avoid vague Something went wrong as the only message, keep headlines short and body scannable, and note live-region needs (polite for routine errors, alert for blocking) for handoff to implementation.
6. Provide Variants Where Needed: supply short and long variants for constrained spaces such as toast versus full page, confirm each keeps cause, outcome, and action, and mark missing product behaviors or translations `[UNRESOLVED]`.
7. Emit the Copy Table: state, trigger, headline, body, primary action label, secondary action, input-preservation note, and status `READY` / `NEEDS_INPUT` / `[UNRESOLVED]`; list open product questions where copy cannot fix missing behavior.

## STOP and escalation
- STOP and flag `RAW_ERROR_LEAK` if any user-facing copy would show stack traces, exception class names, SQL, or internal identifiers; replace with a plain explanation plus a reference code for support.
- Never claim user input was saved or preserved unless product behavior actually does so; flag `INPUT_LOSS_RISK` instead.
- Do not write copy that blames the user or hides a missing recovery path behind vague reassurance; flag `DEAD_END_STATE` when no real action exists.
- If product behavior for recovery or input preservation is unknown, mark that state `NEEDS_INPUT` / `[UNRESOLVED]` rather than inventing UI capabilities.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- State Classification table (state type, trigger, affected component)
- Copy Table (headline, body, primary action label, secondary action, input-preservation note)
- Defect flags (`VAGUE_ERROR`, `RAW_ERROR_LEAK`, `BLAME_COPY`, `DEAD_END_STATE`, `INPUT_LOSS_RISK`) with rationale
- Short and long variants where needed and status `READY` / `NEEDS_INPUT` / `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the technical cause is unknown, write copy that states the visible outcome and recovery action without inventing a cause, and mark cause `[UNRESOLVED]`.
- If product behavior for input preservation is unknown, mark the state `NEEDS_INPUT` and write both truthful variants.
- If recovery path does not exist yet, flag `DEAD_END_STATE` and list the product change required instead of promising a nonexistent action.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
