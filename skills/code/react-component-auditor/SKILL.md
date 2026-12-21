---
name: react-component-auditor
description: Audit React and App Router components (.jsx, .tsx) for client-bundle bloat ("use client" overuse on static or layout shells), useEffect fetch waterfalls, unconditional setState or missing dependency arrays, index-as-key list bugs, dangerouslySetInnerHTML XSS sinks, direct window or document access during render, derived-state anti-patterns, and missing error boundaries. Use when reviewing React components, auditing Server vs Client component boundaries, or catching render and hydration bugs before shipping. Do not use for auditing low-level TypeScript tsconfig.json strictness, designing OKLCH color tokens, auditing WCAG color contrast ratios, or writing backend SQL queries.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "react,jsx,tsx,app-router,hooks,hydration,audit"
  status: "VERIFIED"
---

# react-component-auditor

Audit React and App Router component trees for security sinks, render loops, hydration crashes, and unnecessary client-bundle growth. Collect deterministic static findings first, then review Server/Client boundaries, effect lifecycles, derived state, and error-boundary coverage.

## Inputs Expected

- Target repository or component directory (`<target-dir>`), plus optional `--ignore` directory names.
- Optional `.jsx`/`.tsx` component excerpts, layout files, or App Router segment structure when local verifier execution is unavailable.
- Optional runtime constraint notes (for example, SSR/RSC rendering mode vs pure client SPA).

## Abstract Capability Contract

- `list_workspace`: enumerate `.jsx` and `.tsx` components while skipping build outputs and vendored directories.
- `read_target`: inspect `"use client"` directives, hooks, JSX keys, raw HTML sinks, browser globals, and error boundaries.
- `search_corpus`: trace component imports, parent Server Components, and shared sanitization helpers before moving boundaries.
- `run_verifier`: execute `scripts/audit_react_components.py` in read-only or `--dry-run` mode to gather deterministic findings.
- `propose_diff`: emit minimal component fixes (remove unnecessary `"use client"`, derive values during render, guard SSR globals, add stable keys and error boundaries).
- `verify_state`: confirm target paths, verifier JSON counts, and clean post-change results on disk.
- `emit_report`: output a prioritized component audit verdict (`COMPONENT-PASS`, `NEEDS-REFACTOR`, `BLOCKED`) with safe remediations.

## Execution Protocol

1. Load `references/react-component-patterns.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, `"use client"` boundary rules, effect lifecycle patterns, and SSR safety guidance.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_react_components.py <target-dir> --dry-run --format json`
   - Pass `--ignore <csv>` only when project conventions require skipping extra folders.
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_react_components.py <target-dir> --format json`.
3. Audit rendering security and loop hazards first:
   - Treat every `dangerouslySetInnerHTML` sink as `CRITICAL` until backed by strict, verified sanitization or replaced with declarative JSX.
   - Flag `useEffect` callbacks calling `setState` unconditionally (missing deps or non-empty deps without an enclosing guard) as `CRITICAL` render-loop risks.
4. Review client-bundle, list, and hydration hygiene:
   - Flag `"use client"` files that use zero hooks, event handlers, context providers, class components, or browser APIs so static/layout shells stay Server Components.
   - Flag `key={index}` / `key={i}` / `key={idx}` (or custom map index params) inside `.map(...)`.
   - Flag `useEffect` calls missing a dependency array and `window.` / `document.` accessed directly during render outside effects, handlers, or `typeof` guards.
5. Perform targeted architectural checks via `read_target` and `search_corpus`:
   - Spot `useEffect` fetch waterfalls where data could load in parallel or on the server.
   - Spot prop-drilling chains and `useEffect`-synced derived state that should be computed directly during render.
   - Confirm route segments or stateful subtrees include an error boundary for recoverable render failures.
6. Emit a prioritized remediation plan separating `CRITICAL` security/loop fixes from `MODERATE` bundle/hydration improvements and `MINOR` structural cleanups.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt edits instead of guessing when:

1. **Missing or ambiguous target**: No directory path or `.jsx`/`.tsx` component source is provided, or the target directory does not exist.
2. **Unsanitized HTML sink removal uncertain**: Removing or keeping `dangerouslySetInnerHTML` depends on upstream CMS trust guarantees or an external sanitizer not present in the workspace.
3. **Unverified client-boundary push**: Stripping `"use client"` would break downstream third-party client libraries or parent-to-child prop serialization whose call sites cannot be inspected via `search_corpus`.
4. **Unsafe suppression request**: A request asks to ignore `dangerouslySetInnerHTML` XSS risks or keep an unconditional `setState` loop without remediation or documented containment.
5. **Post-compaction drift**: During multi-component refactors or after context compaction, pause before proposing new edits until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/react-component-patterns.md` manually against supplied `.jsx`/`.tsx` files, print `python scripts/audit_react_components.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or table drift:** Audit one route segment or component folder per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath:line> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted refactor state, re-anchor via `read_target` on the active layout/component files and latest saved verifier JSON output, then re-run `verify_state` before proposing further changes.

## Output Contract

```markdown
## React Component Audit - <target>

### Verdict & Summary
- Verdict: `COMPONENT-PASS` | `NEEDS-REFACTOR` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Prioritized Remediation Plan
1. **Security & render loops (`CRITICAL`)**: eliminate or verify-sanitize `dangerouslySetInnerHTML`; fix unconditional `useEffect` `setState` calls.
2. **Bundle, keys & hydration (`MODERATE`)**: push `"use client"` down to interactive leaves, use stable entity keys, add `useEffect` deps, guard `window.`/`document.` access.
3. **Architecture & resilience (`MINOR`)**: collapse fetch waterfalls, remove derived-state effects, add error boundaries, reduce prop drilling.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified upstream sanitizers, or manual error-boundary/waterfall notes.
```

## Gotchas

- Putting `"use client"` on a root layout or static shell pulls every imported subtree into the client JavaScript bundle, even when only one button needs state.
- Mirroring props into `useState` via `useEffect` introduces stale frames and extra renders; compute derived values directly during render instead.
- Using array index as a React `key` corrupts input state and focus whenever items are inserted, deleted, sorted, or filtered.
- Checking `window.` or `document.` during render fails SSR builds and triggers React hydration mismatches even when guarded inconsistently.
- An empty dependency array `[]` with `setMounted(true)` is a common hydration flag and should be separated from unconditional `setState` calls with missing or non-empty dependencies.
