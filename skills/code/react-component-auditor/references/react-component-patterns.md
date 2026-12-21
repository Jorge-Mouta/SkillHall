# React Component Patterns

Reference severity taxonomy, Server/Client boundary rules, hook safety checks, and rendering remedies for `react-component-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Server vs Client Component Boundaries](#server-vs-client-component-boundaries)
- [useEffect Pitfalls and Derived State](#useeffect-pitfalls-and-derived-state)
- [Safe Rendering, Keys, and Hydration](#safe-rendering-keys-and-hydration)
- [Error Boundaries and Prop Drilling](#error-boundaries-and-prop-drilling)
- [Manual Architectural Review Checklist](#manual-architectural-review-checklist)

## Severity Taxonomy

| Severity | Code | Trigger | Impact |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `DANGEROUSLY_SET_INNER_HTML` | `dangerouslySetInnerHTML` prop usage | High-risk XSS sink if input is user-controlled or inadequately sanitized. |
| `CRITICAL` | `USE_EFFECT_UNCONDITIONAL_SET_STATE` | Top-level unconditional `set<Name>(...)` inside `useEffect` with missing or non-empty dependency array | Causes infinite render loops or cascading extra render frames. |
| `MODERATE` | `USE_EFFECT_MISSING_DEPS` | `useEffect(callback)` called with no dependency array | Re-runs side effects after every single render, risking waterfalls and leaked listeners. |
| `MODERATE` | `UNNECESSARY_USE_CLIENT` | `"use client"` / `'use client'` file with zero hooks, event handlers, context, class components, or browser APIs | Bloats client JS bundles by pulling static or layout shells into the browser graph. |
| `MODERATE` | `INDEX_AS_KEY` | `key={index}`, `key={i}`, `key={idx}`, or the `.map` second parameter used as JSX `key` | Breaks DOM identity, local state, and focus during reorders, filters, or deletions. |
| `MODERATE` | `SSR_UNSAFE_GLOBAL_ACCESS` | `window.` or `document.` accessed during render outside effects, handlers, or `typeof` guards | Crashes SSR rendering or triggers hydration mismatches. |
| `MINOR` | Manual findings | Fetch waterfalls, derived-state `useEffect`, prop drilling, missing error boundaries | Degrades responsiveness, maintainability, and fault isolation. |

## Server vs Client Component Boundaries

In App Router codebases, keep files as Server Components by default and push `"use client"` down to the smallest interactive leaf:

- **Keep on the server:** page shells, layouts, static headers/footers, markdown/formatting wrappers, and pure presentational components with no interactivity.
- **Mark `"use client"` only when the module itself uses:**
  - React hooks (`useState`, `useEffect`, `useReducer`, `useRef`, `useContext`, custom `use*` hooks).
  - Event handlers (`onClick`, `onChange`, `onSubmit`, etc.).
  - Client-only APIs (`window`, `document`, `localStorage`, `sessionStorage`, `addEventListener`).
  - Context providers (`createContext`) or class components.
- **Composition tip:** Pass Server Component output as `children` into a Client Component wrapper instead of importing the whole server subtree inside a `"use client"` file.

## useEffect Pitfalls and Derived State

| Anti-Pattern | Risk | Preferred Pattern |
| :--- | :--- | :--- |
| `useEffect(() => { setCount(count + 1); })` | Infinite loop on every render | Derive value during render or update inside the event handler. |
| `useEffect(() => { setFiltered(items.filter(...)); }, [items])` | Extra render pass and stale intermediate state | Compute `const filtered = items.filter(...)` directly in render (or memoize if expensive). |
| `useEffect(() => { fetchA(); })` | Repeated network waterfall on every render | Move initial fetches to Server Components, data loaders, or effect with explicit deps and `AbortController` cleanup. |
| `useEffect(() => { const id = setInterval(...); }, [])` | Timer/listener leak across remounts | Always return a cleanup function (`return () => clearInterval(id)`). |

Note: `useEffect(() => { setMounted(true); }, [])` with an empty dependency array is a recognized hydration pattern and is intentionally not treated as a `CRITICAL` loop.

## Safe Rendering, Keys, and Hydration

- **`dangerouslySetInnerHTML`:**
  - Replace with declarative JSX whenever possible.
  - If raw HTML rendering is strictly required, confirm the string is sanitized at the render boundary with a vetted allowlist sanitizer and document the trust boundary. If trust provenance is unknown, emit `[ESCALATE]`.
- **Stable list keys:**
  - Use a durable entity identifier (`item.id`, `row.slug`).
  - Never use array index unless the list is strictly static, never filtered, never sorted, and never mutated.
- **Browser globals (`window.`, `document.`):**
  - Read browser globals inside `useEffect`, `useLayoutEffect`, or user event handlers (`onClick`, `handleResize`).
  - When checking availability inline, guard with `typeof window !== "undefined"` or `typeof document !== "undefined"`.

## Error Boundaries and Prop Drilling

- **Error boundaries:**
  - Wrap independent route segments, data-fetching widgets, and third-party interactive embeds with an error boundary (or App Router `error.tsx`) so one thrown render does not blank the entire application.
- **Prop drilling:**
  - If props pass untouched through 3 or more intermediate layers, prefer component composition (`children` / render slots) before introducing global context.

## Manual Architectural Review Checklist

1. Check parent layouts and shared UI shells for accidental `"use client"` imports that drag server modules client-side.
2. Trace sequential `useEffect` fetches where a child mounts only after a parent finishes loading; lift requests to run in parallel.
3. Verify asynchronous effects guard against unmounted updates using `AbortController` or a cancellation flag.
4. Confirm critical routes and interactive islands expose fallback UI through an error boundary.
5. Re-run `scripts/audit_react_components.py <target-dir> --format json` after approved refactors to verify zero `CRITICAL` regressions remain.
