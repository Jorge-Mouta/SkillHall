# Workflow Automation Audit Rules

Reference taxonomy and graph checks for `workflow-automation-auditor`. Rules cover `n8n`-style exported JSON workflows and generic webhook orchestration definitions in JSON or YAML.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Webhook Authentication and Ingress](#webhook-authentication-and-ingress)
- [Inline Credentials and Redaction](#inline-credentials-and-redaction)
- [Cycle Detection and Loop Bounds](#cycle-detection-and-loop-bounds)
- [TLS, Timeouts, Retries, and Error Handling](#tls-timeouts-retries-and-error-handling)
- [Supported Workflow Graph Formats](#supported-workflow-graph-formats)

## Severity Taxonomy

| Severity | Code | Definition | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `UNAUTHENTICATED_WEBHOOK` | Webhook trigger node has `authentication: "none"`, `false`, `null`, or omitted auth. | Block activation; require HMAC signature, header token, basic auth, or JWT. |
| `CRITICAL` | `HARDCODED_CREDENTIAL_IN_PARAMS` | Inline bearer token, known secret prefix, password, or API key inside node `parameters`/`config`. | Emit `[ESCALATE]`; redact evidence, rotate key, move to managed credential store. |
| `CRITICAL` | `UNBOUNDED_CYCLE` | Directed cycle or self-loop in workflow connections with no loop/iteration guard node. | Block activation; insert explicit iteration/batch cap and exit condition. |
| `CRITICAL` | `TLS_VALIDATION_DISABLED` | Node sets `allowUnauthorizedCerts: true`, `ignoreSslErrors: true`, `rejectUnauthorized: false`, or `verifySsl: false`. | Restore TLS certificate validation or pin an internal CA bundle. |
| `MODERATE` | `MISSING_ERROR_HANDLER` | Multi-step workflow lacks `settings.errorWorkflow` / `error_workflow`, error trigger node, and node-level `onError`/`continueOnFail`. | Wire a dedicated error workflow or fallback alert branch before going live. |
| `MODERATE` | `HTTP_NODE_MISSING_TIMEOUT` | HTTP/REST request node omits a positive finite `timeout`. | Configure explicit millisecond or second timeout matching upstream SLA. |
| `MINOR` | `HTTP_NODE_MISSING_RETRY` | HTTP/REST request node omits retry/backoff settings (`retryOnFail`, `maxTries`, `retry`). | Enable bounded retries with backoff for transient `429`/`5xx` failures. |

## Webhook Authentication and Ingress

- **Fail-closed default:** An omitted `authentication` field on a webhook trigger is treated identically to `"none"`.
- **Acceptable mechanisms:**
  - HMAC request signature verification (preferred for third-party SaaS webhooks).
  - Header auth using a vault-backed shared secret token.
  - OAuth2/JWT or Basic Auth backed by managed credentials.
- **Gateway exception rule:** If authentication is terminated at an upstream API gateway, require documented evidence (network policy or gateway config) under Escalations & Gaps before waiving the finding.
- **Replay protection:** Recommend timestamp validation and idempotency keys for state-changing webhook handlers.

## Inline Credentials and Redaction

- **Never commit inline secrets in workflow exports:** Exported JSON/YAML files frequently get shared in tickets, repositories, or backups.
- **Redaction discipline:** When reporting a finding, display only the parameter key path and a short masked hint (never the raw secret value).
- **Expression templates allowed:** Vault/expression placeholders such as `{{ $credentials.apiToken }}`, `={{ ... }}`, `${SECRET_REF}`, or `<MANAGED_SECRET>` are treated as dynamic references rather than hardcoded literals.
- **Rotation requirement:** Any live credential discovered in a committed or shared workflow export must be treated as exposed and rotated immediately.

## Cycle Detection and Loop Bounds

- **Graph construction:** Build a directed graph across every node connection (`connections.<source>.main[][]` for `n8n`; `next`, `transitions`, `depends_on`, or `edges[]` for generic schemas).
- **Cycle identification:** Detect both self-loops (`A -> A`) and multi-node strongly connected components (`A -> B -> A`).
- **Valid loop guard criteria:** A cycle is considered bounded only if at least one node in the cycle is a dedicated loop/limit/batch node carrying a positive numeric cap (`maxIterations`, `max_iterations`, `batchSize`, `limit`, `maxLoops`, `max_loops`) or equivalent explicit stop counter.
- **Risk of missing caps:** Unbounded webhook-to-HTTP or queue-to-trigger loops can exhaust worker memory, blow API quotas, and trigger billing spikes within seconds.

## TLS, Timeouts, Retries, and Error Handling

- **TLS validation:** Disabling certificate verification (`allowUnauthorizedCerts: true`, `ignoreSslErrors: true`, `rejectUnauthorized: false`) exposes payloads and bearer tokens to interception.
- **Timeouts:** Set explicit finite timeouts on every HTTP node (e.g., `10000`–`30000` ms) so stalled upstream services cannot pin concurrency slots indefinitely.
- **Retry backoff:** Configure bounded retry counts (`2`–`4` tries) with wait intervals (`waitBetweenTries` / backoff) on idempotent reads or idempotency-keyed writes. Avoid blind retries on non-idempotent POST actions.
- **Error observability:**
  - Prefer a workflow-level `settings.errorWorkflow` (in `n8n`) or top-level `on_error` handler (in generic YAML/JSON) that alerts on unhandled failures.
  - Pair node-level `onError` / `continueOnFail` with an explicit fallback or dead-letter branch rather than dropping failed payloads silently.

## Supported Workflow Graph Formats

- **`n8n` JSON exports:**
  - `nodes[]` with `name`, `type`, `parameters`, `credentials`, `continueOnFail`, `onError`, `retryOnFail`, `maxTries`, `waitBetweenTries`.
  - `connections` mapping source node name to branch lists (e.g., `main: [[{"node": "Next"}]]`).
  - `settings.errorWorkflow` for global error handling.
- **Generic orchestration JSON/YAML:**
  - `nodes[]` or `steps[]` with `id`/`name`, `type`, `parameters`/`config`/`params`, `next`/`transitions`/`depends_on`, `auth`/`authentication`, `timeout`, `retry`, `on_error`/`onError`.
  - Optional top-level `edges[]` (`{from, to}`) or `connections` adjacency map.
  - Optional top-level `error_workflow` / `errorWorkflow` / `on_error`.
- **Scope exclusions:** Do not apply this ruleset to GitHub Actions CI YAML, Python ETL batch scripts, Home Assistant smart-home configs, or REST OpenAPI specs.
