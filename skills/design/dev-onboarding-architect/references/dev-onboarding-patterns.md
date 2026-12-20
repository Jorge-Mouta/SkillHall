# Developer Onboarding Patterns

Reference contract for `design/dev-onboarding-architect`. Load this document
before designing, auditing, or refactoring hero quickstart cards and
copy-paste onboarding widgets.

## Table of Contents

1. [Anatomy of a High-Trust Hero Quickstart Card](#1-anatomy-of-a-high-trust-hero-quickstart-card)
2. [Multi-Mode Tablist Accessibility Contract](#2-multi-mode-tablist-accessibility-contract)
3. [Copy Feedback and Collapsible Payload Preview](#3-copy-feedback-and-collapsible-payload-preview)
4. [Plain-English Surface vs. Under-the-Hood Detail](#4-plain-english-surface-vs-under-the-hood-detail)
5. [Above-the-Fold Height Budget](#5-above-the-fold-height-budget)
6. [Zero Pre-Auth Friction and Honest Output](#6-zero-pre-auth-friction-and-honest-output)

---

## 1. Anatomy of a High-Trust Hero Quickstart Card

A first-10-seconds quickstart card answers three questions without scrolling:
what does this do, what exact text will I copy, and what happens next?

```text
+-------------------------------------------------------------------------+
| [Mode: Paste to Agent] [CLI] [Direct URL]      Step 1 -> Step 2 -> Step 3 |
| Give your agent one setup instruction to match your repo automatically. |
| +----------------------------------------------------+  +-----------+   |
| | Read ./llms.txt and pick verified skills for...    |  | Copy      |   |
| +----------------------------------------------------+  +-----------+   |
| [v Show full prompt]                                    Copied! (live)  |
+-------------------------------------------------------------------------+
```

Required structural parts:

1. **Semantic container:** `<section>` or `<div>` with `role="region"`, a
   clear `aria-label`, and an identifying hook (`bootstrap`, `quickstart`,
   `onboarding`, or `install`).
2. **Plain-English outcome line:** One concise sentence stating the user
   result with zero internal jargon.
3. **3-step micro-flow strip:** Compact expectation line such as
   `1. Copy -> 2. Paste into agent -> 3. Approve suggested steps`.
4. **Mode switcher (`role="tablist"`):** Optional when only one install method
   exists; mandatory when offering two or more entry vectors.
5. **Visible monospace command/prompt bar:** Actual copyable text inside a
   visible `<code>` or `<pre>` directly adjacent to the Copy button.
6. **One-click Copy button:** Clear label (`Copy`, `Copy command`, or
   `Copy prompt`), accessible `aria-label`, icon/label swap on success, and a
   polite live-region announcement.
7. **Collapsible payload preview:** Shown when the copied payload spans
   multiple lines or benefits from an example output trace.

---

## 2. Multi-Mode Tablist Accessibility Contract

When offering multiple entry methods (`Paste to Agent` | `CLI` | `Direct URL`
or `curl` | `uv` | `pip` | `Docker`), implement full tablist semantics:

- Wrap tab buttons in `role="tablist"` with a descriptive `aria-label`.
- Mark every trigger `<button type="button" role="tab">`.
- Set `aria-selected="true"` on the active tab and `"false"` on inactive tabs.
- Set `aria-controls="<panel-id>"` on each tab pointing to a unique
  `role="tabpanel"` element in the same HTML document.
- Hide inactive panels with `hidden`; keep `tabindex="0"` only on the active
  tab and `tabindex="-1"` on inactive tabs (roving tabindex).
- Handle keyboard navigation: `ArrowRight` / `ArrowLeft` move focus and wrap,
  `Home` jumps to the first tab, and `End` jumps to the last tab.

### Reference Markup

```html
<section class="quickstart-card" id="quickstart" role="region" aria-label="Quickstart setup">
  <div class="quickstart-top">
    <div class="quickstart-tabs" role="tablist" aria-label="Setup mode">
      <button id="tab-agent" type="button" role="tab" aria-selected="true" aria-controls="panel-agent" tabindex="0">Paste to Agent</button>
      <button id="tab-cli" type="button" role="tab" aria-selected="false" aria-controls="panel-cli" tabindex="-1">CLI</button>
      <button id="tab-url" type="button" role="tab" aria-selected="false" aria-controls="panel-url" tabindex="-1">Direct URL</button>
    </div>
    <p class="quickstart-flow">1. Copy -> 2. Run or paste -> 3. Review output</p>
  </div>

  <p class="quickstart-outcome">Inspect your repo once and load only the verified workflows it needs.</p>

  <div id="panel-agent" role="tabpanel" aria-labelledby="tab-agent">
    <div class="copy-bar">
      <code id="agent-cmd">Read ./llms.txt and pick the matching workflows for this repository.</code>
      <button type="button" class="copy-btn" data-copy-target="agent-cmd" aria-label="Copy setup prompt">Copy</button>
    </div>
  </div>

  <div id="panel-cli" role="tabpanel" aria-labelledby="tab-cli" hidden>
    <div class="copy-bar">
      <code id="cli-cmd">python scripts/resolve_stack.py . --format json</code>
      <button type="button" class="copy-btn" data-copy-target="cli-cmd" aria-label="Copy CLI command">Copy</button>
    </div>
  </div>

  <div id="panel-url" role="tabpanel" aria-labelledby="tab-url" hidden>
    <div class="copy-bar">
      <code id="url-cmd">./llms.txt</code>
      <button type="button" class="copy-btn" data-copy-target="url-cmd" aria-label="Copy direct URL">Copy</button>
    </div>
  </div>

  <div class="quickstart-disclosure">
    <button id="preview-toggle" type="button" aria-expanded="false" aria-controls="preview-panel">
      Show full prompt &amp; sample trace
    </button>
    <span id="copy-status" class="sr-only" aria-live="polite"></span>
  </div>

  <div id="preview-panel" class="quickstart-preview" hidden>
    <pre id="full-payload-preview"><code>1. Scan top-level files
2. Match tasks against the catalog index
3. Present recommended additions for approval</code></pre>
  </div>
</section>
```

---

## 3. Copy Feedback and Collapsible Payload Preview

- **Copy action feedback:** Swap the icon to a checkmark and update the button
  label (e.g., `Copy` -> `Copied`) for 1.8 to 2.4 seconds. Update a separate
  `aria-live="polite"` status node so screen readers hear confirmation without
  stealing focus.
- **No silent copy failure:** If `navigator.clipboard.writeText` rejects in an
  insecure or restricted context, fall back to selecting the visible `<code>`
  range and announce `"Press Ctrl+C to copy"` via `aria-live="polite"`.
- **Safe text handling:** Populate dynamic snippets and trace previews using
  `textContent`, never `innerHTML`, so untrusted repo names or query values
  cannot inject markup.
- **Disclosure state:** Declare `aria-expanded="false"` on the preview toggle
  and `hidden` on the preview panel directly in initial HTML so the card never
  flashes expanded before scripts run.

### Minimal Keyboard + Copy Script Pattern

```javascript
function wireQuickstart(root) {
  const tabs = Array.from(root.querySelectorAll('[role="tab"]'));
  const statusEl = root.querySelector('[aria-live="polite"]');

  function activateTab(nextTab) {
    tabs.forEach((tab) => {
      const selected = tab === nextTab;
      tab.setAttribute("aria-selected", String(selected));
      tab.setAttribute("tabindex", selected ? "0" : "-1");
      const panelId = tab.getAttribute("aria-controls");
      const panel = panelId ? document.getElementById(panelId) : null;
      if (panel) panel.hidden = !selected;
    });
    nextTab.focus();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activateTab(tab));
    tab.addEventListener("keydown", (event) => {
      let target = index;
      if (event.key === "ArrowRight") target = (index + 1) % tabs.length;
      else if (event.key === "ArrowLeft") target = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = tabs.length - 1;
      else return;
      event.preventDefault();
      activateTab(tabs[target]);
    });
  });

  root.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const src = document.getElementById(btn.dataset.copyTarget);
      if (!src) return;
      try {
        await navigator.clipboard.writeText(src.textContent || "");
        if (statusEl) statusEl.textContent = "Copied to clipboard.";
      } catch {
        if (statusEl) statusEl.textContent = "Select the command text to copy.";
      }
    });
  });
}
```

---

## 4. Plain-English Surface vs. Under-the-Hood Detail

Keep the surface layer immediately scannable while honoring technical
evaluators one click deeper:

| Surface (always visible) | Under the hood (collapsible preview) |
|---|---|
| Plain-English outcome sentence | Full multi-line prompt or shell script |
| 1-line `Step 1 -> Step 2 -> Step 3` flow | Expected CLI output or trace sample |
| Short single-line command in monospace | Verification digests, flags, and fallback flags |
| Clear Copy button label | Security guarantees and offline notes |

Avoid crypto terms, internal enum names, or build-pipeline jargon in the
outcome line. Reserve exact flags, checksums, and schemas for the expanded
preview drawer.

---

## 5. Above-the-Fold Height Budget

- **Desktop (`1440x900`) collapsed height:** Keep the quickstart card at
  `<= 140px` tall so the primary catalog, search results, or workspace remain
  clearly visible above the fold.
- **Horizontal scroll on mobile (`390x844`):** Let the `<code>` bar scroll
  horizontally (`overflow-x: auto; white-space: nowrap`) inside its container
  while keeping the Copy button pinned and visible without causing page-level
  overflow.
- **Respect reduced motion:** Gate checkmark transitions and disclosure fades
  behind `@media (prefers-reduced-motion: reduce)`.

---

## 6. Zero Pre-Auth Friction and Honest Output

- **No login walls:** Never hide quickstart commands behind `"Sign up to view"`,
  `"Create account to copy"`, `"Enter email to unlock"`, or similar gates.
- **No fabricated metrics:** Never display invented install counts, fake star
  badges, or unverified speedup claims inside the quickstart strip.
- **Relative and environment-safe URLs:** Prefer `./` subpath-safe links for
  same-origin assets (`./llms.txt`, `./api/v1/index.json`) so deployments on
  subpaths and local previews both resolve cleanly.
