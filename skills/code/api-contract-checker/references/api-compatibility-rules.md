# API Compatibility Rules

Reference compatibility matrix and migration guidance for `api-contract-checker`. Every rule distinguishes request (client-to-server) from response (server-to-client) directionality.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Endpoint and HTTP Method Rules](#endpoint-and-http-method-rules)
- [Request Schema and Parameter Rules](#request-schema-and-parameter-rules)
- [Response Schema and Status Code Rules](#response-schema-and-status-code-rules)
- [Enums, Nullability, and Type Changes](#enums-nullability-and-type-changes)
- [Pagination and Error Envelope Rules](#pagination-and-error-envelope-rules)
- [Deprecation Windows and Expand-and-Contract](#deprecation-windows-and-expand-and-contract)

## Severity Taxonomy

| Severity | Meaning | CI / Gate Behavior |
| :--- | :--- | :--- |
| `CRITICAL` | Change breaks existing compliant clients, SDKs, or serialization contracts without a version bump or coordinated cutover. | Verdict `BREAKING`; exit code `1` without `--dry-run`. |
| `INFO` | Additive or widening change expected to remain compatible with tolerant readers. Review for strict client deserializers. | Verdict `COMPATIBLE` when `critical=0`; exit code `0`. |

## Endpoint and HTTP Method Rules

| Change | Classification | Notes |
| :--- | :--- | :--- |
| Remove existing path or HTTP method | `CRITICAL` | Breaks every caller invoking that route; requires deprecation notice and major version bump. |
| Rename path segment (e.g., `/orders` -> `/v1/orders`) | `CRITICAL` | Seen as removal + addition; keep old route as an alias/redirect or version cleanly. |
| Add new path or HTTP method | `INFO` | Safe unless it shadows a parameterized route or changes gateway routing precedence. |
| Change URL template parameter name | `INFO` | Wire path is compatible, though generated SDK parameter names may shift. |

## Request Schema and Parameter Rules

| Change | Classification | Notes |
| :--- | :--- | :--- |
| Add a new `required` body field or parameter | `CRITICAL` | Existing clients do not send it and will receive `400`/`422` failures. |
| Make an existing optional field `required` | `CRITICAL` | Same impact as adding a newly required input. |
| Remove an accepted request field or parameter | `CRITICAL` | Strict servers rejecting unknown keys will break existing callers. |
| Narrow field type (e.g., `string` -> `integer`, `number` -> `integer`) | `CRITICAL` | Previously valid payloads fail validation. |
| Narrow enum allowed values | `CRITICAL` | Clients sending removed enum literals are rejected. |
| Add an optional request field or optional parameter | `INFO` | Safe when server supplies a backward-compatible default. |
| Relax a field from `required` to optional | `INFO` | Existing callers continue sending it and remain valid. |
| Widen enum allowed values | `INFO` | Existing literals remain valid. |

## Response Schema and Status Code Rules

| Change | Classification | Notes |
| :--- | :--- | :--- |
| Remove an existing response field | `CRITICAL` | Consumers reading that key fail or receive `undefined`/`KeyError`. |
| Rename a response field | `CRITICAL` | Appears as `RESPONSE_FIELD_REMOVED` + `ADDITIVE_RESPONSE_FIELD`; emit both keys during migration. |
| Change response field type (e.g., `integer` -> `string`, `boolean` -> `integer`) | `CRITICAL` | Breaks typed clients, numeric formatting, and schema validators. |
| Remove a previously documented status code (e.g., `200`, `201`, `204`) | `CRITICAL` | Client status branches and retry handlers may misclassify responses. |
| Add a new response field | `INFO` | Safe for tolerant readers; verify strict `additionalProperties: false` clients. |
| Add a new error or informational status code | `INFO` | Usually safe; document retry semantics clearly for client SDKs. |
| Change response shape inside arrays (object element keys/types) | `CRITICAL` | Apply the same field/type rules to array items. |

## Enums, Nullability, and Type Changes

- **Enum narrowing (request or response):** `CRITICAL`. Removing any previously accepted or emitted enum value breaks callers or decoders that depend on it.
- **Enum widening (request):** `INFO`. Callers sending prior values stay valid.
- **Enum widening (response):** `INFO` at contract level, with manual review note for clients using exhaustive `switch` statements without a default fallback.
- **Nullability:** Changing a response field from non-null to nullable (`string` -> `["string", "null"]` or `nullable: true`) breaks clients assuming non-null values (`CRITICAL`). Changing a request field from nullable to non-null breaks callers sending `null` (`CRITICAL`).
- **Boolean vs. integer:** `boolean` and `integer` are distinct JSON types. Converting `true`/`false` to `1`/`0` or strings is always `CRITICAL`.
- **Integer vs. number:** Widening response `integer` to `number` (float) can break integer parsers (`CRITICAL`). Narrowing request `number` to `integer` rejects valid floats (`CRITICAL`).

## Pagination and Error Envelope Rules

- **Pagination wrapper drift:** Switching from a bare JSON array (`[...]`) to a wrapped object (`{"items": [...], "next_cursor": "..."}`) or renaming cursor keys (`next_page` -> `next_cursor`) is `CRITICAL`. Ship the envelope on a new endpoint or major version.
- **Default page size or ordering:** Changing implicit sort order or shrinking default page size unexpectedly is a behavioral break; document explicitly even if the JSON schema matches.
- **Error envelope drift:** Changing error fields (e.g., `message` -> `detail`, `code` string -> integer) breaks client error parsers and retry logic (`CRITICAL`). Standardize on a stable schema (such as `{ "error": { "code", "message", "request_id" } }`).

## Deprecation Windows and Expand-and-Contract

Use a three-phase rollout whenever replacing an endpoint or field:

1. **Expand (additive only):** Add the new field/route as optional while continuing to accept and emit the legacy contract.
2. **Deprecate (observable transition):** Mark the legacy surface `deprecated: true`, include sunset metadata (`Sunset` header or release notes), and instrument caller traffic.
3. **Contract (major version or zero-traffic cutover):** Remove the legacy field/route only in a new major version (`/v2/`) or after confirmed zero traffic from all tracked consumers.

Recommended minimum deprecation windows:
- Internal monorepo services: coordinated PR or 1 release cycle after all call sites migrate.
- Partner / B2B APIs: 90 days minimum with advance migration notes.
- Public developer APIs: 6–12 months with version pinning and changelog notice.
