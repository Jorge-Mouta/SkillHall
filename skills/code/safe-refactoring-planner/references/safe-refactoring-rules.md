# Safe Refactoring Rules

Safety gates, severity taxonomy, caller-mapping checklist, atomic step bounds, and plan schema for `safe-refactoring-planner`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Characterization Test Gate](#characterization-test-gate)
- [Strict Scope Separation](#strict-scope-separation)
- [Inbound Caller Mapping Checklist](#inbound-caller-mapping-checklist)
- [Atomic Steps and Rollback Checkpoints](#atomic-steps-and-rollback-checkpoints)
- [Refactor Plan JSON Schema](#refactor-plan-json-schema)
- [Unified Diff Audit Signals](#unified-diff-audit-signals)

## Severity Taxonomy

| Severity | Code | Trigger | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `MISSING_CHARACTERIZATION_TESTS` | Plan or large structural diff lacks characterization tests locking pre-refactor behavior. | Add a test-only preparatory step before structural edits begin. |
| `CRITICAL` | `UNVERIFIED_CHARACTERIZATION_BASELINE` | Characterization tests are named but not confirmed passing before Step 1. | Run and verify baseline tests before starting refactor edits. |
| `CRITICAL` | `MIXED_FEATURE_AND_REFACTOR_SCOPE` | Plan or diff combines structural cleanup with new features, behavior changes, or bug fixes. | Split behavioral changes into a separate change set after the refactor. |
| `CRITICAL` | `UNMAPPED_INBOUND_CALLERS` | Inbound call sites/references are unmapped, incomplete, or skipped prior to moving/renaming symbols. | Trace all inbound callers via `search_corpus` and document updates or shims. |
| `CRITICAL` | `UNTRACKED_PUBLIC_API_BREAK` | Public API signatures, exports, or removed definitions lack caller mapping or compatibility plan. | Preserve compatibility alias or update all mapped callers atomically. |
| `CRITICAL` | `MISSING_ROLLBACK_CHECKPOINT` | Plan defines no incremental rollback/revert checkpoints at all. | Define git commit/revert checkpoints per step before execution. |
| `CRITICAL` | `OVERSIZED_REFACTOR_STEP` | Single step or big-bang rewrite exceeds `--max-step-lines` or `--max-step-files`. | Split into smaller atomic, independently verified steps. |
| `MODERATE` | `MISSING_STEP_ROLLBACK` | Overall plan mentions rollback, but one or more individual steps omit their checkpoint. | Attach an explicit rollback point to every step. |
| `MODERATE` | `MISSING_STEP_TEST_GATE` | A refactoring step omits the test command or verification gate run before advancing. | Pair every step with a concrete test check. |
| `MODERATE` | `LARGE_DIFF_HUNK` | Individual unified diff hunk is unusually large and hard to review safely. | Break the edit into smaller focused structural moves. |
| `MINOR` | `VAGUE_REFACTOR_GOAL` | Plan lacks a clear structural target or observable preservation invariant. | State exactly what structure changes and what behavior remains identical. |

## Characterization Test Gate

Before touching production structure:
1. Identify the observable boundaries (public functions, CLI commands, HTTP/JSON contracts, emitted errors, persisted formats).
2. Write characterization tests recording *existing* outputs for typical inputs, boundary values, and legacy quirks.
3. Run the characterization suite on the untouched baseline and verify all tests pass.
4. Keep characterization commits separate from structural refactor commits so rollback of Step 1 never deletes the safety net.

Do not "fix" surprising legacy behavior inside characterization tests unless a separate behavioral change ticket is approved.

## Strict Scope Separation

Refactor commits must answer **yes** to: "If I revert only the structural cleanup, does observable behavior remain identical?"

Common scope leaks to split out:
- Adding a new endpoint, CLI option, or config parameter while reorganizing a module.
- Changing error codes, default return values, or sorting order during file extraction.
- Fixing unrelated production bugs discovered while reading legacy code ("while we're here" edits).
- Upgrading major third-party dependencies in the same step as symbol moves.

Record discovered bugs or feature ideas in a separate follow-up backlog list and leave them untouched during the refactor.

## Inbound Caller Mapping Checklist

Before renaming, moving, or changing the signature of any symbol:
- Direct imports and call sites inside the same package.
- Re-exports in package entrypoints (`__init__.py`, `index.ts`, public barrel files).
- Unit, integration, and fixture imports referencing old paths or helper names.
- CLI wrappers, scripts, CI checks, and documentation code snippets.
- Dynamic references (string-based plugin registries, reflection, config-driven module paths).
- External consumers outside the repository (require explicit deprecation alias or `[ESCALATE]`).

When external or cross-repo consumers exist, use the **expand-migrate-contract** pattern:
1. Add the new structure alongside a thin compatibility wrapper at the old name/path.
2. Migrate internal callers in small atomic steps.
3. Remove the wrapper only after all known consumers migrate and a deprecation check passes.

## Atomic Steps and Rollback Checkpoints

Default bounds enforced by `scripts/audit_refactor_plan.py`:
- `--max-step-lines`: `200` total changed lines per step.
- `--max-step-files`: `5` modified files per step.

Every atomic step should include:
- **Exact structural change** (e.g., extract helper, move module with shim, inline redundant wrapper).
- **Files touched** and estimated lines changed within bounds.
- **Test gate** run immediately after the edit (behavior must stay green).
- **Rollback checkpoint** (isolated commit, tag, branch checkpoint, or exact revert instruction).

Avoid combining mechanical renames/moves with logic simplification inside the same commit; diffs become far harder to inspect and revert safely.

## Refactor Plan JSON Schema

`scripts/audit_refactor_plan.py` accepts a JSON object describing a refactoring plan:

```json
{
  "title": "Split billing formatter helpers",
  "goal": "Extract currency formatting helpers without altering invoice output",
  "scope_type": "refactor",
  "behavior_changes": [],
  "feature_changes": [],
  "characterization_tests": {
    "present": true,
    "passing": true,
    "command": "pytest tests/test_billing_characterization.py",
    "cases": ["standard USD invoice", "zero tax edge case", "rounding tie-break"]
  },
  "public_api_changes": [],
  "inbound_callers": {
    "mapped": true,
    "total": 4,
    "unmapped": 0,
    "callers": ["src/api/invoices.py", "src/jobs/export.py", "tests/test_invoices.py", "tests/test_export.py"]
  },
  "rollback_checkpoints": ["git checkpoint before step 1", "one commit per step"],
  "steps": [
    {
      "id": "step-1",
      "title": "Add characterization tests",
      "kind": "test",
      "files_changed": 1,
      "lines_changed": 75,
      "has_test_gate": true,
      "rollback": "revert test-only commit if needed"
    },
    {
      "id": "step-2",
      "title": "Extract pure format_money helper keeping wrapper",
      "kind": "refactor",
      "files_changed": 2,
      "lines_changed": 60,
      "has_test_gate": true,
      "rollback": "git revert step-2 commit"
    }
  ]
}
```

## Unified Diff Audit Signals

When auditing a unified diff (`.diff` or `.patch`):
- Counts distinct files touched and added/removed lines per hunk and across the entire diff.
- Checks whether source edits include corresponding test files or characterization coverage.
- Detects removed public symbol declarations (`def`, `class`, `export function`, `export class`, `export const`) lacking matching caller updates or compatibility shims.
- Flags added lines that appear to introduce new endpoints, CLI flags, or behavioral feature markers inside a refactor diff.
- Flags oversized single-patch rewrites exceeding `--max-step-lines` or `--max-step-files`.
