---
name: programming-best-practices
description: Apply disciplined programming best practices when writing, reviewing, or refactoring code. Use for implementation quality: clarity, minimal changes, explicit state and errors, input validation, security, performance awareness, dependency hygiene, and tests. Do not use for prose editing, system architecture ownership decisions, or product prioritisation.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "programming,implementation,quality,testing,review,refactoring"
  status: "MOCK-VERIFIED"
---

# programming-best-practices

Write and review code that is correct, readable, minimal, testable, and safe to change. Prefer proven local conventions over new abstractions. Never invent requirements or silently widen scope.

## Inputs Expected

- The code under change or review, its callers, and the surrounding module contract.
- Project conventions: language, style, dependency policy, commands, tests, and build gates.
- Runtime constraints: failure modes, compatibility requirements, data/security boundaries.
- Acceptance criteria or the concrete bug/requirement being addressed.

## Abstract Capability Contract

- `read_target`: read the smallest relevant code, callers, and tests.
- `search_corpus`: locate call sites, duplicate logic, existing helpers, and conventions before editing.
- `propose_diff`: emit the smallest coherent change that satisfies the requirement.
- `run_verifier`: run the narrowest meaningful checks, then broader checks when risk warrants.
- `verify_state`: confirm behavior, invariants, error paths, and backward compatibility.
- `emit_report`: summarize changes, verification evidence, and any unresolved risk.

## Execution Protocol

1. Restate the concrete goal and acceptance criteria; identify non-goals.
2. Read the target and all affected callers before editing; search for existing implementations/helpers.
3. Prefer the smallest change that fits existing structure; avoid unrelated cleanup and speculative abstraction.
4. Make state ownership and mutation boundaries explicit; keep shared state minimal and bounded.
5. Validate all external inputs at boundaries; fail closed on invalid/ambiguous data.
6. Handle errors explicitly: no silent swallowing, no fail-open defaults, include actionable context in logs/errors.
7. Preserve security and resource limits: no secrets in logs/source, bounded queues/memory, no unsafe dynamic execution.
8. Avoid unnecessary allocations, I/O, locks, or repeated work on hot paths; measure before optimizing.
9. Keep dependencies minimal; do not add a library for logic the standard library/existing code already covers.
10. Add or update tests for the public behavior and failure paths; keep tests deterministic and isolated.
11. Run the targeted verifier, then relevant broader tests; report exact commands and outcomes.
12. Keep changes reversible; record backups/commits where appropriate and never reset unrelated work.

## STOP and Escalation Rules

- `STOP` if the requirement or acceptance criteria are ambiguous in a way that changes behavior.
- `STOP` if the change would cross an ownership boundary, require secrets, or touch live/irreversible data without explicit authorization.
- `ESCALATE` if conventions conflict, existing tests contradict the requested behavior, or a dependency upgrade is unavoidable.
- Escalation payload:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`
- Never invent APIs, behavior, or test results not supported by the provided material.

## Output Contract

```markdown
## Programming review - <target>

### 1. Goal and constraints
- requirement, non-goals, compatibility constraints

### 2. Change summary
| File | Change | Reason | Risk |

### 3. Defects / risks found
| Severity | Location | Issue | Why it matters | Fix |

### 4. Verification
- commands run, outcomes, gaps

### 5. Unresolved
- [UNCERTAIN] items needing the author's ruling
```

Severity tags: `[CRITICAL]` correctness/security/data-loss risk, `[LOGIC]` weakens maintainability or behavior, `[UNCERTAIN]` needs a ruling.

## Degraded-Mode Fallbacks

- If tables fail, emit plain tagged lines:
  `DEFECT: <severity> | TARGET: <name> | DETAIL: <text>`
- If the target is too large, review one function/class per pass and merge findings.
- If verifiers cannot run, emit `[UNVERIFIED] <check> — <reason>` for every unrun check.
- If existing conventions are unclear, state the assumption explicitly and mark `[UNCERTAIN]`.

## Promotion Gate

Status is `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and the Gate 7 matrix passes.
