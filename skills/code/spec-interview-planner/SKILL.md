---
name: spec-interview-planner
description: Drill vague feature requests and architectural ideas branch-by-branch into a concrete, edge-case-hardened implementation specification before writing code, resolving ambiguities around scope, non-goals, data contracts, failure modes, and acceptance tests. Use when scoping new features, turning rough RFCs or user stories into testable specs, or uncovering missing edge cases prior to implementation. Do not use for writing marketing PRDs for non-technical stakeholders, debugging live stack traces, refactoring existing modules without spec changes, or editing CSS visual tokens.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "specification,interview,planning,requirements,edge-cases,architecture"
  status: "VERIFIED"
---

# spec-interview-planner

Turn ambiguous feature requests, rough ideas, and partial RFCs into implementation-ready specifications before writing production code. Walk each decision branch systematically, expose hidden assumptions, convert vague qualifiers into measurable thresholds, and verify spec completeness deterministically.

## Inputs Expected

- A draft feature request, user story, RFC, or path to a Markdown/JSON specification file (`<spec-path>`).
- Optional repository context (existing schemas, APIs, constraints, or target module paths) to ground data contracts.
- Optional mode preference: interactive interview (batching sharp questions per branch) or static completeness audit of an existing spec.

## Abstract Capability Contract

- `list_workspace`: locate existing specs, ADRs, schemas, and related modules so new specs align with repository conventions.
- `read_target`: inspect the incoming feature request, draft spec, and referenced interface definitions.
- `search_corpus`: check existing contracts, error codes, and naming patterns to prevent duplicate or conflicting designs.
- `run_verifier`: execute `scripts/audit_spec_completeness.py` in `--dry-run` or strict mode to detect missing sections, unresolved placeholders, and vague modals.
- `propose_diff`: draft or update the hardened Markdown/JSON implementation specification with explicit decisions and open questions.
- `verify_state`: re-run the completeness verifier after revisions and confirm every decision traces back to user input or grounded repo evidence.
- `emit_report`: deliver the interview questions or finalized specification with a readiness verdict (`READY`, `NEEDS-CLARIFICATION`, `BLOCKED`).

## Execution Protocol

1. Load `references/spec-interview-tree.md` for the six-branch interview tree, severity taxonomy, modal-verb conversion rules, and Markdown/JSON spec schema.
2. Anchor context before asking questions: inspect relevant modules or schemas via `list_workspace`, `read_target`, and `search_corpus` so you never ask questions the codebase already answers.
3. If an existing spec file is provided, run the read-only verifier first via `run_verifier`:
   - `python scripts/audit_spec_completeness.py <spec-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` gaps (missing goals, non-goals, failure modes, acceptance criteria, or unresolved placeholders), re-run without `--dry-run`: `python scripts/audit_spec_completeness.py <spec-path> --format json`.
   - Pass `--strict-modals` to promote unquantified modal verbs (`should`, `might`, `fast`, `gracefully`) to `CRITICAL`.
4. Interview branch-by-branch instead of dumping a generic checklist. Prioritize the highest-leverage unresolved branch first (at most 3-5 crisp questions per round, each with concrete options and a recommended default):
   - **Branch 1 - Scope & Non-Goals:** exact problem statement, measurable success metric, and explicit out-of-scope exclusions.
   - **Branch 2 - Actors & Permissions:** callers, roles, tenant boundaries, and auth/rate-limit assumptions.
   - **Branch 3 - Data Contracts & State:** inputs, outputs, invariants, idempotency, schema evolution, and compatibility.
   - **Branch 4 - Edge Cases & Failure Modes:** timeouts, partial failures, malformed inputs, concurrency, retries, and degraded behavior.
   - **Branch 5 - Operations & Constraints:** latency/size budgets, security constraints, observability, rollout, and rollback path.
   - **Branch 6 - Acceptance Criteria & Tests:** deterministic pass/fail assertions, negative cases, and verification commands.
5. Translate vague wording (`should handle errors gracefully`, `fast response`, `scalable`) into testable statements with explicit bounds, status codes, or numeric thresholds.
6. Emit the updated specification only after verifying no silent assumptions remain, then re-run `scripts/audit_spec_completeness.py <spec-path> --format json` via `verify_state` and report remaining blockers.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt specification sign-off instead of inventing requirements when:

1. **Missing or empty request**: No feature description, draft spec, or target file is supplied, or the problem statement cannot be parsed.
2. **Unresolved product or security trade-off**: Conflicting goals, irreversible data-loss risk, privacy/auth scope ambiguity, or missing owner decision on breaking contracts.
3. **Unresolved placeholders blocking implementation**: `TBD`, `TODO`, or unanswered Open Questions remain in goals, non-goals, data contracts, failure modes, or acceptance criteria.
4. **Spec-code contradiction**: The requested behavior conflicts with an existing repository contract, schema constraint, or documented non-goal without explicit approval to change it.
5. **Post-compaction decision drift**: After long multi-round interviews or context compaction, stop finalizing downstream branches until prior decisions are re-anchored from the saved spec file on disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Audit the draft manually against `references/spec-interview-tree.md`, print `python scripts/audit_spec_completeness.py <spec-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or deep RFC:** Process one interview branch per pass and emit compact lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | BRANCH: <name> | QUESTION: <single concrete decision>`
- **Post-compaction re-anchoring:** After compaction or session reset during a multi-round spec interview, re-anchor via `read_target` on the persisted spec file and open-questions table, and re-run `verify_state` on the latest verifier JSON output before asking new branch questions or declaring `READY`.

## Output Contract

```markdown
## Implementation Specification - <feature-name>

### Readiness & Summary
- Verdict: `READY` | `NEEDS-CLARIFICATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `sections=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Goals & Non-Goals
- **Goals:** measurable outcomes this change must achieve.
- **Non-Goals:** explicit exclusions deferred or out of scope.

### Data Contracts & State
- Inputs, outputs, schema constraints, idempotency, and compatibility guarantees.

### Failure Modes & Edge Cases
| Scenario | Trigger | Expected Behavior | Recovery / Alert |
| :--- | :--- | :--- | :--- |

### Acceptance Criteria
- Deterministic, testable pass/fail assertions (positive, negative, boundary cases).

### Audit Findings & Open Questions
| Severity | Code | Location | Evidence | Question / Resolution |
| :--- | :--- | :--- | :--- | :--- |

### Escalations
- Any `[ESCALATE]` items blocking implementation sign-off.
```

## Gotchas

- Asking 20 unfocused questions in one wall of text causes stakeholders to skim and miss edge cases; cap each round to 3-5 branching questions with defaults.
- Writing `Non-Goals` as an afterthought leads to scope creep during coding; force at least two explicit exclusions before marking a spec `READY`.
- Leaving vague modals like `should` or `gracefully` without concrete status codes, timeouts, or bounds pushes design decisions onto ad-hoc coding.
- Marking a spec `READY` while Open Questions still hold unchecked items hides blockers that stall implementation mid-PR.
