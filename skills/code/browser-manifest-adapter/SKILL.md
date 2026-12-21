---
name: browser-manifest-adapter
description: "Choose and maintain per-browser extension manifests and host-permission behavior for Firefox, Chrome and Edge content scripts. Use when porting shared code across manifest versions, diagnosing missing injection after temporary or signed installation, or verifying browser-specific host grants. Do not use for MV3 package security audits, store submission, framework selection, or bypassing user-granted permissions."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "browser-extension,manifest,permissions,firefox,chrome"
  status: "VERIFIED"
---

# Browser manifest adapter

Layer 1 contract and deterministic fixture verification. Empirical Gate 7 is separate.

## Inputs and capability contract

- Target browser/version, installation mode, required exact origins, shared source and per-browser manifests, plus observed grants and content-script diagnostics.
- `read_target`: inspect manifests and cited primary documentation; `check_ref`: confirm browser/version support and permission semantics.
- `propose_diff`: make the smallest browser-specific manifest or permission-flow change; `run_verifier`: check the target matrix; `verify_state`: repeat install, grant and injection checks; `emit_report`: provide the matrix and blockers.

## Procedure

1. Establish browser and version, installation mode, exact required hosts and whether injection is automatic or user-triggered. Load `references/browser-permission-matrix.md`; recheck vendor documentation before deciding current support. Treat an unobserved grant as unknown.
2. Keep stable shared content scripts, separate manifest outputs per browser, and avoid broadening host access. Chrome/Edge current releases require MV3; Firefox version support must be confirmed. Prefer a supported MV3 permission flow; justify any Firefox MV2 compatibility choice with target-specific evidence and a migration plan. Do not infer permanent grants from manifest declarations.
3. If a content script fails, check the installed manifest, actual origin and match pattern, current permission using the platform permission API or browser UI, restricted pages, and script diagnostics. Request only required permissions through the supported user-initiated flow. Reinstall/reload the extension as needed, reload the target page and verify actual injection. Distinguish temporary from signed install and record both where distribution matters.
4. Prepare an evidence JSON matrix with `targets` records containing `browser`, `install_mode` (`temporary`, `unpacked`, `signed` or `store`), `manifest`, `required_hosts` (exact declared match patterns), `observed_grants` (array or null when unavailable), and `mv2_rationale` when applicable. Run `scripts/audit_manifest_matrix.py --input <path> --format json`. This checks declarations and evidence consistency; it cannot measure browser grants or execute a content script.
5. Apply only the supported, evidenced plan within authorization. Audit MV3 outputs with the existing MV3 security contract; an MV3-only audit result cannot certify a Firefox MV2 package. Record target-specific deviations and independent runtime test results.

## STOP / escalation

- Missing target/version, manifest or required origins: `[ESCALATE]` rather than guessing a compatibility strategy.
- Unsupported manifest version, missing required declaration, unjustified wildcard grant or rejected user permission: stop readiness approval. Never silently widen a host list or bypass browser restrictions.
- Missing or failed runtime evidence: report `UNVERIFIED` or `BLOCKED` for injection readiness, even when static checks pass.

## Output contract

- Target matrix: browser/version, install mode, manifest version, required/declaration/grant states, documented rationale and source date.
- Minimal manifest/permission plan, static verifier status and exact runtime evidence or unknowns.
- Readiness (`READY`, `BLOCKED`, `UNVERIFIED`), unresolved blockers and next check.

## Degraded-mode fallback

Without browser or verifier access, inspect declarations and report static-only results with runtime grants and injection unverified. After context loss re-read manifests, source references and raw evidence before continuing.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/manifest-cases.json`
