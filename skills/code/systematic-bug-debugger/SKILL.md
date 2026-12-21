---
name: systematic-bug-debugger
description: Enforce hypothesis-driven root-cause debugging by reproducing bugs deterministically, isolating a minimal failing test, inspecting runtime state and evidence, fixing the underlying root cause rather than symptoms, and adding a regression guard. Use when diagnosing crashes, wrong outputs, state corruption, or failing tests before applying any code fix. Do not use for triaging intermittent CI runner infrastructure flakes, auditing static unit test suites for mock abuse, designing greenfield module architectures, or writing incident postmortems after resolution.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "debugging,root-cause,reproduction,regression,triage,verification"
  status: "VERIFIED"
---

# systematic-bug-debugger

Diagnose and fix software bugs through a strict, evidence-backed loop: reproduce deterministically, isolate the smallest failing case, prove the root cause with observed state, apply the minimal root-cause fix, and lock in a regression test. Refuse shotgun edits, blind retries, and symptom-masking patches.

## Inputs Expected

- Bug description, failing command/test, stack trace, or path to a Markdown/JSON debugging log or bug-fix report (`<report-path>`).
- Optional expected vs. actual output, recent diff/commit context, and relevant source files.
- Optional mode preference: live root-cause investigation or static completeness audit of an existing bug-fix report.

## Abstract Capability Contract

- `list_workspace`: locate the failing module, related tests, and config boundaries relevant to the bug.
- `read_target`: inspect the bug report, stack trace, failing source lines, and test assertions.
- `search_corpus`: trace callers, data flow, recent changes, and similar patterns across the codebase.
- `run_verifier`: execute the minimal reproduction command or `scripts/audit_bug_report.py` in `--dry-run` or strict mode to verify report evidence.
- `propose_diff`: emit the minimal root-cause fix plus a focused regression test; never mask exceptions or widen fallbacks speculatively.
- `verify_state`: re-run the failing test, adjacent regression checks, and `scripts/audit_bug_report.py` after the fix to prove closure.
- `emit_report`: deliver a structured debugging report with a closure verdict (`VERIFIED`, `INCOMPLETE`, `BLOCKED`).

## Execution Protocol

1. Load `references/root-cause-debugging-protocol.md` for the 5-phase root-cause loop, severity taxonomy, falsification table, and anti-pattern guide.
2. If auditing a Markdown or JSON debugging log / bug-fix report, run the read-only verifier first via `run_verifier`:
   - `python scripts/audit_bug_report.py <report-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` gaps (missing reproduction, missing expected/actual, missing root-cause evidence, missing regression guard, or symptom-only patch), re-run without `--dry-run`: `python scripts/audit_bug_report.py <report-path> --format json`.
3. **Phase 1 - Reproduce Deterministically:** capture the exact command, inputs, environment assumptions, expected behavior, and actual behavior. Reduce the input or test case until it fails reliably in one fast run.
4. **Phase 2 - Inspect Evidence & Form Hypotheses:** read the full stack trace and trace backward from the failure point via `read_target` and `search_corpus`. Write 1-3 falsifiable hypotheses ranked by likelihood, each naming the concrete state check or log probe that confirms or disproves it.
5. **Phase 3 - Prove the Root Cause:** test one hypothesis at a time. Change only one variable per experiment. Record exact evidence (file path, line, observed variable value, assertion diff) distinguishing the root cause from downstream symptoms.
6. **Phase 4 - Fix Root Cause (Minimal Diff):** write the smallest fix addressing the proven defect. Never apply broad exception swallowing, silent null/empty fallbacks, blind sleeps, or disabled checks to silence the failure.
7. **Phase 5 - Add Regression Guard & Verify:** add a failing-before / passing-after regression test covering the exact trigger and boundary case, re-run the full targeted test set via `verify_state`, and verify zero unrelated changes leaked into the diff.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt code edits instead of guessing when:

1. **Missing reproduction or expected/actual contract**: No failing command, steps, stack trace, or expected vs. actual behavior is available to verify what is broken.
2. **Non-reproducible failure**: After targeted attempts, the bug does not reproduce deterministically (do not ship speculative fixes without evidence).
3. **Repeated failed hypotheses (3-strike rule)**: Three consecutive hypothesis tests fail to explain the observed failure; stop editing code and re-examine assumptions, architecture, or upstream inputs.
4. **Symptom-masking fix requested**: Never suppress exceptions, comment out assertions, add arbitrary sleep delays, or insert speculative fallbacks just to make a test turn green.
5. **Post-compaction investigation drift**: During multi-step debugging or after context compaction, stop proposing patches until active hypotheses, reproduction command, and verified evidence are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Audit the bug report manually against `references/root-cause-debugging-protocol.md`, print `python scripts/audit_bug_report.py <report-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or massive stack trace:** Narrow to the deepest application frame and emit compact hypothesis lines:
  `HYP: <n> | PREDICTION: <observable check> | STATUS: <OPEN|CONFIRMED|REFUTED> | EVIDENCE: <file:line or value>`
- **Post-compaction re-anchoring:** After compaction or session reset on an active bug hunt, re-anchor via `read_target` on the saved debugging log, exact reproduction command, and current git diff, and re-run `verify_state` on the latest verifier output before editing any source file.

## Output Contract

```markdown
## Bug Investigation Report - <bug-id>

### Verdict & Summary
- Verdict: `VERIFIED` | `INCOMPLETE` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `critical=<n> | moderate=<n> | minor=<n>`

### Reproduction
- Command / Steps: exact deterministic command or minimal steps.
- Expected Behavior: concrete output, status, or invariant.
- Actual Behavior: observed output, error message, or failing assertion.

### Hypotheses & Evidence Log
| # | Hypothesis | Verification Check | Result | Evidence |
| :--- | :--- | :--- | :--- | :--- |

### Root Cause & Fix
- Root cause: exact mechanism with `file:line` evidence.
- Minimal fix: smallest change eliminating the cause (no symptom masking).
- Blast radius: affected callers/components verified.

### Regression Test & Verification
- Test added/updated: path and assertion proving failing-before / passing-after.
- Commands run and observed results.

### Audit Findings & Escalations
| Severity | Code | Location | Evidence | Required Action |
| :--- | :--- | :--- | :--- | :--- |
```

## Gotchas

- Fixing the line where the exception is raised often patches the symptom; trace values backward to the boundary where invalid state first appeared.
- Testing two speculative edits at once destroys attribution—if the error disappears, you cannot prove which change fixed it or whether both were needed.
- Catching broad exceptions or returning default empty values turns loud, diagnosable bugs into silent data corruption downstream.
- A regression test that passes before the fix proves nothing; confirm it fails on the buggy path first, then passes after the minimal fix.
