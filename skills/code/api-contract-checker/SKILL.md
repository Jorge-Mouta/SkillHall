---
name: api-contract-checker
description: Verify backward compatibility and contract integrity across REST/OpenAPI specs, versioned JSON APIs, and frontend-backend payload snapshots by catching removed endpoints or fields, renamed keys, type narrowing, newly required request inputs, narrowed enums, and status-code drift before shipping. Use when reviewing API spec revisions, comparing baseline and candidate JSON payloads, or gating releases against breaking contract changes. Do not use for auditing SQL database migrations or RLS policies, scanning source code for leaked API keys, reviewing authentication/IDOR permissions, or refactoring internal single-module helpers with no external API surface.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "api,openapi,contract,compatibility,schema,json,breaking-changes"
  status: "VERIFIED"
---

# api-contract-checker

Catch breaking API and payload contract changes before they ship to consumers. Compare a baseline specification or payload snapshot against a candidate revision, classify every difference by compatibility impact, and produce an actionable migration or versioning verdict.

## Inputs Expected

- Baseline and candidate contract files (`--baseline <file>`, `--candidate <file>`): OpenAPI 3.x JSON documents, JSON Schema objects, or representative JSON payload snapshots.
- Optional API versioning policy, deprecation window, or known internal-only consumer list.
- Optional inline JSON diffs when local verifier execution is unavailable.

## Abstract Capability Contract

- `read_target`: inspect baseline and candidate API specs, schemas, payload snapshots, and consumer usage notes.
- `search_corpus`: check client call sites, SDK types, tests, and gateway routes for references to changed endpoints, fields, or status codes.
- `run_verifier`: execute `scripts/check_api_contract.py` in `--dry-run` or strict gate mode to produce deterministic contract findings.
- `propose_diff`: recommend backward-compatible expand-and-contract edits, additive fields, or versioned routes (`/v2/`).
- `verify_state`: confirm exact JSON diff findings, raw verifier output, and consumer coverage on disk before declaring compatibility.
- `emit_report`: output a contract compatibility verdict (`COMPATIBLE`, `BREAKING`, `BLOCKED`) with severity-ranked findings and remediation guidance.

## Execution Protocol

1. Load `references/api-compatibility-rules.md` for the breaking vs. non-breaking matrix covering requests, responses, HTTP methods, status codes, enums, pagination, error envelopes, and deprecation windows.
2. Run the deterministic contract verifier via `run_verifier`:
   - `python scripts/check_api_contract.py --baseline <baseline.json> --candidate <candidate.json> --dry-run --format json`
   - To enforce a non-zero exit code on `CRITICAL` breaking changes in CI or pre-release checks, re-run without `--dry-run`: `python scripts/check_api_contract.py --baseline <baseline.json> --candidate <candidate.json> --format json`.
   - Use `--format text` for compact human-readable summaries.
3. Inspect directional compatibility for every finding via `read_target`:
   - **Requests (inputs):** newly required fields, removed accepted fields, narrowed types, and narrowed enums break existing callers (`CRITICAL`). Optional new fields and widened enums are generally safe (`INFO`).
   - **Responses (outputs):** removed fields, renamed keys (seen as removal + addition), changed types, newly nullable fields, and removed status codes break consumers (`CRITICAL`). Additive fields and new error codes/endpoints are non-breaking (`INFO`).
4. Cross-check changed paths, keys, and status codes against frontend clients, SDKs, or contract tests via `search_corpus` to identify affected consumers and detect silent key renames.
5. Classify remediation:
   - Prefer expand-and-contract (keep legacy field alongside the new field, mark deprecated, set a sunset date).
   - Require a new API major version or explicit coordinated cutover when a breaking change cannot be deferred.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release sign-off instead of guessing when:

1. **Missing or invalid contract artifact**: Either baseline or candidate file is missing, unreadable, malformed JSON, or compares incompatible document formats (for example, an OpenAPI spec against an unrelated payload snippet).
2. **Unversioned breaking change**: One or more `CRITICAL` breaking changes exist without a major version bump, documented deprecation window, or coordinated consumer sign-off.
3. **Silent field rename risk**: A removed key pairs with an added key of the same type at the same path without explicit alias/dual-read handling.
4. **Unknown external consumers**: Breaking changes affect public or partner endpoints whose downstream callers live outside the workspace.
5. **Context drift or multi-spec comparison**: After context compaction or across multi-version comparisons, halt sign-off until baseline/candidate paths and verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/api-compatibility-rules.md` manually against both specs/payloads, emit the exact command `python scripts/check_api_contract.py --baseline <baseline.json> --candidate <candidate.json> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large OpenAPI specification:** Compare one path group or schema subtree per pass and emit plain lines:
  `SEV: <CRITICAL|INFO> | CODE: <id> | PATH: <endpoint-or-json-path> | DETAIL: <summary>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-spec review, re-anchor via `read_target` on the baseline path, candidate path, and latest saved verifier JSON output, then confirm counts via `verify_state` before issuing the final verdict.

## Output Contract

```markdown
## API Contract Audit - <baseline> -> <candidate>

### Verdict & Summary
- Verdict: `COMPATIBLE` | `BREAKING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Mode: `openapi` | `json-schema` | `json-payload`
- Counts: `critical=<n> | info=<n>`

### Findings
| Severity | Code | Location | Detail | Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Compatibility & Migration Plan
1. **Expand**: keep legacy fields/endpoints active and add new fields as optional.
2. **Deprecate**: document replacement, sunset date, and affected consumers.
3. **Cutover / Version**: remove legacy surface only in a new major version after traffic drops to zero.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified external consumers, or skipped media types/headers.
```

## Gotchas

- Request and response compatibility are asymmetric: adding a required field to a request body breaks callers immediately, whereas adding a field to a response body is usually safe for tolerant readers.
- Key renames never appear as a single atomic rename in JSON diffs; treat paired remove + add changes at the same object level as breaking until dual-emission or aliasing is verified.
- In Python JSON parsing, booleans are subclasses of integers (`bool` vs `int`); always compare boolean types before numeric types so `true -> 1` is caught as a type change.
- Enum widening in responses can still break strict client `switch` statements or exhaustive deserializers unless clients implement unknown-value fallbacks.
