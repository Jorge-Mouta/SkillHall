---
name: individual-module-designer
description: Design and review a single module's internal structure, public API, state, errors, and tests. Use when implementing or refactoring one module in isolation. Do not use for whole-system architecture, prose editing, or runtime performance tuning.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "module,implementation,api,testing,refactoring"
  status: "MOCK-VERIFIED"
---

# individual-module-designer

Design and review one module in isolation: its responsibility, public API,
internal structure, state, error handling, dependencies, and tests. This skill
does not design whole-system architecture, edit prose, or judge performance.

## Inputs Expected

- The module source, interface, or proposed design.
- Its callers, dependencies, and expected invariants.
- Compatibility, ownership, and testing constraints.
- Any known failure modes or edge cases.

## Abstract Capability Contract

- `read_target`: read the module and its interface.
- `search_corpus`: locate callers and dependency usage.
- `propose_diff`: emit internal structure or API changes.
- `run_verifier`: execute deterministic module checks.
- `verify_state`: assert API stability, invariants, and tests.
- `emit_report`: deliver the module diagnosis in the declared format.

## Execution Protocol

1. State the module's single responsibility in one sentence.
2. Define the public API: inputs, outputs, errors, and invariants.
3. Separate public API from internal implementation details.
4. Map state ownership and mutation boundaries.
5. Define error handling and failure behavior.
6. Identify dependencies and keep them minimal and injectable.
7. Specify edge cases and invalid inputs.
8. Define unit and contract tests for the public API.
9. Propose a refactor plan with reversible steps.

## STOP and Escalation Rules

- `STOP` if the module's responsibility is unclear or overloaded.
- `STOP` if the public API cannot be determined.
- `ESCALATE` if compatibility or ownership constraints conflict.
- Escalation payload:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`
- Never invent behavior not present in the provided material.

## Output Contract

```markdown
## Module diagnosis - <module>

### 1. Responsibility
- single sentence

### 2. Public API
| Function | Inputs | Outputs | Errors | Invariants |

### 3. Defects
| Severity | Location | Defect | Why it breaks | Fix |

### 4. State and errors
- state ownership, mutation, failure behavior

### 5. Test plan
- unit and contract tests

### 6. Unresolved
- [UNCERTAIN] items needing the author's ruling
```

Severity tags: `[CRITICAL]` breaks module contract, `[LOGIC]` weakens design,
`[UNCERTAIN]` needs a ruling.

## Degraded-Mode Fallbacks

- If tables fail, emit plain tagged lines:
  `DEFECT: <severity> | MODULE: <name> | DETAIL: <text>`
- If the module is too large, audit one function or class per pass.
- If tests cannot run, emit `[UNVERIFIED-TEST]` for each unrun check.

## Promotion Gate

Status is `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift
and the Gate 7 matrix passes.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/leaky-public-api.md`
- `fixtures/untestable-module.md`
- `fixtures/expected.json`
