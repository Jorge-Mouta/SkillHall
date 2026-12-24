---
name: screen-reader-state-auditor
description: "Audits dynamic UI updates such as async toasts, streaming text, live regions, and dialogs for screen-reader announcement timing, focus preservation, and polite-versus-assertive correctness Use when reviewing client-rendered UI code or DOM behavior where asynchronous state changes, streaming output, validation messages, or dialogs must be announced to screen readers without flooding or losing focus Do not use for static WCAG markup audits of headings, labels, and contrast (route to design/wcag-a11y-auditor), visual layout accessibility review (route to design/ux-accessibility-auditor), keyboard-only navigation architecture (route to design/keyboard-navigation-architect), or visual host-toast animation (route to code/host-feedback-animator)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "screen-reader,live-regions,aria-live,focus-recovery,dynamic-a11y"
  status: "VERIFIED"
---

# Screen Reader State Auditor

Screen readers only announce what the accessibility tree observes at the right time; audit live-region role and atomicity, update timing, announcement flooding, and focus recovery after DOM removal, not just static ARIA attributes. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- UI component or page code handling async updates (toasts, validation, streaming, loading, dialogs)
- Rendered DOM snapshots or behavior notes for async transitions
- Screen-reader test notes if available and framework render timing details

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `trace_a11y_tree` to trace live regions, roles, aria-live, aria-atomic, and focus order through async state transitions.
- - `simulate_updates` to walk async sequences such as loading to success, streaming chunks, and dialog close to see what is announced and where focus lands.
- - `audit_timing` to inspect debounce, insertion timing, and clearing behavior of live-region text.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory Dynamic States: list every async state transition (loading, success toast, inline validation error, streaming text, progress, dialog open and close, item removal) and the element meant to announce it; mark unannounced states `[UNRESOLVED]`.
2. Check Live Region Existence and Semantics: verify a persistent live region exists in the DOM before content is injected because regions inserted together with text are often missed; check role status or alert, polite versus assertive, aria-atomic, and association of visible errors via aria-describedby; flag `MISSING_LIVE_REGION`, `INSERTED_WITH_TEXT`, or `WRONG_POLITENESS`.
3. Audit Update Timing and Flooding: check that message containers are cleared or reset between announcements so identical repeated messages re-announce, that streaming tokens are debounced or announced only on completion or milestones rather than every chunk, and that rapid toasts do not overwrite each other; flag `ANNOUNCEMENT_FLOODING`, `REPEAT_NOT_REANNOUNCED`, or `STREAM_NOISE`.
4. Audit Focus Preservation and Recovery: verify dialogs restore focus to the invoking control on close, removing or re-rendering the focused element moves focus to a sensible container or neighbor instead of document body, and async validation does not steal focus; flag `FOCUS_LOST_TO_BODY`, `FOCUS_NOT_RESTORED`, or `FOCUS_STOLEN`.
5. Check Loading and Busy States: verify aria-busy or an equivalent status is announced for long operations and cleared on completion or failure, and that disabled or skeleton states do not hide status text from assistive technology; flag `BUSY_NOT_ANNOUNCED`.
6. Write the Remediation Plan: for each finding specify the element, ARIA or live-region change, timing change, or focus-management handler; keep polite announcements for routine updates and reserve assertive for urgent errors; request a manual screen-reader spot check for timing-dependent behavior.
7. Emit the Audit Receipt: per-transition table with announcing element, politeness, timing, focus outcome, and status `PASS` / `FAIL` / `[UNRESOLVED]`; note that runtime announcement timing remains `[UNRESOLVED]` where no screen-reader test evidence exists.

## STOP and escalation
- STOP and flag `MISSING_LIVE_REGION` or `INSERTED_WITH_TEXT` when async feedback is injected without a persistent live region.
- Never claim screen-reader behavior is verified from static markup alone when timing matters; mark unverified runtime behavior `[UNRESOLVED]` and request a screen-reader spot check.
- Do not recommend aria-live assertive for routine or streaming updates; reserve it for urgent errors.
- Do not hide or remove visible status text in a way that removes it from visual users.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Dynamic State Inventory (transition, trigger, announcing element)
- Live region and ARIA findings (`MISSING_LIVE_REGION`, `INSERTED_WITH_TEXT`, `WRONG_POLITENESS`)
- Timing findings (`ANNOUNCEMENT_FLOODING`, `REPEAT_NOT_REANNOUNCED`, `STREAM_NOISE`, `BUSY_NOT_ANNOUNCED`)
- Focus findings (`FOCUS_LOST_TO_BODY`, `FOCUS_NOT_RESTORED`, `FOCUS_STOLEN`) and remediation plan
- Audit Receipt with `PASS` / `FAIL` / `[UNRESOLVED]` per transition
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only static markup is supplied without async code, audit declared live regions and mark timing behavior `[UNRESOLVED]`.
- If framework render timing is unknown, document assumptions and request a screen-reader spot check.
- If visible error text association is absent, flag the semantic gap and list the needed aria-describedby wiring.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
