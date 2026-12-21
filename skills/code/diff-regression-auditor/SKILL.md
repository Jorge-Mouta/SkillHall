---
name: diff-regression-auditor
description: Use this skill to audit pull requests, patches, and unified git diffs for silent behavioral regressions, breaking public API changes, swallowed exceptions, concurrency hazards, and missing regression tests. Trigger when reviewing a code diff before merge or verifying patch blast radius. Do not use for full-codebase security threat modeling, infrastructure config audits, or prose copy-editing.
license: MIT
metadata:
  version: "1.0.2"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "code-review,diff-audit,regression,pull-request,testing"
  status: "VERIFIED"
---

# diff-regression-auditor

Audit code diffs and patches for high-impact behavioral regressions, breaking contracts, and silent failure paths without wasting review bandwidth on formatting nitpicks.

## Inputs Expected

- Unified diff, patch file, or commit range (`read_target`).
- Optional surrounding caller/test files (`search_corpus`).

## Abstract Capability Contract

- `read_target`: inspect the exact diff hunks and touched files.
- `search_corpus`: locate callers of modified public functions, schemas, or CLI flags.
- `run_verifier`: execute `scripts/analyze_diff_risk.py` to compute touched symbols, risk heuristics, and test-coverage parity.
- `verify_state`: verify exact file paths and hunk line numbers before reporting.
- `emit_report`: output a merge-readiness verdict (`APPROVE`, `REQUEST-CHANGES`, `BLOCK`) with concrete regression scenarios.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of rubber-stamping when:

1. **Truncated or empty diff**: No diff content is provided or critical hunks are omitted — emit a single line `[ESCALATE] Missing or empty diff: <reason>.` without a findings table.
2. **Unverifiable external callers**: A public function signature, return shape, or CLI flag changed, and callers live outside the provided workspace (`[EXTERNAL-CALLER-RISK]`).
3. **No style nitpicking**: Never block a PR on formatting preferences; block only on correctness, contract breaks, data loss, or missing tests for changed critical paths.

## Execution Protocol

1. Load `references/diff-regression-checklist.md` for regression classes.
2. Run `python scripts/analyze_diff_risk.py <diff-file> --format json` via `run_verifier`.
3. Inspect every modified hunk across five regression axes:
   - `CONTRACT-BREAK`: altered function signature, default value, return type, HTTP status, or CLI flag without backward compatibility.
   - `SILENT-FAILURE`: broad `except Exception: pass`, ignored error return values, or fallback defaults masking upstream failure.
   - `STATE-MUTATION`: unintended shared-state mutation, non-idempotent retry, or missing rollback/cleanup on error.
   - `EDGE-CASE-DROP`: removed null/empty/bounds checks or off-by-one boundary shifts.
   - `TEST-GAP`: behavioral logic changed in production code with zero corresponding test updates.
4. For every `[BLOCKER]` or `[MAJOR]` finding, give a concrete failing input or execution sequence that triggers the regression. Use `Verdict: BLOCK` whenever any `[BLOCKER]` exists (e.g., `CONTRACT-BREAK` or `SILENT-FAILURE`), and always report `TEST-GAP` when production logic changes with zero test updates.

## Degraded-Mode Fallbacks

- **No local script execution:** Parse diff hunks manually, tag `[UNVERIFIED-LOCAL-RUN]`, and note `scripts/analyze_diff_risk.py` was not run.
- **Small context window / quantized model:** Emit one compact line per finding: `SEV | CLASS | LOC | TRIGGER | FIX`.

## Output Contract

Keep output concise (<= 15 words per table cell; omit the Findings table when there are 0 findings; on an empty/truncated diff emit `[ESCALATE] Missing or empty diff: <reason>.` without a table):

```markdown
## Diff Regression Audit
- Verdict: `APPROVE` | `REQUEST-CHANGES` | `BLOCK` (`[UNVERIFIED-LOCAL-RUN]` if script not run)

| Severity | Class | Location | Failing Scenario | Minimal Fix |
| :--- | :--- | :--- | :--- | :--- |

- Parity / Escalations: ...
```

## Gotchas

- A removed validation check (`- if x is None: raise ...`) is often higher risk than new added code; inspect deletions as closely as additions.
- Do not invent test results; if tests were not executed, state that explicitly.
