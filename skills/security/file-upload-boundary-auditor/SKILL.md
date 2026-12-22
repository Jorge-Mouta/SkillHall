---
name: file-upload-boundary-auditor
description: "Review an authorized file-upload flow for identity and authorization checks, size/content/type validation, tenant storage isolation, processing boundaries, and safe download or failure handling. Use when user-supplied files cross from a client into storage or processing and could cross tenants, execute in the app trust zone, or be served unsafely. Do not use for image editing, exploit payload construction, offensive testing, or CDN performance tuning."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "file-upload,access-control,content-validation,storage-isolation,safe-download"
  status: "VERIFIED"
---

# File Upload Boundary Auditor

Audit file upload and download boundaries for authorization, content safety, storage isolation, and safe failure. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Upload and download flow, including authorization and URL issuance
- Storage layout, tenant/owner scoping, and bucket permissions
- Validation, scanning, parsing, and processing steps
- Failure, retry, retention, and logging behavior

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Map upload authorization: confirm server-derived identity, tenant/owner capability checks, allowed operations, and rejection of client-supplied tenant, owner, or object-key controls before issuing upload capability or accepting bytes.
2. Check resource limits at ingress: declared and actual bytes, count, rate, quota, timeout, and abort behavior; extension-only or Content-Type-only checks are insufficient.
3. Verify content and type handling: allowlist, magic-byte or content sniffing, malware scan where required, and decoding or parsing only in a sandboxed or least-privilege worker outside the web process trust zone.
4. Audit storage isolation: server-generated unguessable keys under tenant scope, no public bucket or object access, no path traversal or symlink escape, least-privilege storage credentials, and metadata that cannot override ACLs.
5. Review processing boundaries: queue ownership, temp-file location and cleanup, archive extraction limits, execution restrictions, and failures that do not leak other tenants' data or internal paths.
6. Check safe download and preview: authorize every retrieval or scoped signed URL, set content-disposition or nosniff or serve from an isolated domain, scope and expire URLs, avoid logging secrets or signed URLs, and defer legal retention requirements to authoritative review.

## STOP and escalation

- If the authorization or storage layout is missing, produce a provisional review with explicit assumptions and list missing evidence.
- Stop and refuse exploit payloads or offensive testing; keep the work defensive and boundary-focused.
- Defer retention, privacy, and legal requirements to the appropriate owner rather than giving regulated advice.

## Output contract

- Prioritized boundary findings with evidence, severity, and minimal fix
- Authorization and tenant/storage isolation matrix
- Validation, processing, and safe-download requirements or gaps
- Unresolved evidence, residual risks, and legal or security review deferrals

## Degraded-mode fallback

- If only a design is available, return a boundary checklist with findings marked design-level and questions for missing implementation evidence.
- If processing is delegated to a third party, require its isolation and scanning contract and record residual risk and review ownership.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Craft or technical reference

[OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — upload boundary defense in depth.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
