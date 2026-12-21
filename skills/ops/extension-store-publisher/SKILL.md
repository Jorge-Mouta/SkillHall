---
name: extension-store-publisher
description: "Prepare and deliver browser-extension packages to Firefox AMO or Chrome Web Store with version parity, package integrity, factual listing disclosures, current submission routes and explicit credential boundaries. Use when a tested extension is ready for store submission or an approved release update. Do not use for extension security audits, static JSON API publishing, monetization strategy, or unapproved uploads and purchases."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "extension,store,publishing,signing,release,packages"
  status: "VERIFIED"
---

# Extension store publisher

Layer 1 contract and deterministic fixture verification. Empirical Gate 7 is separate.

## Inputs and capability contract

- Tested source revision, target store/browser version, manifest outputs, version, listing evidence, account/item existence, credential availability and explicit release authorization.
- `read_target`: inspect package inputs and official store instructions; `check_ref`: verify current submission and signing requirements; `propose_diff`: prepare minimal packaging changes; `run_verifier`: verify archives; `verify_state`: confirm actual release state; `emit_report`: report blockers and evidence.

## Procedure

1. Confirm target browsers, whether this is a first submission or an update, approved revision, version and release authorization. Read `references/store-submission-matrix.md` and recheck current official instructions, costs and credential requirements. Do not assume an API can create a store listing.
2. Prepare a package per target from an explicit allowlist of shared files and the correct root manifest; keep versions synchronized and omit development configs, local artifacts and credentials. Confirm browser-manifest compatibility and run existing security readiness checks separately. Build only within the authorized workspace.
3. Run `scripts/audit_store_packages.py --input <path> --format json` against JSON `packages` records with `browser` and `archive` (explicit ZIP path). The verifier reads without extracting, checks safe names and root manifest, supported version, version parity and suspicious credential filenames. A pass cannot prove absence of embedded secrets, licensing or store approval; use appropriate additional scans and manual asset review.
4. Verify listing facts, permissions, screenshots, data collection and single-purpose statements against actual behavior; do not invent review times or store status. Review release assets before any upload.
5. Choose the authorized path: Firefox dashboard or approved signing/submission API; Chrome initial dashboard item or API update for an existing item. Require configured credentials through the normal protected account or secret mechanism. Never ask for credential values in chat, log them or package them. Obtain explicit authorization for each store submission, account/fee action or publish operation.
6. If submitted, record exact store item/version, immutable archive digest, observed status and receipt. Differentiate archive prepared, upload accepted, review pending, signed and published. Check the actual store or API when available; stop if authentication or approval is missing.

## STOP / escalation

- Missing target, version, safe artifact, account or required credentials: `[ESCALATE]` with precise blocker and safe manual route.
- Unexpected version drift, invalid package, sensitive artifact or inaccurate data-use declaration blocks submission.
- Never publish, pay, sign into an account or update a listing without explicit authorization. Do not claim approval or availability without actual evidence.

## Output contract

Target/store and version matrix; package digest and verifier status; listing/privacy evidence; chosen path and credential/account readiness; submission authorization and actual status/receipt; blockers and next step.

## Degraded-mode fallback

If store or local execution access is unavailable, deliver a read-only preparation checklist and mark live submission unverified. After context loss re-read archive hashes, target item metadata and authorization before any submission.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/package-cases.json`
