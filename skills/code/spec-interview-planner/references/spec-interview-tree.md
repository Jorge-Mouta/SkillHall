# Spec Interview Tree & Completeness Reference

Reference taxonomy, branch-by-branch questioning guide, modal-verb quantification rules, and spec schema for `spec-interview-planner`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Six-Branch Interview Tree](#six-branch-interview-tree)
- [Ambiguous Modal-Verb Translation Table](#ambiguous-modal-verb-translation-table)
- [Readiness Decision Rules](#readiness-decision-rules)
- [Supported JSON Spec Schema](#supported-json-spec-schema)

## Severity Taxonomy

| Severity | Definition | Verifier Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Missing foundational section or unresolved blocker that makes implementation ambiguous or untestable. | `MISSING_GOALS`, `MISSING_NON_GOALS`, `MISSING_FAILURE_MODES`, `MISSING_ACCEPTANCE_CRITERIA`, `UNRESOLVED_PLACEHOLDER`, `UNRESOLVED_OPEN_QUESTION` | Block `READY` verdict; resolve via interview or emit `[ESCALATE]`. |
| `MODERATE` | Contract gap or vague phrasing likely to cause rework, inconsistent error handling, or hidden assumptions during coding. | `MISSING_DATA_CONTRACT`, `AMBIGUOUS_MODAL_VERB` | Quantify or add explicit contract details before coding starts. (`--strict-modals` promotes `AMBIGUOUS_MODAL_VERB` to `CRITICAL`.) |
| `MINOR` | Operational detail worth documenting early for smooth rollout and maintenance. | `MISSING_ROLLOUT_OR_ROLLBACK` | Add concise migration, feature-flag, or rollback notes when shipping changes affecting live state. |

## Six-Branch Interview Tree

Walk branches in dependency order. Skip any question already answered by the draft spec or codebase evidence inspected via `read_target` and `search_corpus`.

### Branch 1: Scope & Non-Goals
- What concrete problem is being solved, and how do we measure success?
- Which adjacent features, migrations, or optimizations are explicitly **out of scope**?
- What is the smallest vertical slice that delivers value without locking in future choices?
- Does this replace, extend, or deprecate an existing capability?

### Branch 2: Actors, Permissions & Boundaries
- Who or what triggers this workflow (end user, admin, background job, webhook, CLI)?
- What authentication, role, or tenant isolation invariant applies?
- What rate limits, quotas, or trust boundaries separate internal and external inputs?
- Which actions are irreversible and require confirmation or audit logging?

### Branch 3: Data Contracts & State
- What are the exact input and output fields, types, units, nullability, and size bounds?
- What state transitions are legal, and which transitions must be rejected?
- Is the operation idempotent? What defines the idempotency key and duplicate behavior?
- How must existing callers, stored records, or serialized payloads remain backward compatible?

### Branch 4: Edge Cases & Failure Modes
- What happens on empty input, missing optional fields, duplicate items, or boundary sizes (0, 1, max, max+1)?
- What happens when a downstream dependency times out, returns partial data, or fails permanently?
- Are retries allowed? If so, specify max attempts, backoff rule, and non-retryable status codes.
- What explicit error code, message shape, and HTTP/exit status should callers observe?
- Can concurrent requests race on the same resource? What locking or conflict response applies?

### Branch 5: Operations, Performance & Security
- What concrete latency, throughput, memory, or storage budget applies?
- What telemetry (structured logs, counters, traces) proves the feature works in production?
- How is the change rolled out safely (direct, canary, feature flag), and how is it rolled back?
- Are there sensitive fields that must be redacted from logs, exports, or error messages?

### Branch 6: Acceptance Criteria & Verification
- What exact pass/fail assertions prove each goal is satisfied?
- Which negative and boundary tests verify failure modes and rejected transitions?
- Which deterministic command or test harness validates the implementation before merge?
- What manual verification, if any, cannot be automated?

## Ambiguous Modal-Verb Translation Table

Replace unquantified phrasing with testable rules that reference concrete values, bounds, or behaviors.

| Vague Phrase | Risk | Concrete Rewrite Pattern |
| :--- | :--- | :--- |
| `should handle errors gracefully` | Hides status code, retry, and fallback expectations. | `On HTTP 5xx or timeout > 2s, retry up to 2 times with exponential backoff; then return HTTP 503 with error code UPSTREAM_TIMEOUT.` |
| `fast` / `quickly` / `soon` | Untestable latency target. | `p95 latency <= 250ms at 100 req/s for payloads <= 1 MB.` |
| `might` / `could` / `maybe` | Leaves implementation optional without owner decision. | `Decide explicitly: MUST implement in v1, or move to Non-Goals.` |
| `properly` / `appropriately` | Subjective behavior. | `State the exact invariant, validation regex, range, or exit code.` |
| `scalable` / `robust` | Unbounded design pressure or over-engineering. | `Handle up to 10,000 rows per batch within 512 MB RSS.` |
| `etc.` / `and similar` | Unbounded input or case list. | `Enumerate the closed set of supported values or define the rejection rule for unknown values.` |
| `user-friendly` | No measurable UX criterion. | `Return a single-sentence message stating what failed and the next corrective action (<= 120 chars).` |
| `reasonable` / `as needed` | Ambiguous threshold or trigger. | `Define the exact numeric threshold, window, or triggering event.` |

## Readiness Decision Rules

- **`READY`**: Zero `CRITICAL` findings, explicit Goals and Non-Goals, concrete Failure Modes, deterministic Acceptance Criteria, and no unresolved `TBD`/`TODO` or open questions.
- **`NEEDS-CLARIFICATION`**: No blocking escalation/contradiction, but one or more missing sections, unquantified modals, or open questions require stakeholder answers before coding.
- **`BLOCKED`**: Missing input spec/request, contradictory repository contracts, or unresolved high-risk security/data-loss decisions requiring `[ESCALATE]`.

## Supported JSON Spec Schema

When auditing a `.json` specification instead of Markdown, `scripts/audit_spec_completeness.py` inspects the following keys:

```json
{
  "title": "Feature name",
  "goals": ["Measurable goal 1"],
  "non_goals": ["Explicit exclusion 1"],
  "data_contracts": {
    "inputs": ["Typed fields and bounds"],
    "outputs": ["Typed response and error shapes"]
  },
  "failure_modes": [
    {
      "scenario": "Upstream timeout",
      "behavior": "Return HTTP 503 after 2 retries (max 2000ms timeout)"
    }
  ],
  "acceptance_criteria": [
    "Returns HTTP 200 with deterministic payload for valid requests"
  ],
  "rollout_rollback": "Feature flag off by default; revert flag to disable",
  "open_questions": []
}
```

Any item containing `TBD`, `TODO`, `FIXME`, `XXX`, or `???` is flagged as `UNRESOLVED_PLACEHOLDER`. Any non-empty `open_questions` entry without a resolved marker (`resolved`, `answered`, `closed`) is flagged as `UNRESOLVED_OPEN_QUESTION`.
