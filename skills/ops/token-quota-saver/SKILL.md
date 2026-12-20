---
name: token-quota-saver
description: Reduce AI token, request, and credit usage while preserving task correctness. Use when a workflow is quota-sensitive, costs are rising, or outputs are unnecessarily verbose. Do not use to skip required verification, hide errors, or weaken test coverage.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "quota,credits,tokens,cost,efficiency"
  status: "MOCK-VERIFIED"
---

# ai-quota-saver

Reduce consumption of model tokens, API requests, and credits without changing the
required outcome. Optimize the workflow, not the answer quality.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- The task and its acceptance criteria.
- Available model/tool tiers and a measurable quota or budget limit.
- Existing cache, artifacts, or prior outputs that may be reused.
- The required output format and verification steps.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: read the smallest sufficient input span.
- `search_corpus`: locate reusable artifacts or prior results.
- `propose_diff`: emit minimal changes, not full rewrites.
- `run_verifier`: execute deterministic checks with raw output.
- `verify_state`: assert hashes, counts, exit codes, and schema validity.
- `emit_report`: deliver the required report in the declared format.

Degraded fallback: if a verb is unavailable, print the exact manual command and
mark the step `[UNVERIFIED-LOCAL-RUN]`.

## Execution Protocol

1. State acceptance criteria and measurable budget before optimizing.
2. Reuse an artifact only when it has source path, content hash, timestamp, TTL,
   and model or quantization pin; verify the hash before reuse.
3. Read only the files, sections, or data needed for the current step.
4. Batch independent reads, checks, and edits instead of one call per item.
5. Prefer concise structured outputs over narrative prose.
6. Avoid repeated full-file reads; use targeted excerpts and diffs.
7. Use the smallest model or tool tier that can satisfy the criteria; escalate
   only when a larger tier is required for correctness.
8. Do not rerun successful verification unless inputs changed.
9. Report each optimization with deterministic evidence, not prose claims.

## STOP and Escalation Rules

- `STOP` if acceptance criteria are missing, ambiguous, or untestable.
- `STOP` if the budget or quota limit is missing or cannot be measured.
- `STOP` if a proposed reuse lacks source path, content hash, timestamp, TTL, or
  model/quantization pin.
- `STOP` if an optimization would remove or weaken a required verification step.
- `STOP` if a cached result cannot be traced to its source.
- `ESCALATE` if quota pressure conflicts with correctness or safety.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`
- Never hide failures, warnings, or skipped checks to save tokens.
- If a check is skipped for quota reasons, emit `[SKIPPED-CHECK]` with reason and
  risk; do not mark the task complete.

## Correctness Evidence

- Use deterministic checks: content hashes, exit codes, schema validation, test
  counts read from raw output, and metric deltas.
- Use external metrics for token, request, or credit counts when available.
- If a metric is unavailable, tag it `[UNVERIFIED]` and do not report savings
  as fact.
- Cite raw evidence as command, file, and line; do not rely on table claims.

## Output Contract

```markdown
## Quota optimization report

### Acceptance criteria
- ...

### Actions taken
| Action | Reason | Evidence |
|---|---|---|

### Reused artifacts
| Artifact | Source | Hash | TTL status |
|---|---|---|---|

### Skipped checks
- `[SKIPPED-CHECK]` reason and risk

### Risks
- `[UNCERTAIN]` items needing review

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If structured output is unavailable, emit plain tagged lines:
  `ACTION: <text> | EVIDENCE: <text> | RISK: <text>`
- If context is small, process one optimization at a time and merge the report.
- If caching is unavailable, perform the minimal read set and state that no reuse
  occurred.
- If metrics are unavailable, report actions only and mark savings `[UNVERIFIED]`.

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.9 thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- no `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/bloated-workflow.md`
- `fixtures/invalid-cache.json`
- `fixtures/expired-cache.json`
- `fixtures/missing-criteria.md`
- `fixtures/regression-overread.md`
- `fixtures/expected.json`
EOF
echo written
