---
name: safe-refactoring-planner
description: Plan and audit behavior-preserving code refactors with pre-refactor characterization tests, inbound call-site dependency mapping, atomic reversible steps, and strict separation of structural cleanup from behavioral changes. Use when planning a structural cleanup, breaking down a legacy module refactor, or auditing a refactoring plan or diff for safety gaps. Do not use for adding new product features, debugging active production bugs, designing greenfield APIs from scratch, or auditing PR diffs for security vulnerabilities.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "refactoring,characterization-tests,dependencies,rollback,atomic-steps,planning"
  status: "VERIFIED"
---

# safe-refactoring-planner

Keep refactoring strictly behavior-preserving, measurable, and reversible. Lock current behavior with characterization tests first, map every inbound caller and public contract before moving code, split structural edits into small checkpointed steps, and reject mixed feature-plus-refactor scope.

## Inputs Expected

- Target refactoring plan (JSON or Markdown), unified diff (`.diff`/`.patch`), or module directory containing plan/diff artifacts (`<target>`).
- Optional per-step size limits (`--max-step-lines`, `--max-step-files`).
- Optional baseline test status and list of external or cross-repo consumers.

## Abstract Capability Contract

- `list_workspace`: inspect repository structure to identify affected modules, test suites, and plan artifacts.
- `read_target`: read the refactoring plan, diff hunks, target source files, and existing test coverage.
- `search_corpus`: trace inbound call sites, imports, dynamic lookups, configs, docs, and public API consumers before structural edits.
- `run_verifier`: execute `scripts/audit_refactor_plan.py` in `--dry-run` or strict mode to flag safety gaps.
- `propose_diff`: emit a phased, atomic refactoring plan with explicit characterization tests and rollback checkpoints.
- `verify_state`: confirm baseline tests pass before Step 1, callers are mapped, and every step has a verified checkpoint.
- `emit_report`: output a prioritized safety verdict (`SAFE-TO-PROCEED`, `NEEDS-REVISION`, `BLOCKED`) with atomic execution steps.

## Execution Protocol

1. Load `references/safe-refactoring-rules.md` for the severity taxonomy, characterization test gate, caller-mapping checklist, atomic step bounds, and plan JSON schema.
2. Run the deterministic plan/diff auditor via `run_verifier`:
   - `python scripts/audit_refactor_plan.py <target> --dry-run --format json`
   - Optionally tune step size limits with `--max-step-lines <int>` (default `200`) and `--max-step-files <int>` (default `5`).
   - To enforce a non-zero exit gate on `CRITICAL` findings, omit `--dry-run`: `python scripts/audit_refactor_plan.py <target> --format json`.
3. Verify the **characterization baseline** before Step 1:
   - Require passing tests capturing current observable behavior (including edge cases and existing quirks) prior to structural edits.
   - If baseline tests are missing or failing, stop and schedule a test-only preparatory step first.
4. Enforce **strict scope separation**:
   - Reject mixing new features, behavior changes, or bug fixes into a refactor step.
   - Split behavioral changes into separate follow-up tasks after the structural refactor merges cleanly.
5. Map **inbound callers and public API blast radius** via `search_corpus`:
   - Trace direct imports, re-exports, CLI flags, serialized field names, and tests calling every moved, renamed, or removed symbol.
   - Prefer temporary shims or compatibility aliases when external consumers cannot be updated atomically.
6. Sequence **atomic, reversible steps**:
   - Keep each step within `--max-step-lines` and `--max-step-files`.
   - Attach an explicit test gate and rollback checkpoint (commit boundary, revert command, or feature-independent step) to every step.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt execution recommendations instead of guessing when:

1. **Missing or failing characterization baseline**: No tests lock current behavior before refactoring, or baseline tests are unverified/failing.
2. **Mixed feature and refactor scope**: The plan or diff bundles new product behavior or bug fixes into structural cleanup.
3. **Unmapped callers or public API break**: Public signatures, exports, or contracts are renamed/removed without mapping inbound callers or documenting a compatibility bridge.
4. **Oversized big-bang rewrite**: The plan attempts a single-step rewrite exceeding safe review/rollback bounds without incremental checkpoints.
5. **Multi-step refactor drift**: After context compaction or interrupted execution, stop before issuing the next structural step until completed checkpoints, active diff state, and test status are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_GATE: <BASELINE|SCOPE|CALLERS|CHECKPOINTS|SIZE> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/safe-refactoring-rules.md` manually against the provided plan or diff, print `python scripts/audit_refactor_plan.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large diff:** Audit one file or step per pass and emit plain lines:
  `STEP: <id> | SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | ACTION: <minimal safe adjustment>`
- **Post-compaction re-anchoring:** After compaction or resumed work across steps, re-anchor via `read_target` on the saved refactoring plan, current diff/files, and latest baseline test result on disk before approving the next atomic step.

## Output Contract

```markdown
## Safe Refactoring Plan Audit - <target>

### Verdict & Readiness
- Verdict: `SAFE-TO-PROCEED` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Gates: `BASELINE=<VERIFIED|MISSING> | SCOPE=<PURE|MIXED> | CALLERS=<MAPPED|UNMAPPED> | ROLLBACK=<DEFINED|MISSING>`
- Counts: `steps=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Atomic Execution Sequence
1. **Baseline checkpoint**: lock and pass characterization tests before structural edits.
2. **Atomic steps**: ordered small edits (files/lines bounded), each paired with a test gate and rollback checkpoint.
3. **Deferred behavioral work**: list any feature or bug-fix items split out into separate follow-up changes.

### Escalations & Gaps
- Any `[ESCALATE]` items, external consumers requiring confirmation, or unverified test baselines.
```

## Gotchas

- "While I'm here" bug fixes inside a refactor destroy rollback safety: reverting the structural cleanup accidentally reverts the bug fix too.
- Characterization tests lock *current* observable behavior (including odd edge cases); never silently alter expected outputs during a refactor.
- Static import searches miss string-based dynamic imports, reflection, CLI subcommands, and serialized config keys—flag uncertain boundaries explicitly.
- A single 800-line rewrite with "just `git reset`" at the end provides no incremental bisectability or safe partial landing.
- Renaming a public function across an unmapped monorepo or library package breaks callers outside the immediate file.
