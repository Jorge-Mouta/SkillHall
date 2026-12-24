---
name: agent-tool-schema-auditor
description: "Audits machine-callable tool and function parameter schemas for ambiguous units, timezone rules, null-versus-omitted semantics, mutating defaults, and missing dry-run or idempotency hints Use when an agent or coding workflow calls typed tools via JSON schemas and you need parameters whose meaning an automated caller cannot misinterpret Do not use for auditing auth permissions or side-effect security boundaries (route to security/agent-tool-boundary-auditor), checking REST OpenAPI backward compatibility (route to code/api-contract-checker), or designing prompt wording."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "tool-schema,parameter-contracts,agent-ergonomics,semantic-contract,json-schema"
  status: "VERIFIED"
---

# Agent Tool Schema Auditor

Humans tolerate sloppy function docs; autonomous callers guess wrong at scale. Audit parameter contracts for machine-deducible semantics, not good intentions. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Tool definitions with name, JSON parameter schema, and docstring descriptions
- Sample tool-call payloads and recorded failure traces from agent runs
- Server implementation defaults for omitted or null arguments
- Mutability classification of each tool (read-only, reversible write, irreversible write, spend)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `check_ref` to cross-check schema defaults against implementation defaults and enum descriptions.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory every parameter across tools and record name, JSON type, required status, default value (schema vs server), and units/timezone implied by doc text.
2. Audit numeric and temporal parameters for unit and clock explicitness: flag fields named `timeout`, `duration`, `amount`, or `date` lacking unit suffix or explicit unit field (e.g., `timeout` without `_ms`/`_s` or `unit` enum) as UNIT_AMBIGUITY, and timestamps without timezone policy as TIMEZONE_AMBIGUITY.
3. Compare omitted versus null behavior: where omitting `limit` uses server default 100 but `limit: null` throws or means unlimited, flag NULL_OMIT_CONFLATION and require nullable/explicit semantics stated in schema.
4. Check mutating defaults on write/spend tools: any destructive or billing parameter defaulting to execute (for example `force: true` default, `dry_run: false` with no confirm parameter, or `apply: true` default on config sync) as MUTATING_DEFAULT_RISK.
5. Evaluate dry-run and idempotency parameter coverage: for tools classified reversible write or irreversible write, check for explicit `dry_run` (defaulting to true for first-call safety where appropriate, with stated default) and for non-idempotent POST-like operations check `idempotency_key` or `request_id` parameter.
6. Audit enum, boolean, and description quality: flag negative booleans (`no_verify`, `disable_ssl`), multi-meaning `mode: string` without `enum`, magic string sentinels like `'none'` in an integer field, and descriptions that restate only the field name.
7. Emit per-tool severity-ranked findings (`BLOCKER` for irreversible mutating defaults or unit money/time ambiguity, `MAJOR` for null/enum conflation, `MINOR` for description clarity) with exact corrected schema fragments in `propose_diff`.

## STOP and escalation
- STOP before changing server code or live API schemas — deliver proposed schema patches via `propose_diff` only.
- Do not certify that a schema is security-safe: permission and side-effect boundary review belongs to security/agent-tool-boundary-auditor.
- STOP if tool implementation defaults cannot be inspected and are not supplied — mark default parity [UNRESOLVED] rather than assuming server matches schema.
- ESCALATE to service owner when an existing public tool changes parameter meaning in a backward-incompatible way (route migration plan to API compatibility review).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Per-tool parameter audit table (tool, parameter, severity, finding tag, evidence locator)
- Concrete `propose_diff` JSON-schema patches (renamed unit-suffixed fields, enums, default corrections, `dry_run`/`idempotency_key` additions)
- Null-versus-omitted semantics table per affected parameter
- Breaking-change migration and owner escalation notes
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only JSON schemas are supplied without server code, audit declared schema descriptions and defaults and tag server-default parity [UNRESOLVED].
- For non-JSON tool definitions (Python function signatures, TypeScript types), translate parameters to canonical parameter table before applying checks.
- If mutability class is not stated by user, infer conservative mutability from name/verbs (`delete_`, `send_`, `charge_`, `update_`) and label inference [ASSUMED] for confirmation.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
