# Manifest V3 Browser Extension Checklist

Reference taxonomy and remediation guide for `browser-extension-auditor`. Covers Chrome, Edge, and Firefox extensions using Manifest V3.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Manifest V3 and Host Permissions](#manifest-v3-and-host-permissions)
- [Content Security Policy Rules](#content-security-policy-rules)
- [Content-Script XSS and Dynamic Code Safety](#content-script-xss-and-dynamic-code-safety)
- [MV3 Service-Worker Lifecycle and State](#mv3-service-worker-lifecycle-and-state)
- [Web Accessible Resources Scoping](#web-accessible-resources-scoping)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Store-rejection blockers, remote code risks, or direct XSS/privilege-escalation flaws. | `manifest_version != 3`; invalid `manifest.json`; `<all_urls>` or `*://*/*` in `host_permissions`/`permissions`; `unsafe-eval`, `unsafe-inline`, or remote `https://` script sources in CSP; `innerHTML`, `outerHTML`, `eval(`, or `new Function(` in content scripts. | Verdict `BLOCKED`; must remediate before store submission or release. |
| `MODERATE` | Over-scoped exposure, MV3 lifecycle bugs, or non-trivial hardening gaps. | Broad `http://*/*`/`https://*/*` matches; `<all_urls>` in `content_scripts[].matches`; overly broad `web_accessible_resources` matches; `setInterval(` or `localStorage` in MV3 service worker; mutable top-level in-memory caches in service worker; `innerHTML`/`outerHTML` in popup UI. | Verdict `NEEDS-FIXES`; fix or document explicit store-review justification. |
| `MINOR` | Hygiene improvements or missing metadata that rarely block security review alone. | Legacy MV3 warnings, optional Firefox compatibility hints, or missing `manifest.json` in a non-extension directory. | Address during routine maintenance. |

## Manifest V3 and Host Permissions

- **Required version:** Set `"manifest_version": 3`. Manifest V2 is deprecated across Chromium browsers and must be migrated before submission.
- **Least privilege:**
  - Prefer `"activeTab"` over broad `host_permissions` when actions are triggered by user clicks.
  - Scope `host_permissions` to explicit origins (for example, `"https://api.example.com/*"`).
  - Never place `<all_urls>` or `*://*/*` in `host_permissions` or `permissions` unless the extension is a general-purpose browser utility with documented review justification.
- **Optional permissions:** Move rarely used origins or APIs into `optional_host_permissions` / `optional_permissions` and request them at runtime only when needed.

## Content Security Policy Rules

MV3 requires `content_security_policy` to be an object (commonly with `extension_pages` and optional `sandbox`):

- **Forbidden directives in `extension_pages`:**
  - `'unsafe-eval'`
  - `'unsafe-inline'`
  - Remote executable script origins such as `https://...` or `http://...` in `script-src` or `default-src`
- **Recommended baseline:**
  ```json
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self';"
  }
  ```
- **Remotely hosted code:** Bundle all executable JS/WASM inside the extension package. Remote data (JSON configs) is allowed when validated strictly as data and never executed.

## Content-Script XSS and Dynamic Code Safety

Content scripts share the host page's DOM. Untrusted page text or remote responses written into HTML sinks expose users to XSS:

- **Forbidden sinks in content scripts:**
  - `element.innerHTML = ...`
  - `element.outerHTML = ...`
  - `element.insertAdjacentHTML(...)`
  - `document.write(...)`
  - `eval(...)`
  - `new Function(...)`
- **Safe replacements:**
  - Use `element.textContent = value` for text insertion.
  - Build elements explicitly with `document.createElement(...)`, `setAttribute(...)`, and `appendChild(...)`.
  - When sanitizing unavoidable rich HTML, use a vetted sanitizer bundled locally and keep strict attribute allowlists.
- **Message validation:** Validate `sender.id` and payload schemas inside `chrome.runtime.onMessage` listeners before acting on messages from content scripts or external origins.

## MV3 Service-Worker Lifecycle and State

MV3 background service workers are event-driven and suspended when idle (often within 30 seconds):

- **Timers:** Replace `setInterval(...)` and long-running `setTimeout(...)` loops with `chrome.alarms.create(...)` and `chrome.alarms.onAlarm.addListener(...)`.
- **State persistence:** Replace top-level mutable in-memory state (`let cache = {}`, `var items = []`, `new Map()`, `new Set()`) with `chrome.storage.local` (persistent) or `chrome.storage.session` (cleared on browser close).
- **DOM APIs unavailable:** Service workers cannot access `window`, `document`, or `localStorage`. Use `chrome.storage` instead of `localStorage`.
- **Top-level listeners:** Register all `chrome.*` event listeners synchronously at the top level of the service worker so wake-up events are never missed.

## Web Accessible Resources Scoping

In MV3, `web_accessible_resources` must be an array of objects containing `resources` and `matches` (or `extension_ids`):

- Avoid `"matches": ["<all_urls>"]`, `"*://*/*"`, `"http://*/*"`, or `"https://*/*"` because broad exposure enables extension fingerprinting by arbitrary sites.
- Restrict `matches` to the exact origins that genuinely need to load the resource, and set `"use_dynamic_url": true` where supported.
- Never expose internal scripts, debug configs, or sensitive extension pages in `web_accessible_resources`.
