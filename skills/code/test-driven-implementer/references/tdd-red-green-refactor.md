# TDD Red-Green-Refactor Reference

Phase rules, behavioral test standards, minimalism boundaries, and audit taxonomy for `test-driven-implementer`.

## Table of Contents

- [Core Cycle Invariants](#core-cycle-invariants)
- [Finding Severity Taxonomy](#finding-severity-taxonomy)
- [Red Phase Rules](#red-phase-rules)
- [Green Phase Minimalism](#green-phase-minimalism)
- [Refactor Phase Boundaries](#refactor-phase-boundaries)
- [TDD Log JSON Schema](#tdd-log-json-schema)
- [Markdown Transcript Conventions](#markdown-transcript-conventions)
- [Directory Pairing Rules](#directory-pairing-rules)

## Core Cycle Invariants

Every behavior slice progresses strictly in order:

1. **Red:** Write one focused test for observable behavior, run it, and observe a genuine failure.
2. **Green:** Write the smallest implementation change that satisfies the failing test, run tests, and observe a pass.
3. **Refactor:** Improve structure, naming, or local duplication without altering behavioral assertions, then re-run tests and observe a pass.

Skipping Red, bundling multiple unrelated behaviors into one step, or leaving Refactor unverified breaks the feedback loop that makes TDD trustworthy.

## Finding Severity Taxonomy

| Severity | Code | Trigger | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `MISSING_RED_EVIDENCE` | Execution log or transcript lacks a Red-phase run before Green. | Stop Green/Refactor claims; add and run a failing behavioral test first. |
| `CRITICAL` | `RED_NOT_FAILING` | Red-phase test passed (`exit_code=0` or status `passed`) before implementation. | Fix the test or target behavior; a passing Red test proves nothing. |
| `CRITICAL` | `PHASE_ORDER_VIOLATION` | Green or implementation occurred before the Red run. | Restart slice test-first or revert implementation to verify Red. |
| `CRITICAL` | `MISSING_GREEN_EVIDENCE` | No passing Green-phase test run is recorded after implementation. | Run the test suite and record actual passing output. |
| `CRITICAL` | `MISSING_POST_REFACTOR_GREEN` | Refactor was performed without a subsequent passing test re-run. | Re-run the relevant test suite and verify Green before finishing. |
| `CRITICAL` | `ASSERTIONS_MODIFIED_IN_REFACTOR` | Existing behavioral assertions were weakened, deleted, or rewritten during Refactor. | Revert assertion edits and keep behavior locked while refactoring. |
| `CRITICAL` | `MISSING_TEST_PAIR` | Implementation module in a directory audit has no matching test file. | Add a corresponding behavioral test file before new changes. |
| `CRITICAL` | `NO_ASSERTIONS` | Test file contains test functions with zero assertions. | Add explicit assertions covering observable outputs or state changes. |
| `CRITICAL` | `TRIVIAL_ASSERTION` | Test contains tautological assertions (`assert True`, `assert 1 == 1`, `expect(true).toBe(true)`). | Replace tautologies with concrete behavioral expectations. |
| `MODERATE` | `RED_NON_BEHAVIORAL_FAILURE` | Red failed due to syntax or indentation error instead of a behavioral assertion. | Fix syntax errors so Red fails on observable behavior. |
| `MODERATE` | `SPECULATIVE_ABSTRACTION` | Green implementation introduces unrequested abstractions, factories, or dead hooks. | Simplify back to the minimal passing implementation. |
| `MODERATE` | `SKIPPED_TEST` | Test file or log contains skipped or disabled tests masking behavior. | Re-enable or justify explicitly with tracking rationale. |
| `MODERATE` | `MISSING_TDD_TRANSCRIPT` | Directory audit completed without a `--log` transcript verifying Red/Refactor timing. | Provide a JSON or Markdown TDD log to verify execution order. |
| `MINOR` | `REFACTOR_SKIPPED` | Green passed with no refactor step noted (acceptable when code is already minimal). | Confirm no local duplication or clarity debt remains. |

## Red Phase Rules

- **Test observable behavior:** Call public functions, methods, CLI commands, or API handlers and assert return values, raised errors, or persisted side effects.
- **Avoid implementation coupling:** Do not assert private helper call order, internal field mutations, or exact local variable shapes unless they form the public contract.
- **One behavior per cycle:** Prefer a single coherent assertion cluster (arrange, act, assert) per Red cycle so the failure reason is unmistakable.
- **Verify the failure reason:** Confirm the output matches the missing or broken behavior. Distinguish genuine assertion failures from typos, syntax errors, or unrelated broken fixtures.

## Green Phase Minimalism

- Write only the code required to pass the current Red test and all previously passing tests.
- Resist adding unused optional parameters, generic registries, multi-backend adapters, or speculative caching during Green.
- Hardcoding or minimal branching is temporarily acceptable only when the next Red cycle immediately drives generalization.
- Keep diffs tightly scoped to the active test slice; defer discovered unrelated bugs to a separate cycle.

## Refactor Phase Boundaries

Allowed during Refactor (once Green is verified):
- Extract cohesive private helpers to remove duplication proven by current code.
- Rename ambiguous local variables or parameters for clarity.
- Simplify redundant conditionals or dead branches without changing observable outputs.

Forbidden during Refactor:
- Deleting, commenting out, skipping, or weakening existing assertions.
- Adding new behavioral features, new error modes, or extra public parameters.
- Skipping the post-refactor test re-run.

## TDD Log JSON Schema

`scripts/audit_tdd_discipline.py` accepts a JSON object describing one or more TDD cycles:

```json
{
  "feature": "discount-cap",
  "cycles": [
    {
      "id": "cycle-1",
      "behavior": "caps percentage discount at 50%",
      "test_file": "tests/test_pricing.py",
      "impl_file": "src/pricing.py",
      "phase_order": ["red", "green", "refactor"],
      "assertions": ["assert apply_discount(100, 80) == 50"],
      "red_phase": {
        "status": "failed",
        "exit_code": 1,
        "error_summary": "AssertionError: 20 != 50"
      },
      "green_phase": {
        "status": "passed",
        "exit_code": 0
      },
      "refactor_phase": {
        "performed": true,
        "status": "passed",
        "exit_code": 0,
        "changed_assertions": false
      },
      "speculative_abstractions": []
    }
  ]
}
```

## Markdown Transcript Conventions

When auditing a Markdown TDD transcript, the auditor detects:
- Phase headings or labels (`RED`, `GREEN`, `REFACTOR`) and their relative order.
- Failure indicators in Red (`FAILED`, `AssertionError`, `exit code 1`, `non-zero`).
- Non-behavioral Red errors (`SyntaxError`, `IndentationError`).
- Passing indicators in Green (`PASSED`, `exit code 0`, `all tests passed`, `OK`).
- Refactor activity paired with a subsequent green re-run (or missing re-run).
- Mentions of weakened/deleted/skipped assertions during Refactor.
- Tautological assertions (`assert True`, `expect(true).toBe(true)`).

## Directory Pairing Rules

When auditing a source and test directory:
- Skipped directories by default: `.git`, `__pycache__`, `node_modules`, `.venv`, `venv`.
- Source extensions scanned: `.py`, `.js`, `.ts`, `.jsx`, `.tsx`, `.go`, `.rs`.
- Ignored boilerplate filenames: `__init__.py`, `conftest.py`, `setup.py`, `index.d.ts`.
- Matching pairs recognized for module `<stem>`:
  - Python: `test_<stem>.py`, `<stem>_test.py`
  - JS/TS: `<stem>.test.<ext>`, `<stem>.spec.<ext>`
  - Go: `<stem>_test.go`
  - Rust: `<stem>_test.rs` or inline `#[cfg(test)]` tests within the module.
- Python test files are parsed with `ast` to detect assertion-free test functions, trivial tautologies, and skipped-test decorators.
