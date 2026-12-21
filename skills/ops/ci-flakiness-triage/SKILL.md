---
name: ci-flakiness-triage
description: Diagnose intermittent CI and build failures by separating nondeterministic flake root causes (wall-clock timing, hardcoded ports, unseeded randomness, live network dependencies, shared temp paths, unpinned runner/cache state) from genuine deterministic regressions, with minimal reproduction commands and quarantine-vs-fix decisions. Use when triaging flaky pipelines, intermittent test failures, or CI retry noise. Do not use for auditing GitHub Actions YAML privilege escalation or secret permissions, checking unit tests for tautological assertions, planning production deployment rollbacks, or diagnosing live production server outages.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "ci,flaky-tests,triage,nondeterminism,reproduction,quarantine"
  status: "VERIFIED"
---

# ci-flakiness-triage

Isolate intermittent CI and build failures without masking real bugs. Separate nondeterministic environment, timing, and state flakes from deterministic regressions, supply minimal reproduction commands, and issue an explicit fix-vs-quarantine decision backed by evidence.

## Inputs Expected

- Target path (`<target-path>`): CI log file or directory containing logs (`.log`, `.txt`), test files (`.py`, `.js`, `.ts`), and pipeline configs (`.yml`, `.yaml`).
- Optional failure metadata: run IDs, pass/fail history across commits or retries, runner OS, and commit SHA.
- Optional reproduction context: test runner command, seed flags, and cache or service dependencies.

## Abstract Capability Contract

- `list_workspace`: enumerate logs, test suites, and CI config files without mutating repository state.
- `read_target`: inspect failing log excerpts, test sources, and CI step configuration around the failure.
- `search_corpus`: correlate repeated failure signatures, shared temp paths, ports, or test order across runs and files.
- `run_verifier`: execute `scripts/audit_ci_flakiness.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: draft minimal deterministic fixes (ephemeral ports, temp dirs, frozen clocks, explicit seeds) or bounded quarantine entries; never mask failures silently.
- `verify_state`: confirm target paths, verifier JSON output, and reproduction outcome after proposed changes.
- `emit_report`: output a triage verdict (`CLEAN`, `FLAKY`, `REGRESSION`, `BLOCKED`) with root cause, repro command, and fix-vs-quarantine action.

## Execution Protocol

1. Load `references/ci-flakiness-taxonomy.md` for flake signature classes, the flake-vs-regression decision tree, minimal reproduction recipes, and quarantine rules.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_ci_flakiness.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_ci_flakiness.py <target-path> --format json`.
3. Classify every failing run before blaming flakiness via `read_target` and `search_corpus`:
   - Deterministic regression: fails consistently on the same commit, same seed, and clean workspace with a logic/contract mismatch.
   - Nondeterministic flake: varies across retries on the same commit, or triggers timing/race, port collision, shared temp path, clock/timezone, unseeded randomness, external network, or order-dependence signatures.
   - Masked CI failure: pipeline YAML sets `continue-on-error: true` or blind retries that hide test failures.
4. Derive the minimal reproduction command for each failure class (fixed seed, repeated loop, randomized order, or parallel worker isolation) using only documented runner flags.
5. Decide **Fix now** vs **Bounded quarantine**:
   - Fix now when root cause is local and deterministic (ephemeral port `0`, unique temp directory, frozen clock, explicit RNG seed, removed `continue-on-error: true`).
   - Quarantine only with owner, tracking ticket, expiry date, and non-blocking visibility. Never delete assertions or leave unowned skips.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation proposals instead of guessing when:

1. **Missing evidence**: No CI log, error excerpt, test file, or pipeline YAML is supplied, or `<target-path>` does not exist.
2. **Deterministic regression disguised as flake**: Failure reproduces reliably on an isolated rerun or points to a broken contract/assertion; never recommend quarantine or retry masking for a deterministic failure.
3. **Blind failure masking requested**: Request asks to add `continue-on-error: true`, blanket retries, or unconditional skips to turn a red build green without root-cause triage.
4. **Shared infrastructure blast radius**: Failure implicates shared runner state, upstream third-party rate limits, or external service outages outside repository control.
5. **Multi-step triage drift**: During prolonged triage or after context compaction, stop before issuing new quarantine or fix proposals until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/ci-flakiness-taxonomy.md` manually against the supplied logs and scripts, print `python scripts/audit_ci_flakiness.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or long CI log:** Triage one failing job or file per pass using tail excerpts around the first error and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <path:line> | CLASS: <flake-class> | ACTION: <minimal fix or quarantine>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on the failing log summary, affected test/CI files, and latest verifier JSON output on disk via `verify_state` before issuing further triage conclusions.

## Output Contract

```markdown
## CI Flakiness Triage - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `FLAKY` | `REGRESSION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Flake Class | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Minimal Reproduction Commands
- `<exact command isolating seed, repeat count, order, or worker concurrency>`

### Quarantine vs Fix Decision
- **Fix now**: <low-risk deterministic fixes>
- **Bounded quarantine** (only if needed): <test id, owner, ticket, expiry date>

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified runner state, or missing pass/fail history.
```

## Gotchas

- Increasing sleep timeouts hides race conditions and slows CI instead of synchronizing on observable readiness signals.
- Retrying a whole job green erases failure signal unless flake rate, first-attempt failure logs, and root cause are recorded.
- A test passing locally on one core often fails in CI due to CPU throttling, UTC runner clocks, or parallel temp-path collisions.
- `continue-on-error: true` on a test step turns regressions into silent green builds; fix or explicitly quarantine individual tests instead.
