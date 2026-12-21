---
name: browser-extension-auditor
description: Audit Chrome, Edge, and Firefox browser extensions (manifest.json, background service workers, content scripts, and popup UI) for Manifest V3 compliance, over-scoped wildcard host permissions, unsafe CSP directives, content-script XSS sinks, and MV3 service-worker state-loss pitfalls. Use when reviewing extension manifests, pre-store-submission checks, or MV2-to-MV3 migrations. Use browser-manifest-adapter for per-browser manifest strategy and Firefox MV2 compatibility. Do not use for Firefox MV2 package audits or auditing standard static marketing websites, designing web CSS color tokens, auditing React Native mobile apps, or scanning backend Python APIs.
license: MIT
metadata:
  version: "1.1.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "browser-extension,manifest-v3,chrome,firefox,edge,security"
  status: "VERIFIED"
---

# browser-extension-auditor

Audit browser extension packages for Manifest V3 compliance, least-privilege permissions, content security policy hygiene, content-script DOM safety, and ephemeral service-worker reliability. Run the deterministic static verifier first, verify every finding against `manifest.json` and extension source files, and emit a prioritized remediation report.

## Inputs Expected

- Target extension directory path (`<target-dir>`) containing `manifest.json` and extension source files (`.js`, `.mjs`, `.ts`, `.tsx`, `.jsx`).
- Optional target browser set (`chrome`, `edge`, `firefox`) when browser-specific MV3 differences apply.
- Optional justification list for any broad host matches or `web_accessible_resources` patterns required by core extension behavior.

## Abstract Capability Contract

- `list_workspace`: locate `manifest.json`, background service workers, content scripts, and popup UI assets without mutating files.
- `read_target`: inspect manifest permissions, CSP strings/objects, `web_accessible_resources`, and script sources.
- `search_corpus`: trace message-passing callers, storage keys, alarm schedules, and DOM injection sinks across extension files.
- `run_verifier`: execute `scripts/audit_browser_extension.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal least-privilege manifest updates, hardened CSP directives, safe DOM writes, and `chrome.storage`/`chrome.alarms` migrations.
- `verify_state`: re-run the verifier after fixes and confirm `critical=0` and raw JSON output on disk.
- `emit_report`: output a prioritized readiness verdict (`READY`, `NEEDS-FIXES`, `BLOCKED`) with file-level evidence and remediation steps.

## Execution Protocol

1. Load `references/manifest-v3-checklist.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, MV3 CSP rules, permission scoping guide, and service-worker lifecycle rules.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_browser_extension.py <target-dir> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-submission checks, re-run without `--dry-run`: `python scripts/audit_browser_extension.py <target-dir> --format json`.
3. Audit `manifest.json` via `read_target`:
   - For this MV3 audit profile, confirm `manifest_version` equals `3`; treat MV2 or missing versions as `CRITICAL` for MV3 compliance. This does not establish Firefox MV2 compatibility.
   - Flag `<all_urls>` or `*://*/*` in `host_permissions` or `permissions` as `CRITICAL` and narrow to exact required origins or `activeTab`.
   - Flag `unsafe-eval`, `unsafe-inline`, or remote `https://`/`http://` script sources in `content_security_policy` as `CRITICAL`.
   - Review `web_accessible_resources` match patterns and flag overly broad wildcards as `MODERATE`.
4. Inspect content scripts and popup UI scripts for XSS and dynamic code execution:
   - Flag `innerHTML`, `outerHTML`, `eval(`, and `new Function(` in content scripts as `CRITICAL`; replace with `textContent`, DOM builders, or strict sanitization.
   - Trace message handlers (`onMessage`) with `search_corpus` to ensure untrusted page data is never executed or injected as raw HTML.
5. Inspect MV3 background service workers for state-loss and lifecycle bugs:
   - Flag `setInterval(` (`MODERATE`) and recommend `chrome.alarms` for periodic work.
   - Flag `localStorage` usage (`MODERATE`) and top-level mutable in-memory caches (`MODERATE`); migrate persisted state to `chrome.storage.local` or `chrome.storage.session`.
6. Produce minimal, reversible remediation diffs and re-run `scripts/audit_browser_extension.py` via `verify_state` when edits are applied.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release-readiness approval when:

1. **Missing or unreadable target**: No extension directory, `manifest.json`, or source excerpt is supplied, or the target path does not exist.
2. **Manifest V2 or invalid manifest**: `manifest_version` is not `3` or `manifest.json` fails to parse as valid JSON.
3. **Unjustified broad host access**: `<all_urls>` or `*://*/*` appears in `host_permissions` or `permissions` without explicit user-approved justification and store-review rationale.
4. **Remote code or unsafe eval CSP**: `content_security_policy` allows `unsafe-eval`, `unsafe-inline`, or remote executable script origins.
5. **Multi-pass audit drift**: During multi-extension or post-compaction audits, stop before issuing a final verdict until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/manifest-v3-checklist.md` manually against the supplied `manifest.json` and script excerpts, print `python scripts/audit_browser_extension.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or truncated extension tree:** Audit `manifest.json`, then service worker, then content scripts one file group per pass using plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After context compaction or lost session state, re-anchor via `read_target` on `manifest.json` and the latest verifier JSON output on disk, then re-run `verify_state` before emitting a final verdict.

## Output Contract

```markdown
## Browser Extension Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-FIXES` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `manifests=<n> | files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Manifest & permissions**: narrow host permissions, lock CSP, and scope `web_accessible_resources`.
2. **Content scripts & UI**: replace unsafe DOM/eval sinks with safe text/node APIs.
3. **Service worker durability**: replace `setInterval`, `localStorage`, and mutable globals with `chrome.alarms` and `chrome.storage`.

### Escalations & Gaps
- Any `[ESCALATE]` items, browser-specific caveats (Chrome/Edge/Firefox), or skipped checks.
```

## Gotchas

- MV3 service workers terminate after short idle periods; `setInterval` timers stop firing and in-memory globals reset unexpectedly.
- Using `activeTab` instead of `<all_urls>` grants temporary access on explicit user gesture and avoids store-review rejection.
- Even when `chrome.scripting` replaces inline script injection, assigning untrusted strings to `innerHTML` in a content script still creates DOM XSS in the host page context.
- Firefox MV3 supports `background.scripts` alongside service-worker patterns; check target browser compatibility before deleting fallback keys.
