---
name: test-driven-implementer
description: Guide strict Red-Green-Refactor test-driven development by requiring a verified failing test targeting observable behavior before implementation, minimal passing code without speculative abstractions, and post-green cleanup without breaking assertions. Use when implementing new behavior, fixing a reproducible defect, or verifying that a TDD workflow followed genuine failing-first discipline. Do not use for auditing existing legacy test suites for mock abuse, designing LLM evaluation harnesses, triaging intermittent CI timing flakes, or planning large multi-module database migrations.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "tdd,red-green-refactor,testing,implementation,verification,quality"
  status: "VERIFIED"
---

# test-driven-implementer

Enforce genuine Red-Green-Refactor discipline from specification to verified green completion. Never write production logic before observing a meaningful failing test, keep the green implementation minimal, and re-verify green after every refactor step without weakening assertions.

## Inputs Expected

- Target behavior specification or reproducible bug report with observable inputs and outputs.
- Workspace or module path (`<target>`) where tests and implementation live (or are proposed).
- Optional TDD execution log or transcript (`--log <path>`) in JSON or Markdown capturing Red, Green, and Refactor runs.

## Abstract Capability Contract

- `list_workspace`: inspect source and test layout to locate existing modules and test naming conventions.
- `read_target`: inspect behavior requirements, target source files, test files, and execution logs.
- `search_corpus`: locate existing contracts, fixtures, and helpers before writing redundant test scaffolding.
- `run_verifier`: execute `scripts/audit_tdd_discipline.py` in `--dry-run` or strict mode to check TDD evidence.
- `propose_diff`: emit minimal test-first diffs for Red, minimal passing code for Green, and assertion-preserving cleanup for Refactor.
- `verify_state`: confirm actual failing Red output, passing Green output, and post-Refactor Green re-run before claiming completion.
- `emit_report`: output a structured TDD verdict (`PASS`, `FAIL`, `BLOCKED`) with phase evidence and next minimal step.

## Execution Protocol

1. Load `references/tdd-red-green-refactor.md` for phase invariants, behavioral test rules, minimalism boundaries, and transcript schemas.
2. Frame one observable behavior slice before editing code:
   - State the input, precondition, expected output or state change, and edge cases.
   - Defer unrelated features, generalized helpers, and multi-behavior batches to separate cycles.
3. **RED — Write and verify a failing test first:**
   - Write a focused test asserting observable behavior through the public interface (avoid trivial `assert True` checks or testing private internals).
   - Run the test and record actual failure output confirming it fails for the expected behavioral reason (not a syntax error or unrelated breakage).
4. **GREEN — Implement the minimal passing code:**
   - Write only the smallest change needed to make the failing test pass.
   - Avoid speculative abstractions, unused parameters, dead fallback branches, or premature generalization.
   - Re-run the test suite and confirm Green with zero skipped assertions.
5. **REFACTOR — Clean up while staying green:**
   - Improve clarity, naming, or local duplication only after Green is verified.
   - Do not modify or weaken existing behavioral assertions during refactor.
   - Re-run the full relevant test command and verify Green after cleanup.
6. Run the deterministic TDD discipline auditor via `run_verifier`:
   - `python scripts/audit_tdd_discipline.py <target> --dry-run --format json`
   - When auditing a directory alongside a saved JSON or Markdown transcript, pass `--log <path>`: `python scripts/audit_tdd_discipline.py <target> --log <log-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings, omit `--dry-run`: `python scripts/audit_tdd_discipline.py <target> --format json`

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt implementation claims instead of guessing when:

1. **Missing behavior contract**: No observable expected behavior, input/output example, or defect reproduction is provided.
2. **Unverified Red phase**: Implementation code is requested or reported complete without prior failing-test evidence, or the Red test already passed before production code changed.
3. **Assertion weakening during refactor**: A refactor proposal deletes, skips, or loosens behavioral assertions to stay green instead of fixing the code.
4. **Missing test execution evidence**: Test results are claimed as passing without observed test runner output or transcript proof.
5. **Multi-cycle state drift**: After context compaction or interrupted execution, stop before adding new production code until current test/source files and phase state are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_PHASE: <RED|GREEN|REFACTOR|SPEC> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/tdd-red-green-refactor.md` manually against the supplied transcript, tests, and code, print `python scripts/audit_tdd_discipline.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or long log:** Audit one TDD cycle at a time and emit plain lines:
  `CYCLE: <id> | PHASE: <RED|GREEN|REFACTOR> | SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | NOTE: <action>`
- **Post-compaction re-anchoring:** After compaction or resumed work, re-anchor via `read_target` on the active test file, target implementation file, and latest saved execution log before advancing to the next Red, Green, or Refactor step.

## Output Contract

```markdown
## TDD Discipline Report - <target>

### Verdict & Phase Status
- Verdict: `PASS` | `FAIL` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Phases: `RED=<VERIFIED|MISSING|INVALID> | GREEN=<VERIFIED|MISSING|FAILED> | REFACTOR=<VERIFIED|SKIPPED|UNVERIFIED>`
- Counts: `cycles=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Next Minimal Step
- State the single next concrete action (Red test, minimal Green edit, or assertion-preserving Refactor).

### Escalations & Gaps
- Any `[ESCALATE]` items, missing execution proof, or deferred behaviors.
```

## Gotchas

- Writing a test after the implementation and mentally declaring "it would have failed" skips the Red phase and hides tautological assertions.
- A syntax error or bad test helper import is not a behavioral Red failure; verify the failure message reflects missing or wrong behavior.
- Adding configuration flags, plugin hooks, or base classes during Green turns a tiny TDD slice into speculative design debt.
- Refactoring without re-running tests turns clean-looking edits into unverified regressions.
- Never weaken or delete an assertion solely to recover Green after a refactor; either revert or fix the structural edit.
