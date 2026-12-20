---
name: dev-onboarding-architect
description: Design and audit zero-friction first-10-seconds developer tool hero onboarding and interactive quickstart widgets for CLIs, runtimes, libraries, and skill registries. Use when adding or auditing a visible monospace copy-paste command bar, accessible multi-mode install tabs, plain-English 3-step micro-flows, or collapsible full-payload previews above the fold. Do not use for multi-page documentation architecture, general color token systems, full-site SEO directory builds, or backend user authentication flows.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "onboarding,quickstart,hero,copy-command,dx,activation"
  status: "VERIFIED"
---

# dev-onboarding-architect

Turn the first 10 seconds on a developer tool page into a transparent,
copy-paste-first quickstart experience. Keep the real command, prompt, or URL
visible beside the Copy button, compress expectations into a plain-English
3-step micro-flow, and hold collapsed height within the desktop above-the-fold
budget.

## Inputs Expected

- Target directory containing HTML templates, client JS, and CSS (default:
  `site`).
- Supported installation or entry vectors (for example `Paste to Agent`, `CLI`,
  `Direct URL`, or `curl`, `uv`, `pip`, `Docker`).
- Exact copyable command, prompt, or URL strings verified against the
  repository—never invented placeholders.
- Expected collapsed height ceiling on desktop `1440x900` (default: `<= 140px`).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: inventory HTML, CSS, and client JS files in scope.
- `read_target`: inspect hero quickstart markup, tab switching, copy handlers,
  and collapsible payload previews.
- `search_corpus`: locate `bootstrap`, `quickstart`, `onboarding`, `install`
  containers, `role="tablist"`, `aria-controls`, `aria-expanded`, and
  signup-wall phrasing.
- `run_verifier`: run deterministic onboarding checks via script.
- `propose_diff`: draft minimal markup, CSS, and JS patches inside owned paths.
- `verify_state`: confirm zero `CRITICAL` findings and intact quickstart wiring.
- `emit_report`: deliver the structured onboarding audit and remediation plan.

## Execution Protocol

1. **Load design contracts.** Read `references/dev-onboarding-patterns.md`
   before proposing markup or layout changes so tab semantics, height budgets,
   and plain-English framing stay consistent.
2. **Audit deterministically first.** Execute via `run_verifier`:
   - `python scripts/audit_dev_onboarding.py <target-dir> --dry-run --format json`
   - `python scripts/audit_dev_onboarding.py <target-dir> --format json`
   Treat missing visible `<code>`/`<pre>` preview alongside a copy button,
   broken `aria-controls` on onboarding tabs or preview disclosures, invalid
   `aria-expanded`/`aria-selected`, and signup-wall phrasing as `CRITICAL`.
3. **Make copy-paste transparent.** Display the real command, prompt, or URL
   inside a styled monospace bar directly beside a one-click Copy button with
   an accessible label, checkmark swap, and `aria-live="polite"` confirmation.
   Never ship mystery-meat buttons that copy hidden text.
4. **Wire accessible multi-mode switching.** When offering two or more entry
   vectors, wrap triggers in `role="tablist"` with `role="tab"`, accurate
   `aria-selected`, valid `aria-controls`, matching `role="tabpanel"`, roving
   `tabindex`, and `ArrowLeft`/`ArrowRight`/`Home`/`End` keyboard navigation.
5. **Pair plain-English outcome with a 3-step micro-flow.** Lead with what the
   tool does for the user in plain language (zero internal jargon or crypto
   terms on the surface) plus a 1-line `Step 1 -> Step 2 -> Step 3` strip.
6. **Contain long payloads progressively.** Keep the collapsed quickstart card
   compact (`<= 140px` on `1440x900`) so primary catalog or content stays above
   the fold. Place multi-line prompts, scripts, or sample traces behind a
   collapsed disclosure (`aria-expanded="false"`, valid `aria-controls`,
   `hidden` by default). Render untrusted or dynamic text with `textContent`.
7. **Re-verify after edits.** Apply patches via `propose_diff`, then re-run
   `scripts/audit_dev_onboarding.py <target-dir> --format json` via
   `verify_state` and confirm exit code `0`.

## STOP and Escalation Rules

- `STOP` if a copy button copies a hidden command, prompt, or URL with no
  visible `<code>` or `<pre>` preview inside the quickstart widget.
- `STOP` if the hero quickstart card expands beyond the above-the-fold budget
  on `1440x900` by default and pushes primary catalog/content below the fold.
- `STOP` if quickstart instructions or copy buttons are gated behind login,
  email capture, or signup walls (`Sign up to view`, `Create account to copy`,
  `Enter email to unlock`).
- `STOP` if continuing a multi-file refactor after context compaction without
  re-reading the active HTML/JS targets on disk.
- `ESCALATE` when copyable install commands depend on unverified URLs,
  unpublished packages, or missing environment defaults.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No script runner (`run_verifier` unavailable):** Audit container presence,
  visible `<code>`/`<pre>` preview, `role="tablist"`/`role="tab"`/`aria-selected`,
  `aria-controls`/`aria-expanded`, copy-button labels, and signup-wall strings
  manually from source; tag results `[UNVERIFIED-LOCAL-RUN]` and print
  `python scripts/audit_dev_onboarding.py <target-dir> --format json`.
- **Compact output surface or table drift:** Emit tagged lines instead of
  Markdown tables:
  `CHECK: <name> | SEV: <CRITICAL|MODERATE|INFO> | LOC: <file:line> | FIX: <change>`
- **Post-compaction re-anchor rule:** After any context compaction or session
  reset, call `read_target` on the modified HTML/JS files and re-inspect the
  latest verifier JSON output via `verify_state` before proposing further diffs
  or issuing a pass verdict.

## Output Contract

```markdown
## Dev onboarding report

### Scope and height budget
- Target directory, entry modes covered, and collapsed desktop height target (`<= 140px` on `1440x900`)

### Findings
| Severity | Check | File:Line | Evidence | Minimal fix |
|---|---|---|---|---|

### Quickstart contract checklist
- Visible monospace preview beside Copy button
- Accessible mode tabs (`role="tablist"`, `role="tab"`, `aria-selected`, `aria-controls`)
- Plain-English outcome + 3-step micro-flow
- Collapsed full-payload preview (`aria-expanded`, `aria-controls`, `hidden`)
- Zero pre-auth friction and honest output (relative/environment-safe URLs)

### Verification evidence
- Raw verifier command, exit code, and finding counts (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations and next step
- `[ESCALATE]` / `[STOP]` items or `none`, plus one concrete next action
```

## Gotchas

- **Mystery-meat copy buttons erode trust instantly:** Developers inspect a
  command before pasting it into a terminal or agent; hiding the payload
  behind an icon kills activation.
- **Unexpanded by default matters:** Showing a 30-line setup prompt open inside
  the hero turns a quickstart strip into a wall of text and buries the catalog.
- **Internal jargon on the surface scares first-time users:** Keep hash
  verification, digest algorithms, and trace schemas inside the expandable
  preview while keeping the top line outcome-focused.
- **Wrong skill boundary:** Hand off multi-page docs architecture to
  `writing/technical-document-architect`, color tokens to
  `design/web-color-architect`, full-site SEO directories to
  `ops/programmatic-seo-architect`, toolbar density to
  `design/progressive-ux-architect`, and prose tightening to
  `writing/developer-copy-editor`.
