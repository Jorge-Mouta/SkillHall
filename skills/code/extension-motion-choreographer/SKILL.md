---
name: extension-motion-choreographer
description: "Designs and implements cinematic, beat-timed motion for UI injected by a browser-extension content script — detached exit clones of host rows, verdict labels, set pieces, hush veils and confirmation toasts — with CSS keyframes and Web Animations under one master clock. Use when an extension's in-page effects must read as directed shots (wind-up, impact, settle, hold, release), keep the host's native action immediate, stay transform/opacity-only on animated roots, preserve reduced-motion parity, and pass headless verification. Do not use for direction-only motion specs without implementation (route to arts/motion-graphics-director), host-owned toast/dialog detection (route to code/host-feedback-animator), footage pacing review (route to arts/film-editing-critic), component styling (route to design/ui-craft-details), or canvas/WebGL particle engines."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "extension-motion,exit-choreography,waapi,keyframe-beats,reduced-motion"
  status: "VERIFIED"
---

# Extension Motion Choreographer

Treat every injected effect as a short directed shot played on borrowed UI: write the beat sheet first, lock one master clock, animate only transform and opacity on the clone, stage one label per clone, and verify each window deterministically. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Content-script or extension source that injects controls and plays in-page effects (exit clones, labels, props, veils, toasts)
- Measured host lifecycle windows: how long the host keeps a row before detaching or reflowing it, and which action is optimistic
- The set of effect names, their target windows, their label copy, and their family/theme ink tokens
- Accessibility requirements (reduced motion, forced colors, focus) and forbidden techniques (canvas, network, storage)

## Abstract Capability Contract
- `read_target` to inspect the supplied source, timing tables, tokens and beat sheets within scope.
- `list_workspace` to enumerate effect keys, keyframe names, label styles and preview/test fixtures.
- `inspect_dom` to read computed animation names, durations, label surfaces and cleanup state in a headless page without mutating the host.
- `propose_diff` to draft beat-timed keyframes, WAAPI frames and prop timing edits that preserve the host-safety contract.
- `run_verifier` to execute applicable deterministic checks (syntax, headless effect sweep, preview loads) and record raw results.
- `verify_state` to confirm every stated beat, duration, easing and hold value traces to source or a verifier receipt before reporting.
- `emit_report` to deliver the motion spec, implementation map and verification receipt matching the Output contract below.

## Execution protocol
1. **Inventory every injected motion surface** before editing: exit clone (root), verdict label, per-effect props/punctuation, hush veil + tag, extension toast, host feedback layer. For each record: window length, what triggers it, where it mounts, and its cleanup path. Mark unknown surfaces `[UNRESOLVED]`.
2. **Lock the host-safety contract first.** The host's native action must be clicked immediately (no artificial lead delay); snapshot the row and install the detach observer before clicking; keep clones `inert`, `aria-hidden`, with all focusables `tabindex="-1"`, stripped of injected controls and excluded from scans; route every cleanup through one idempotent remove function that restores the original's visibility and cancels tracked WAAPI animations. Motion never gets to hold the host action hostage.
3. **Write the beat sheet in reference milliseconds before writing keyframes.** Every root exit uses five beats inside its window: wind-up (0–16%), impact (15–34%), settle, hold drift (to 74–84%), release (last 16–26%). Every label locks to a prop beat (`FX_LABEL_BEAT`) and keeps a still hold after settling. Reserve at least `0.24 × window` of still hold; when the longest label cannot get it, escalate with timing options instead of shrinking the hold silently.
4. **Use one master clock.** Define `REF_WINDOW_MS` and compute `s = dur / REF_WINDOW_MS` for each window; scale CSS child delays/durations (`retime(el, refDelay, refDur)`) and WAAPI label offsets by the same `s`, and expose `--xqm-s` for CSS `calc()`. Never hand-tune per-window millisecond values that can drift from the beat lock.
5. **Stage labels on WAAPI over the full window** (`duration: dur, fill: "both"`, never `delay` + opaque `fill: both`): pre (opacity 0 at the wind-up pose until `beat − 1ms`) → hit at `beat` (opacity 1, impact pose) → overshoot at `beat + 0.36 × enter` → rest at `beat + enter` → still hold to `holdEnd = max(beat + enter + 10, total − exit)` → release (accelerating exit, fade, drift with the root). Force all offsets strictly increasing. Keep exactly one label surface per clone.
6. **Keep root exits transform/opacity only** with explicit opacity, transform and `animation-timing-function` at every stop; inline root timing is `linear` and non-important so the reduced-motion CSS kill wins. Opacity stays 1 until the release segment. No `filter`, `blur`, `box-shadow`, `width`, `height` or `top` animation on the root; the scan-beam trick is `translate3d`, not `top`.
7. **Place impact punctuation inside the clone only**: flash, shock ring, speed streak, lock tick, hush rule draw and tag pop, toast settle pulse. Each is a separate absolutely positioned decorative layer scaled by the master clock, with `pointer-events: none` and `aria-hidden="true"`. Never animate `document.body`/`html` or write host attributes.
8. **Check legibility against the root's own motion.** If the root collapses, rotates or translates before the label finishes its hold, the label is crushed or leaves the frame: hold the root's destructive phase until the label settles (for example hold expansion, collapse after rest) or reseat the label inside safe bounds. Verify with frozen-frame screenshots at the hold midpoint.
9. **Enforce accessibility parity.** `prefers-reduced-motion: reduce`: no clone, no veil, no label, no feedback WAAPI — the host row stays visible until the host removes it and the `role="status"` toast carries the text; CSS also hides every set piece and punctuation prop. `forced-colors: active`: hide decorative layers, keep a readable hush rule/tag and system `Canvas`/`CanvasText` for the toast. Clones never receive focus.
10. **Verify deterministically before reporting.** Run syntax checks; for every effect × window assert computed root `animation-name` and duration, label count ≤ 1, strictly increasing WAAPI offsets, inert/aria-hidden, zero injected buttons and tabbables, opaque theme background, and clean removal with the live row restored. Load every preview with zero page errors; check the popup width for overflow. Record unverified live-host items explicitly as `[UNRESOLVED]`.

