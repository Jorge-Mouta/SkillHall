---
name: test-suite-auditor
description: Audit automated test suites in Python (pytest, unittest) and JavaScript/TypeScript (jest, vitest) for testing illusions including assertion-free tests, tautological assertions, over-mocking that verifies mocks instead of real behavior, brittle sleep timing flakiness, swallowed exceptions inside test bodies, and skipped or disabled tests hiding regressions. Use when reviewing test quality, gating test suites against fake green passes, or diagnosing flaky tests before release. Do not use for reviewing production PR logic diffs outside test files, benchmarking LLM skill pass rates, designing database schema migrations, or triaging cloud CI runner YAML permissions.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "testing,pytest,unittest,jest,vitest,mocking,assertions,flakiness"
  status: "VERIFIED"
---

# test-suite-auditor

Catch green-but-hollow test suites before false confidence hides regressions. Inspect test files deterministically for missing assertions, tautologies, swallowed exceptions, excessive mocking, timing sleeps, and disabled tests, then output concrete fixes grounded in real behavior.

## Inputs Expected

- Target test file or directory path (`<target-path>`) covering Python (`test_*.py`, `*_test.py`) or JS/TS (`*.test.*`, `*.spec.*`) suites.
- Optional mock-to-assert ceiling (`--max-mock-ratio <float>`, default `3.0`).
- Optional pasted test snippets when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: locate test files under `<target-path>` while skipping caches, dependencies, and build outputs.
- `read_target`: inspect flagged test bodies, fixtures, and corresponding production interfaces.
- `search_corpus`: check whether skipped tests reference active issue tickets or whether deleted assertions correspond to real contract requirements.
- `run_verifier`: execute `scripts/audit_test_suite.py` in `--dry-run` or strict gate mode to collect deterministic AST and structural findings.
- `propose_diff`: replace hollow or tautological assertions with state/output checks, remove brittle sleeps, and narrow unnecessary mocks.
- `verify_state`: confirm raw verifier JSON output, exact line numbers, and post-fix green status on disk.
- `emit_report`: output a test quality verdict (`SOUND`, `FRAGILE`, `HOLLOW`, `BLOCKED`) with prioritized remediations.

## Execution Protocol

1. Load `references/test-quality-antipatterns.md` for the assertion-free, tautology, swallowed-exception, over-mocking, flakiness, and skip taxonomy.
2. Run the deterministic test auditor via `run_verifier`:
   - `python scripts/audit_test_suite.py <target-path> --dry-run --format json`
   - Pass `--max-mock-ratio <float>` (default `3.0`) only when project conventions require a tighter or looser mock ceiling.
   - To enforce a non-zero exit code on `CRITICAL` findings in CI or pre-merge checks, re-run without `--dry-run`: `python scripts/audit_test_suite.py <target-path> --format json`.
   - Use `--format text` for compact terminal output.
3. Review every `CRITICAL` finding via `read_target`:
   - **Assertion-free tests (`ASSERTION_FREE_TEST`):** confirm whether the test asserts via a shared helper or genuinely invokes code without checking output or state.
   - **Tautological assertions (`TAUTOLOGICAL_ASSERTION`):** flag `assert True`, `assert 1 == 1`, `expect(true).toBe(true)`, and identical-operand comparisons that can never fail.
   - **Swallowed exceptions (`SWALLOWED_EXCEPTION`):** flag `except: pass` or empty `catch` blocks inside tests that silence crashes instead of asserting expected errors.
4. Review every `MODERATE` finding:
   - **Timing flakiness (`SLEEP_FLAKINESS`):** replace fixed `sleep()` / `setTimeout()` waits with deterministic polling, fake timers, or event barriers.
   - **Skipped tests (`SKIPPED_TEST`):** confirm skipped tests carry an owner and tracking rationale rather than hiding broken behavior.
   - **Over-mocking (`EXCESSIVE_MOCK_RATIO`):** inspect files where mock setups drown out real assertions; verify real collaborators are exercised in integration tests.
5. Propose minimal, targeted replacements that assert observable outputs, raised errors, or persisted state rather than mock call echoes.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt sign-off instead of guessing when:

1. **Missing or empty target**: `<target-path>` does not exist, or zero supported test files are discovered under the path.
2. **Test suite weakened to pass CI**: Findings show tests were skipped, stripped of assertions, or rewritten as tautologies to turn a failing build green without fixing the underlying defect.
3. **Unexplained swallowed exceptions**: A test catches broad exceptions silently where expected failure behavior (`pytest.raises` / `.rejects.toThrow`) is ambiguous.
4. **Unverified external integration boundary**: High mock ratios mask an untested network, database, or filesystem contract with no integration test coverage.
5. **Post-compaction drift**: During multi-file remediation or after context compaction, stop claiming fixes until target paths and verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/test-quality-antipatterns.md` manually against provided test files, print `python scripts/audit_test_suite.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large test suite:** Audit one test subdirectory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | FILE: <relpath>:<line> | DETAIL: <summary>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on `<target-path>`, open findings, and the latest saved verifier JSON output, then confirm counts via `verify_state` before proposing further test edits.

## Output Contract

```markdown
## Test Suite Audit - <target>

### Verdict & Summary
- Verdict: `SOUND` | `FRAGILE` | `HOLLOW` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | tests=<n> | critical=<n> | moderate=<n>`

### Findings
| Severity | Code | Location | Detail | Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Fix `CRITICAL` illusions**: add real behavioral assertions, remove tautologies, and stop swallowing exceptions.
2. **Stabilize `MODERATE` risks**: replace fixed sleeps with deterministic waits/fake timers, triage skipped tests, and trim excessive mocks.
3. **Re-verify**: re-run `scripts/audit_test_suite.py` and confirm `critical=0`.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified custom assertion helpers, or missing integration coverage.
```

## Gotchas

- High line coverage does not guarantee meaningful assertions: an assertion-free test executes every line while failing to catch any regression.
- A passing mock-call check (`assert_called_once()`) proves wiring only; pair it with state or output assertions so contract bugs cannot slip past.
- Do not delete skipped tests blindly — verify whether they guard a platform constraint or an unresolved regression bug first.
- Commented-out assertions inside JS/TS test bodies should never count as real assertions; inspect stripped code rather than raw text.
