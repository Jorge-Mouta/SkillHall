# Root-Cause Debugging Protocol

Reference guide, severity taxonomy, falsification workflow, anti-pattern catalog, and JSON report schema for `systematic-bug-debugger`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Five-Phase Root-Cause Loop](#five-phase-root-cause-loop)
- [Hypothesis and Falsification Rules](#hypothesis-and-falsification-rules)
- [Symptom-Patch Anti-Patterns](#symptom-patch-anti-patterns)
- [Minimal Failing Test Checklist](#minimal-failing-test-checklist)
- [Supported JSON Bug Report Schema](#supported-json-bug-report-schema)

## Severity Taxonomy

| Severity | Definition | Verifier Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Missing proof required to trust a bug fix, or presence of a symptom-masking patch that hides the real fault. | `MISSING_REPRODUCTION`, `MISSING_EXPECTED_ACTUAL`, `MISSING_ROOT_CAUSE_EVIDENCE`, `MISSING_REGRESSION_GUARD`, `SPECULATIVE_SYMPTOM_PATCH` | Block `VERIFIED` closure; supply deterministic proof or emit `[ESCALATE]`. |
| `MODERATE` | Missing investigation trace explaining which hypotheses were tested and ruled out. | `MISSING_HYPOTHESIS_LOG` | Record tested hypotheses and disproving evidence before closing complex bugs. |
| `MINOR` | Missing impact scope note showing which callers or adjacent paths were checked. | `MISSING_BLAST_RADIUS` | Summarize affected modules and adjacent test coverage. |

## Five-Phase Root-Cause Loop

1. **Reproduce deterministically**
   - Record the exact command, input fixture, and failing step.
   - Strip unrelated setup until the failure reproduces in one fast, repeatable invocation.
   - Confirm both **Expected** (contract/invariant) and **Actual** (observed output/stack trace).
2. **Trace backward and inspect state**
   - Read the complete error message and trace from the crash site back to the origin of bad data or invalid state.
   - Compare working vs. failing inputs side-by-side to narrow the divergence point.
   - Use `search_corpus` to inspect callers and recent history only after isolating the failing frame.
3. **Hypothesize and falsify (one variable at a time)**
   - Write 1-3 concrete, falsifiable hypotheses ranked by likelihood.
   - State the exact observation (value, branch, assertion, diff) that confirms or refutes each hypothesis.
   - Apply the **3-strike rule**: if three consecutive hypotheses fail, stop editing and emit `[ESCALATE]` to re-examine assumptions.
4. **Fix the root cause minimally**
   - Implement the smallest change at the source of the invalid state or logic error.
   - Keep unrelated cleanups and refactors out of the bug-fix diff so cause-and-effect stays auditable.
5. **Lock in a regression guard and verify**
   - Write a focused test matching the minimal trigger and boundary condition.
   - Prove the test fails before the fix and passes after the fix.
   - Re-run affected test suites and confirm no new failures or masked errors were introduced.

## Hypothesis and Falsification Rules

Every strong hypothesis has three parts:

- **Mechanism:** what specific condition causes the failure (`parser.py:84` strips trailing zeros on negative decimals).
- **Prediction:** what single check proves or disproves it (calling `parse("-10.0")` returns `"-1"` instead of `"-10.0"`).
- **Outcome:** `CONFIRMED` with measured output, or `REFUTED` with contradicting output.

Avoid vague hypotheses such as "maybe caching is weird" or "probably a race condition" without naming the exact key, lock, state transition, or input that reproduces it.

## Symptom-Patch Anti-Patterns

| Anti-Pattern | Why It Fails | Root-Cause Alternative |
| :--- | :--- | :--- |
| Broad `except Exception: pass` or empty `catch {}` | Hides crashes and causes silent corruption downstream. | Catch only the specific expected error type, or fix the invalid input/state causing the raise. |
| Adding arbitrary `sleep()` or blind retry loops | Masks ordering/lifecycle bugs and slows test runs unpredictably. | Synchronize on the actual state transition, event, or barrier invariant. |
| Returning `null`, `None`, or `[]` silently on unexpected error | Breaks callers assuming a valid result or masks schema bugs. | Fix the faulty producer or surface an explicit typed error at the boundary. |
| Commenting out or weakening failing assertions | Turns a true failure into a false green pass. | Restore the invariant in code or update assertions only if the contract intentionally changed. |
| Shotgun multi-file edits before reproducing | Cannot attribute what changed behavior; introduces hidden regressions. | Revert speculative edits, isolate one hypothesis, and verify one minimal diff. |

## Minimal Failing Test Checklist

- Uses the smallest input payload/fixture that triggers the defect.
- Has zero external network dependencies, wall-clock flakiness, or random seeds.
- Asserts the specific contract invariant that failed (exact value, error code, or state transition).
- Fails against the unpatched code for the same root cause (not a setup error).
- Passes cleanly alongside adjacent unit/integration tests after the minimal patch.

## Supported JSON Bug Report Schema

When auditing a `.json` debugging log or bug-fix report, `scripts/audit_bug_report.py` inspects the following keys:

```json
{
  "bug_id": "BUG-104",
  "reproduction": "pytest tests/test_parser.py::test_trailing_zero -q",
  "expected": "parse('-10.0') returns '-10.0'",
  "actual": "parse('-10.0') returns '-1'",
  "hypotheses": [
    {
      "hypothesis": "rstrip('0') runs before decimal point check",
      "check": "inspect parser.py:84 on '-10.0'",
      "result": "CONFIRMED"
    }
  ],
  "root_cause": "parser.py:84 calls rstrip('0') on integer strings without checking for a decimal point.",
  "fix": "Only strip trailing zeros after '.' is confirmed present in the normalized token.",
  "blast_radius": "Affects parse() callers formatting numeric strings; verified tests/test_parser.py.",
  "regression_test": "Added test_trailing_zero_integer in tests/test_parser.py; failed before fix, passed after fix."
}
```

Reports containing unverified speculation (`probably`, `maybe`, `guess`, `not sure`) in `root_cause` without concrete evidence anchors (file/line refs, stack frames, log values, assertion output, or measured numbers), or symptom-masking patterns in `fix`, trigger `CRITICAL` findings.
