# Progressive Disclosure Patterns

Reference specification for `design/progressive-ux-architect`. Load this guide
before classifying controls, designing collapsible filter panels, or wiring
disclosure persistence.

## Table of Contents

1. [Three-Layer Complexity Budget](#1-three-layer-complexity-budget)
2. [Accessible Toggle Contract](#2-accessible-toggle-contract)
3. [Active-State Visibility Invariant](#3-active-state-visibility-invariant)
4. [URL Deep-Link Auto-Expand and Persistence](#4-url-deep-link-auto-expand-and-persistence)
5. [Overlap and Comparison Guidance Pattern](#5-overlap-and-comparison-guidance-pattern)
6. [Anti-Patterns Checklist](#6-anti-patterns-checklist)

---

## 1. Three-Layer Complexity Budget

Every interactive control belongs to exactly one layer based on frequency of
use by a first-time visitor versus a repeat power user.

| Layer | Name | Default state | What belongs here | Budget rule |
|---|---|---|---|---|
| **Layer 1** | Essential | Always visible above the fold | Primary search input or core action, top-level navigation/categories, scannable result items, active-filter summary bar, and the single disclosure toggle | Keep non-hidden toolbar controls `<= 8` (adjustable via `--max-visible-toolbar-controls`) |
| **Layer 2** | On-Demand | Collapsed (`hidden`) on initial load | Secondary facet filters, sort selectors, view switches (cards/table), copy-format toggles, starter packs, export options | Behind an accessible toggle with a live count badge whenever non-default Layer 2 values are active |
| **Layer 3** | Deep | Closed until an item is selected | Detailed specifications, audit receipts, raw JSON/CLI snippets, changelog notes, and plain-English "When to choose X vs Y" comparisons | Drawer, modal, or dedicated inspector panel that restores focus to the trigger on close |

**Decision rule:** If removing a control from initial view prevents a brand-new
user from completing the core task, it stays in Layer 1. If it refines,
reformats, or accelerates the task, it moves to Layer 2. If it inspects a single
item deeply, it moves to Layer 3.

---

## 2. Accessible Toggle Contract

Layer 2 disclosure triggers and panels must satisfy four structural rules on
initial HTML load (before any client script runs):

1. **Native button trigger:** Use `<button type="button">` rather than a
   clickable `<div>` or `<span>`.
2. **Explicit relationship:** Set `aria-controls="<panel-id>"` pointing to an
   exact, unique `id` in the same HTML document.
3. **Explicit initial state:** Set `aria-expanded="false"` on the trigger when
   collapsed by default (never omit `aria-expanded`).
4. **Native collapsed target:** Put the `hidden` attribute (or
   `aria-hidden="true"` when animated with CSS transitions) on the controlled
   panel in initial HTML so it never flashes expanded before hydration.

### Reference Markup

```html
<div class="toolbar" role="toolbar" aria-label="Catalog controls">
  <input id="search-input" type="search" placeholder="Search items" />
  <button
    id="tools-toggle"
    type="button"
    aria-expanded="false"
    aria-controls="tools-panel"
  >
    Tools &amp; Filters
    <span id="tools-active-count" class="count-badge" hidden>0</span>
  </button>
</div>

<!-- Active chips live OUTSIDE #tools-panel so they stay visible when collapsed -->
<div id="active-filters-bar" class="active-filters" hidden aria-live="polite">
  <div id="active-filter-chips"></div>
  <button id="clear-filters" type="button">Reset filters</button>
</div>

<section id="tools-panel" class="tools-panel" hidden aria-label="Advanced filters and tools">
  <select id="sort-select" aria-label="Sort results"></select>
  <button id="view-switch" type="button">Table view</button>
</section>
```

---

## 3. Active-State Visibility Invariant

**Rule:** Never hide applied state inside a closed container.

When a user applies a filter, switches sort order away from default, or opens a
scoped starter pack and then collapses Layer 2 (or arrives via a shared link):

- The **active count badge** inside the disclosure trigger displays the number
  of non-default Layer 2 options currently active (hidden when `0`).
- **Active filter chips** sit outside `#tools-panel` inside `#active-filters-bar`,
  each removable individually with a clear button label (`Remove filter: <name>`).
- A **Reset / Clear all** control stays visible whenever at least one filter
  is active so recovery is always one click away.

---

## 4. URL Deep-Link Auto-Expand and Persistence

Layer 2 open/closed state follows a strict priority order on page load:

1. **Incoming deep-link parameter (`URLSearchParams`)** — highest priority. If
   the URL explicitly sets a Layer 2 parameter (for example `?view=table`,
   `?tag=security`, `?pack=starter`, or `?sort=name`), auto-expand Layer 2 so
   the visitor immediately sees the control producing the current view.
2. **Saved user preference (`localStorage`)** — second priority. If no Layer 2
   deep-link parameter is present, restore the user's last manual toggle state.
3. **Default collapsed** — fallback for first-time visitors with no URL flags
   and no saved preference.

### Reference Pattern (Client Script)

```javascript
const STORAGE_KEY = "app.disclosure.toolsOpen";
const LAYER2_PARAMS = ["view", "tag", "pack", "sort"];

function readSavedOpen() {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

function writeSavedOpen(isOpen) {
  try {
    window.localStorage.setItem(STORAGE_KEY, isOpen ? "1" : "0");
  } catch {
    // Storage may be blocked in private or sandboxed contexts.
  }
}

function hasLayer2DeepLink(search = window.location.search) {
  const params = new URLSearchParams(search);
  return LAYER2_PARAMS.some((key) => {
    const val = params.get(key);
    return val !== null && val.trim() !== "";
  });
}

function setPanelOpen(toggle, panel, isOpen, persist = false) {
  toggle.setAttribute("aria-expanded", String(isOpen));
  panel.hidden = !isOpen;
  if (persist) {
    writeSavedOpen(isOpen);
  }
}

const initialOpen = hasLayer2DeepLink() ? true : readSavedOpen();
setPanelOpen(toggleBtn, toolsPanel, initialOpen, false);
```

Notice that auto-expanding from a deep link passes `persist = false` so a
temporary shared link does not permanently overwrite the user's default
preference.

---

## 5. Overlap and Comparison Guidance Pattern

When two or more items look similar in a catalog or tool picker, beginners
freeze instead of choosing. Apply a two-step pattern:

- **Layer 1 compact indicator:** Show at most one short, neutral marker such as
  `2 related` or `Compare` next to the item metadata without creating pill soup.
- **Layer 3 structured comparison block:** Inside the detail drawer/inspector,
  include plain-English guidance explaining when to pick each option:

| Option | Choose this when | Skip this when |
|---|---|---|
| **Option A** | You need fast, single-step defaults with minimal setup | You need fine-grained override controls or custom schemas |
| **Option B** | You already maintain explicit configuration and need deep control | You are exploring the workflow for the first time |

Avoid jargon or vague marketing words ("better", "more powerful"). Describe
concrete triggers and trade-offs.

---

## 6. Anti-Patterns Checklist

- **Filter wall above the fold:** Rendering 10+ selects, checkboxes, and mode
  buttons before the primary results or workspace.
- **Feature deletion disguised as simplicity:** Dropping power-user switches
  instead of moving them into Layer 2 or Layer 3.
- **Ghost filters:** Showing a narrowed result set while the active filters are
  trapped inside a closed panel with no visible chip or reset trigger.
- **Dangling `aria-controls`:** Renaming a panel `id` without updating the
  trigger button.
- **Stale deep links:** Respecting `localStorage = "0"` even when `?view=table`
  or `?pack=starter` is explicitly present in the URL.
- **Flash of expanded chrome:** Adding `hidden` only after JavaScript executes
  instead of declaring it directly in the initial HTML markup.
