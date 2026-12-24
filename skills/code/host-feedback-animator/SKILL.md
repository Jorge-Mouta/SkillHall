---
name: host-feedback-animator
description: "Detects transient feedback UI owned by a third-party host web app after an injected extension action, animates it with theme-aware Web Animations or CSS variables without mutating host framework attributes, and cleans up safely Use when a browser extension or content script must detect transient host-owned feedback surfaces such as toasts, live-region prompts, dialogs, option chips, or confirmation follow-ups after an injected action, animate them across light, dim, and dark host themes without mutating framework-managed attributes, match multiple wording or locale variants, handle reused or re-rendered nodes, and respect reduced-motion and cleanup boundaries Do not use for greenfield page animation or CSS motion systems (route to design/visual-signature-designer or arts/motion-graphics-director), host selector or idempotent injection recovery (route to code/dynamic-host-dom-adapter), manifest permission audits (route to code/browser-manifest-adapter), unauthorized host automation, or page scraping."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "browser-extension,host-ui,waapi,theme-tokens,reduced-motion"
  status: "VERIFIED"
---

# Host Feedback Animator

Treat host feedback as borrowed UI: observe additions and in-place text updates, resolve host theme tokens read-only, animate through WAAPI without touching framework attributes, and cancel everything on hide or teardown. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Content-script or extension code that injects an action and needs to highlight or animate the host response
- Observed host feedback DOM samples: toasts, live regions, dialogs, option chips, confirmation follow-ups, and their label wording or locale variants
- Host theme mechanism such as data-theme attributes, CSS custom properties, or computed colors for light, dim, and black or dark states
- Reduced-motion expectations, teardown triggers, and host framework ownership constraints

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `inspect_dom` to inspect host feedback containers, attributes, and computed theme tokens without mutating the page.
- - `probe_variants` to enumerate label wording, locale, and node-reuse variants for the feedback surface.
- - `write_artifact` to write the surface inventory, theme token map, and fixture verification checklist when an output path is supplied.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build a Host Feedback Surface Inventory before writing motion code: list every surface (toast, live region, dialog, option chip, confirmation follow-up), classify each as added node, reused node with text update, or attribute toggle, and record exact label variants and locale strings; mark unknown surfaces `[UNRESOLVED]`.
2. Configure Detection for Additions and Reuse: use MutationObserver with childList, subtree, and characterData plus a bounded text-signature check where the host mutates text without childList events; never rely only on newly added nodes or one exact label string; track per-node text signatures so reused toasts re-trigger animation.
3. Resolve Theme Tokens Read-Only: determine the active host theme state (light, dim, black or dark), read host CSS custom properties or computed foreground and background via `getComputedStyle`, map each effect to resolved ink colors, and fall back to computed host colors if a token is absent; never inject permanent global overrides onto the host root.
4. Animate with a Non-Mutating WAAPI Lifecycle: call `element.animate(keyframes, options)` with per-effect entrance profiles (fade, rise, slide, scale) using resolved theme colors; do not change framework-managed className, React props, or permanent inline style attributes on host nodes; if an overlay wrapper is required, mount it in an isolated layer with pointer-events none and remove it on cleanup.
5. Honor Reduced Motion and Accessibility: check `prefers-reduced-motion: reduce` and skip motion or use an instant non-animated state; keep feedback readable, do not block host clicks or focus, and never hide host text from assistive technology.
6. Handle Lifecycle and Cleanup: store animations and observers in WeakMap and WeakSet keyed by node, cancel and release animations on hide, dismissal, timeout, SPA navigation, or extension unload, disconnect observers, and remove any injected wrapper nodes; re-trigger on the next show only once per text signature.
7. Verify with a Deterministic Fixture Checklist: check observer options include childList, subtree, and characterData; reused-node text updates trigger; all label and locale variants match; theme ink resolves for light, dim, and black; reduced-motion path skips motion; framework-managed className and style attributes stay unchanged; cleanup cancels animations and removes wrappers.

## STOP and escalation
- STOP and emit `[ESCALATE]` if the host surface cannot be observed without mutating framework-managed attributes, scraping private content, or automating host actions beyond the user-triggered injection.
- Never modify React-managed className or permanent style attributes on host elements, and never inject global CSS overrides onto the host document root.
- Never scrape page content, collect user data, or trigger host actions the user did not request.
- If reduced-motion preference or host theme tokens cannot be determined, default to no animation and report `[UNRESOLVED]` instead of guessing.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Host Feedback Surface Inventory (surface type, added vs reused node, label and locale variants)
- Detection plan with observer options childList, subtree, and characterData plus reuse signature handling
- Theme Token Map (theme state, token or computed color, resolved ink, fallback)
- Non-mutating WAAPI motion profiles per effect with reduced-motion behavior
- Lifecycle cleanup plan and fixture verification checklist with status tags `VERIFIED` or `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If the host app does not expose theme tokens, read computed colors from the feedback element via `getComputedStyle` and document the fallback.
- If the host reuses a single live-region node with text updates, switch to a text-signature check in addition to MutationObserver.
- If Web Animations API is unavailable in the target runtime, document the limitation and avoid injecting persistent style mutations as a silent substitute.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
