---
name: worker-task-delegator
description: Delegate scoped coding, audit, research, or verification tasks to secondary worker agents or model tiers with explicit ownership boundaries, acceptance criteria, and independent verification. Use when fanning out parallel slices, routing bounded work to a specialized or lower-cost worker tier, or getting an independent review. Do not use for trivial single-step edits, unverified blind delegation, or tasks with overlapping writes to the same file without isolation.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "delegation,orchestration,routing,parallel,verification"
  status: "VERIFIED"
---

# worker-task-delegator

Route bounded work to secondary worker agents or model tiers without losing
correctness, file integrity, or verification discipline. Keep planning,
integration, and final verification in the coordinating session.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- The parent objective, concrete acceptance criteria, and target files or scope.
- Available worker tiers or roles, plus any explicit tier override and budget limit.
- Isolation capability (`isolated_workspace` or shared working tree).
- Deterministic verification commands required before accepting worker output.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: map files and assign strictly disjoint ownership slices.
- `read_target`: inspect target spans before briefing and review returned diffs.
- `search_corpus`: locate callers, schemas, or contracts workers must preserve.
- `propose_diff`: request or review minimal changes within owned paths.
- `write_artifact`: write delegated deliverables only inside assigned boundaries.
- `run_verifier`: execute deterministic checks on worker outputs with raw logs.
- `verify_state`: assert exit codes, lint results, and post-condition invariants.
- `emit_report`: deliver the structured delegation report.

Degraded fallback: if multi-worker dispatch is unavailable, run each disjoint
slice sequentially in the primary session, tag `[DEGRADED-SEQUENTIAL]`, and keep
the same verification gates.

## Execution Protocol

1. State acceptance criteria, scope boundaries, and budget or turn cap before
   dispatching any worker.
2. Partition work into strictly disjoint file paths per concurrent writer; if two
   workers must touch the same file, either serialize them or require isolated
   workspace branches before merging.
3. Choose the worker tier intentionally: honor explicit user tier selection;
   otherwise route bounded audits, drafts, or isolated edits to the smallest
   capable tier and keep architecture, integration, and final checks at the
   coordinating tier.
4. Write self-contained briefs containing owned paths, preserved invariants,
   acceptance criteria, verification commands, and required output format so
   workers avoid redundant full-repo reads.
5. Pass compact digests and targeted file paths rather than duplicating large
   unmodified files in the brief.
6. Never trust worker self-reports alone: inspect modified files via
   `read_target` and execute `run_verifier` and `verify_state` in the
   coordinating session before marking any slice accepted.
7. If a worker stalls or fails verification, inspect the raw failure, narrow the
   brief or escalate tier once, and log the retry in the report.

## STOP and Escalation Rules

- `STOP` if acceptance criteria or owned scope boundaries are missing or
  ambiguous.
- `STOP` if concurrent writers would modify overlapping files in a shared
  workspace without isolation.
- `STOP` if a worker reports completion without inspectable diffs or raw
  verification evidence.
- `STOP` if a brief asks a worker to bypass access controls, expose secrets, or
  mutate files outside declared scope.
- `ESCALATE` if worker output still fails verification after retry or violates
  parent invariants.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Delegation report

### Acceptance criteria and budget
- ...

### Worker assignments
| Worker | Tier | Owned paths / isolation | Status | Verification evidence |
|---|---|---|---|---|

### Independent verification
- Check: raw command and exit result

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If worker dispatch is unavailable, execute each planned slice sequentially and
  label the run `[DEGRADED-SEQUENTIAL]`.
- If structured tables fail on a small tier, emit plain tagged lines:
  `WORKER: <id> | TIER: <tier> | SCOPE: <paths> | STATUS: <state> | EVIDENCE: <ref>`
- If local verification cannot execute, print the exact verification command and
  mark acceptance `[UNVERIFIED-LOCAL-RUN]`.

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/overlapping-writers.md`
- `fixtures/unverified-claim.md`
- `fixtures/missing-scope.md`
- `fixtures/expected.json`
