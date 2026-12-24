---
name: error-catalog-writer
description: "Builds developer-facing error reference entries and troubleshooting catalogs from exception schemas and operational failure notes, covering causes, diagnostic checks, safe fixes, and retry safety Use when an API, CLI, SDK, or service emits structured error codes and needs documentation that tells integrators exactly how to recognize, diagnose, and handle each failure Do not use for writing generic UI button microcopy (route to writing/product-microcopy-architect), checking HTTP API schema backward compatibility, or debugging live production incidents (route to code/systematic-bug-debugger)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "error-catalog,developer-docs,troubleshooting,error-codes,retry-guidance"
  status: "VERIFIED"
---

# Error Catalog Writer

An error code without retryability semantics causes retry storms and duplicate writes. Each catalog entry must state who can fix it, how to verify the cause, and whether retry is safe. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Error code registry, enum list, or OpenAPI Problem/Error schema with fields and HTTP or exit status mappings
- Source code or runbook descriptions of throw sites and trigger conditions
- Known causes, diagnostic commands/log fields, and verified remediation steps
- Retry and idempotency behavior of the operation (read-only, idempotent write, non-idempotent write)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to rewrite existing cryptic error descriptions into actionable catalog entries.
- - `write_artifact` to save the full error reference Markdown when a path is requested.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Group error codes by caller-facing category (Client Input, Authentication/Authorization, Rate/Quota, Conflict/Concurrency, Dependency/Upstream, Server/Internal, Local Environment) so readers navigate by class before code.
2. For each code capture the exact wire contract: numeric HTTP status or CLI exit code, error `code` string verbatim, JSON/message shape (field names and types), and human-readable message template with its variable placeholders (e.g., `{field}`, `{retry_after_seconds}`).
3. Write Trigger & Causes distinguishing the common deterministic trigger from rare upstream causes — never merge two distinct triggers under one vague 'Something went wrong'.
4. Provide Diagnostic Check ordered cheapest-first (inspect request field named in message -> check timestamp/clock skew -> verify credentials scope -> check dependency status endpoint if documented) with exact observable evidence of each cause.
5. Write Safe Resolution with code-snippet-level fix or config change and specify Actor (`CALLER_FIX`, `ADMIN_ACTION`, `VENDOR_STATUS`, `SERVICE_OWNER`) so users know if retrying themselves helps at all.
6. Classify Retryability explicitly per code per operation type: `SAFE_TO_RETRY` (e.g., read-only GET or idempotent retry with key), `RETRY_WITH_BACKOFF` (rate limit — obey `retry_after_seconds`, full jitter formula), `DO_NOT_RETRY_WITHOUT_CHANGE` (validation/auth failure — immediate retry guaranteed to fail again), or `CHECK_STATE_BEFORE_RETRY` (non-idempotent timeout — operation may have succeeded server-side; query status by idempotency key before retrying).
7. Add escalation path for unresolved errors: exact diagnostic fields to redact and attach (request/correlation ID, timestamp UTC, endpoint, error code — never raw tokens/passwords) and support link if supplied.

## STOP and escalation
- STOP before marking a non-idempotent write timeout `SAFE_TO_RETRY` — timeouts after request dispatch require state check first (`CHECK_STATE_BEFORE_RETRY`) to avoid double charges/duplicates.
- Do not invent error codes, HTTP status mappings, or log field names not in supplied schema/source; mark unverified codes [UNVERIFIED].
- Never suggest pasting raw Authorization headers, tokens, or customer PII into support tickets in diagnostic instructions — specify redaction explicitly.
- ESCALATE to API owner if same error code string maps to two different HTTP statuses or retry behaviors across services.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Categorized Error Catalog with one section/table row per error code
- Per-entry fields: Code, HTTP status / exit code, Message template, Trigger/Causes, Actor (`CALLER_FIX` / `ADMIN_ACTION` / `VENDOR_STATUS` / `SERVICE_OWNER`), Diagnostic Check, Safe Resolution, Retryability (`SAFE_TO_RETRY` / `RETRY_WITH_BACKOFF` / `DO_NOT_RETRY_WITHOUT_CHANGE` / `CHECK_STATE_BEFORE_RETRY`)
- Retry & Backoff policy block (respecting `retry_after_seconds` with full-jitter backoff)
- Redacted Support Escalation checklist
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If source throw sites are unavailable and only schema enum is supplied, write Trigger based on documented code name and mark detailed causes as generic hypothesis tagged [ASSUMED] until owner confirms.
- When retry-after headers are absent on rate limits, specify exponential backoff with full jitter bounds (base 1s, cap 30s marked [ASSUMED] starting defaults for service owner confirmation).
- For CLI-only exit codes without stderr schemas, note stderr text matching fragility and advise matching structured code field when present.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
