---
name: mobile-app-readiness-auditor
description: Audit mobile application repositories (React Native, Expo, Flutter, iOS Info.plist, and Android AndroidManifest.xml) for store-rejection permission traps, cleartext HTTP traffic, debuggable release flags, unvalidated deep links, missing offline error handling, and hardcoded production keys. Use when preparing mobile apps for App Store or Google Play review or checking platform manifests before release. Do not use for auditing CSS touch target ergonomics on web pages, auditing Chrome Manifest V3 browser extensions, writing backend SQL migrations, or designing SVG app logos.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "mobile,ios,android,react-native,expo,flutter,store-review"
  status: "VERIFIED"
---

# mobile-app-readiness-auditor

Audit mobile application repositories for App Store and Google Play rejection risks, insecure transport configuration, excessive or undocumented platform permissions, exposed Android components, and unsafe production endpoints. Run the deterministic static verifier first, confirm findings against manifests and source code, and emit a prioritized readiness verdict.

## Inputs Expected

- Target mobile repository path (`<target-dir>`) containing any combination of `AndroidManifest.xml`, `Info.plist`, `app.json`, `pubspec.yaml`, and mobile source files (`.js`, `.jsx`, `.ts`, `.tsx`, `.dart`).
- Optional target store scope (`ios`, `android`, or both) and product justification for sensitive permissions.
- Optional deep-link domain list when validating App Links or Universal Links configuration.

## Abstract Capability Contract

- `list_workspace`: locate platform manifests, Expo/Flutter config files, and mobile source modules without modifying files.
- `read_target`: inspect `AndroidManifest.xml`, `Info.plist`, `app.json`, `pubspec.yaml`, and flagged source lines.
- `search_corpus`: trace deep-link handlers, permission prompts, network clients, and offline fallback paths across the codebase.
- `run_verifier`: execute `scripts/audit_mobile_readiness.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal manifest hardening edits, HTTPS endpoint updates, usage-description strings, and permission removals.
- `verify_state`: re-run the verifier after fixes and verify raw JSON output on disk confirms `critical=0`.
- `emit_report`: output a prioritized readiness verdict (`READY`, `NEEDS-FIXES`, `BLOCKED`) with file-level evidence and remediation steps.

## Execution Protocol

1. Load `references/mobile-store-readiness.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, iOS privacy-key requirements, Android permission scoping, deep-link validation, and offline error-handling checks.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_mobile_readiness.py <target-dir> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or release checks, re-run without `--dry-run`: `python scripts/audit_mobile_readiness.py <target-dir> --format json`.
3. Audit Android transport, debug, and component configuration via `read_target`:
   - Flag `android:usesCleartextTraffic="true"` and `android:debuggable="true"` as `CRITICAL`.
   - Flag dangerous permissions (`READ_CONTACTS`, `ACCESS_BACKGROUND_LOCATION`, `READ_SMS`, and related sensitive grants) as `MODERATE` unless explicitly justified and matched with in-app rationale.
   - Flag exported `<activity>`, `<receiver>`, or `<service>` components lacking `android:permission` (outside launcher activities) as `MODERATE`.
4. Audit iOS and Expo privacy & transport settings:
   - Flag `NSAllowsArbitraryLoads` set to `true` in `Info.plist` or `app.json` as `CRITICAL`.
   - Flag any iOS privacy key (`NS*UsageDescription`) with an empty, whitespace-only, or placeholder value as `CRITICAL`.
5. Inspect mobile source code and deep-link handling via `search_corpus`:
   - Flag non-localhost `http://` API endpoints and hardcoded production key patterns as `CRITICAL`.
   - Review deep-link intents (`android:autoVerify` for `https` App Links) and verify offline/network failure states degrade gracefully with retry UI instead of unhandled crashes.
6. Provide minimal remediation diffs and re-run `scripts/audit_mobile_readiness.py` via `verify_state` after approved edits.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt store-submission approval when:

1. **Missing or unreadable target**: No mobile repository path, manifest, or source excerpt is supplied, or the target directory does not exist.
2. **Cleartext transport or debuggable build**: `usesCleartextTraffic="true"`, `NSAllowsArbitraryLoads` `true`, or `android:debuggable="true"` is enabled without an approved debug-only build-variant boundary.
3. **Missing iOS privacy usage descriptions**: Any `NS*UsageDescription` key is blank or placeholder, which causes automatic App Store rejection.
4. **Hardcoded production credentials or HTTP APIs**: Release code contains non-localhost `http://` endpoints or embedded production keys.
5. **Multi-step release drift**: After context compaction or multi-platform edits, stop before approving submission until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/mobile-store-readiness.md` manually against the supplied manifests and source snippets, print `python scripts/audit_mobile_readiness.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large monorepo:** Audit `AndroidManifest.xml`, `Info.plist`, `app.json`/`pubspec.yaml`, and API client modules in separate passes using plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After context compaction or lost session state, re-anchor via `read_target` on platform manifests and the latest verifier JSON output on disk, then re-run `verify_state` before issuing a final release verdict.

## Output Contract

```markdown
## Mobile App Readiness Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-FIXES` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `manifests=<n> | files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Transport & build flags**: enforce HTTPS/ATS and disable debuggable flags for release variants.
2. **Permissions & privacy strings**: remove unneeded dangerous grants and write clear iOS usage descriptions.
3. **Components, deep links, and resilience**: guard exported components, validate deep links, and verify offline error states.

### Escalations & Gaps
- Any `[ESCALATE]` items, store-review policy caveats, or skipped checks.
```

## Gotchas

- `http://localhost`, `http://127.0.0.1`, and `http://10.0.2.2` are normal for local emulators; flag only non-localhost cleartext endpoints in release paths.
- Generic iOS usage strings like `"App needs camera"` still trigger App Store rejections; describe the concrete user-facing feature clearly.
- Google Play requires explicit declarations and prominent in-app disclosures for `ACCESS_BACKGROUND_LOCATION` and `READ_SMS`; remove unused transitive permissions via `tools:node="remove"` when needed.
- On Android 12+, every component with an `<intent-filter>` must explicitly declare `android:exported`, and non-launcher exported components should require permissions or strict intent validation.
