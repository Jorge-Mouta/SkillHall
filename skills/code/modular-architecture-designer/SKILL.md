---
name: modular-architecture-designer
description: Design and review modular software architecture, boundaries, interfaces, and dependency direction. Use when splitting systems into modules, defining public APIs, or auditing coupling and cohesion. Do not use to implement features, edit prose, or judge runtime performance.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "modules,architecture,interfaces,dependencies,coupling"
  status: "MOCK-VERIFIED"
---

# modular-architecture-designer

Design module boundaries and interfaces so each module has one clear
responsibility, a stable public API, and dependencies that point inward.
Audit coupling, cohesion, ownership, and evolution risk. This skill does not
implement features, edit prose, or judge runtime performance.

## Inputs Expected

- The system description, repository layout, or module under review.
- Existing interfaces, dependency manifests, and test boundaries.
- Target deployment, team ownership, and compatibility constraints.
- Any known hot paths or stability requirements.

## Abstract Capability Contract

- `read_target`: read the smallest relevant module or manifest span.
- `search_corpus`: locate callers, dependencies, and interface usage.
- `propose_diff`: emit boundary or interface change plans.
- `run_verifier`: execute deterministic structure and import checks.
- `verify_state`: assert dependency direction, API stability, and test coverage.
- `emit_report`: deliver the architecture diagnosis in the declared format.

## Execution Protocol

1. Identify the system's primary responsibilities and user-facing outcomes.
2. Propose module boundaries aligned with ownership and change frequency.
3. Define each module's public API, inputs, outputs, and invariants.
4. Map dependencies and ensure they point toward stable core modules.
5. Flag high coupling, low cohesion, circular dependencies, and leaky
   abstractions.
6. Check testability: each module must be testable in isolation.
7. Check evolution: versioning, deprecation, and migration paths.
8. Propose a migration plan with incremental, reversible steps.
9. Identify modules that should be merged, split, or extracted.

## STOP and Escalation Rules

- `STOP` if the system description or dependency graph is missing.
- `STOP` if a proposed boundary would break a required compatibility
  constraint.
- `ESCALATE` if ownership or deployment constraints conflict.
- Escalation payload:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`
- Never invent dependencies or APIs not present in the provided material.

## Output Contract

```markdown
## Module architecture diagnosis - <system>

### 1. Module map
| Module | Responsibility | Public API | Depends on |

### 2. Defects
| Severity | Location | Defect | Why it breaks | Fix |

### 3. Dependency direction
- module -> module (allowed / forbidden)

### 4. Migration plan
| Step | Change | Risk | Rollback |

### 5. Unresolved
- [UNCERTAIN] items needing the author's ruling
```

Severity tags: `[CRITICAL]` breaks architecture, `[LOGIC]` weakens design,
`[UNCERTAIN]` needs a ruling.

## Degraded-Mode Fallbacks

- If tables fail, emit plain tagged lines:
  `DEFECT: <severity> | MODULE: <name> | DETAIL: <text>`
- If the system is too large, audit one module per pass and merge the map.
- If dependency data is unavailable, mark edges `[UNVERIFIED-DEP]`.

## Promotion Gate

Status is `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift
and the Gate 7 matrix passes.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/circular-dependency.md`
- `fixtures/leaky-abstraction.md`
- `fixtures/expected.json`