## STOP and Escalation Rules
- `STOP` if any motion step delays the host's native click, or if cleanup cannot restore the hidden original row on every exit path.
- `STOP` if a label is crushed, clipped or pushed off-frame by its own root before its still hold ends; re-time the root or reseat the label, then re-verify.
- `STOP` if the reduced-motion or `Off` path allocates a clone, veil, label or animation, hides host UI, or touches host follow-up feedback.
- `STOP` if the animated root uses anything other than transform/opacity, or if new decorative props are missing from the reduced-motion and forced-colors hide lists.
- `ESCALATE` when the host window is shorter than the beat sheet needs: present at least two timing options (for example keep windows and compress holds vs stretch the window with its detach-hold ripple effects) and let the owner choose.
- `ESCALATE` for canvas/particle engines, network telemetry, extension storage, or host scraping; those are out of scope.
- Escalation payload format: `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract
```markdown
## Extension motion choreography report

### Motion surface inventory
| Surface | Window | Trigger | Mount / cleanup | Status |
|---|---|---|---|---|

### Beat sheet (reference ms)
| Effect | Root beats (wind-up / impact / settle / hold / release) | Prop + punctuation beats | Label beat → enter → hold end |
|---|---|---|---|

### Easing and staging tokens
- Named easing curves, label enter/exit values, master clock `s` formula

### Implementation map
- Root keyframes changed, new props/classes, label frame staging, toast/feedback lifecycle edits

### Accessibility parity
- Reduced-motion, forced-colors, focus and `Off` behavior with file references

### Verification receipt
- Commands run, raw pass/fail counts, screenshot frames reviewed, `[UNRESOLVED]` live-host items

### Escalations and risks
- `[ESCALATE]` items or `none`
```

## Degraded-Mode Fallbacks
- If headless rendering is unavailable, run syntax checks and static CSS/JS inspection (keyframe stop counts, easing presence, hide-list coverage), tag runtime checks `[STATIC-ONLY]`, and print exact commands for the effect sweep and frozen-frame screenshots.
- If the host window is unknown, write beat sheets as percentages of the window, mark them provisional, and keep `s` scaling so real windows can be plugged in without re-authoring keyframes.
- If a label style or theme token is missing, default to the dry plate style and the family ink fallback, and mark the gap `[UNRESOLVED]` rather than inventing a color.
- **Post-compaction re-anchoring**: after context compaction or session resumption, re-read the active `SKILL.md` and the modified `content.css`/`content.js` from disk via `read_target`, then re-run `verify_state` on the last verification receipt before editing further.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
