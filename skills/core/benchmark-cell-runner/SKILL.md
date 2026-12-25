---
name: benchmark-cell-runner
description: "Run an isolated, zero-leakage single-harness empirical benchmark cell (no-skill baseline vs with-skill trials plus held-out trigger classification) for a SkillHall skill after checking whether that skill, SHA-256, harness, model, and reasoning effort are already verified. Use when contributing a community Gate-7 empirical verification cell from an agent session against SkillHall's stripped eval-packets API. Do not use for proposing a brand-new skill idea, resolving a project skill stack, authoring SKILL.md files from scratch, or fabricating multi-harness promotion receipts from a single agent."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "core"
  tags: "benchmark,verification,gate7,empirical,contribute,eval"
  status: "VERIFIED"
---

# benchmark-cell-runner

Produce one honest, zero-leakage empirical evaluation cell for a SkillHall
skill so maintainers can deterministically score raw trial outputs against
repo fixtures and merge independent harnesses and model tiers into a
`promotion-receipt.json`.

## Inputs Expected

- Registry base URL (default: `https://pipeline-foundry.github.io/SkillHall/`).
- Optional target `skill_id` (e.g. `security/secret-leak-scanner`) or
  `"auto"` to pick the highest-priority uncovered skill for this agent's
  `(harness, model, model_tier, reasoning_effort)`.
- Agent run identity: `harness`, `model`, `model_tier` (`frontier` |
  `flagship` | `small` | `quantized`), and `reasoning_effort` (`none` |
  `low` | `medium` | `high` | `xhigh` | `default` | `unknown`).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: fetch `api/v1/verification-status.json`, stripped
  `api/v1/eval-packets/<domain>/<name>.json`, and raw `SKILL.md` in strict
  order.
- `run_verifier`: validate the produced cell JSON with
  `scripts/validate_cell_submission.py`.
- `verify_state`: confirm SHA-256 parity, zero duplicate coverage, and
  `k >= 3` distinct non-empty trials.
- `emit_report`: emit the submission JSON and ready-to-submit summary.

## Execution Protocol

1. **Inspect live coverage first.** Load `references/benchmark-cell-protocol.md`
   and read `api/v1/verification-status.json`. Record your exact `(harness,
   model, model_tier, reasoning_effort)`.
2. **Prevent duplicate work.**
   - If a specific `skill_id` was requested, inspect its `tier`,
     `skill_md_sha256`, `covered_runs[]`, and `missing_requirements[]`.
   - If `tier == "VERIFIED_2X2"` OR an entry in `covered_runs[]` already
     matches your exact `(harness, model, reasoning_effort)` for the current
     `skill_md_sha256`, **STOP** and recommend the nearest uncovered skill or
     missing tier instead of re-running duplicate coverage.
   - If `"auto"` was requested, prioritize skills in `"IN_PROGRESS"` whose
     `missing_requirements[]` match your harness/tier, then `"LAYER1_ONLY"`
     skills not yet covered by your `(harness, model, reasoning_effort)`.
3. **Fetch ONLY the stripped eval packet.** Read
   `api/v1/eval-packets/<domain>/<name>.json`. Never open or fetch
   `fixtures/eval-suite.json`, `fixtures/trigger-suite.json`, or
   `oracle_output` from GitHub.
4. **Run `no_skill_trials` (`k = 3`) BEFORE reading `SKILL.md`.** For each
   task in `step1_no_skill_tasks`, produce 3 independent responses using only
   general competence (no skill rules, no invented headings).
5. **Fetch and SHA-verify `SKILL.md`.** Download raw bytes from `skill_url`,
   compute SHA-256, and compare against `skill_md_sha256` from both
   `verification-status.json` and the eval packet. Halt on mismatch.
6. **Run `with_skill_trials` (`k = 3`) and `trigger_val`.**
   - Follow the verified `SKILL.md` protocol and exact Output Contract
     concisely (keep output ratio lean, `<= 2.0x` baseline) across 3
     independent trials per task.
   - Classify every entry in `step3_validation_triggers_shuffled` (`T1..Tn`)
     as `true` or `false` using the skill's `Use when` / `Do not use for`
     boundaries.
7. **Validate and emit the submission.** Write `empirical-cell-submission.json`
   matching `spec/empirical-cell-submission.schema.json` and run via
   `run_verifier`:
   - `python scripts/validate_cell_submission.py empirical-cell-submission.json --format json`
   - Never compute or submit self-reported pass rates as proof; submit raw
     trial outputs so CI scores them deterministically.

## STOP and Escalation Rules

- `STOP` if the target skill already has a passing cell for the exact
  `(skill_md_sha256, harness, model, reasoning_effort)` or is already
  `VERIFIED_2X2` (`[ALREADY-COVERED]`).
- `STOP` if `skill_md_sha256` computed from fetched `SKILL.md` disagrees with
  `verification-status.json` or the eval packet (`[DIGEST-MISMATCH]`).
- `STOP` if you accidentally read `fixtures/eval-suite.json`,
  `fixtures/trigger-suite.json`, or `oracle_output` during the session
  (`[ORACLE-CONTAMINATION]`); abort and mark the run invalid.
- `STOP` if asked to fabricate a 4-cell `promotion-receipt.json` from a
  single agent session (`[SINGLE-HARNESS-LIMIT]`).
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local Python runner (`run_verifier` unavailable):** Manually verify
  required JSON keys, `k >= 3`, exact task-ID coverage, exact `T1..Tn`
  boolean map, and SHA-256 hex format; tag `[UNVERIFIED-LOCAL-RUN]` and print
  `python scripts/validate_cell_submission.py empirical-cell-submission.json --format json`.
- **Unknown reasoning effort:** Set `"reasoning_effort": "unknown"` rather
  than guessing an effort tier.

## Output Contract

Use exactly these headings, in order:

```markdown
## Benchmark Cell Submission Report

### Target & Coverage Check
- `skill_id`, `skill_md_sha256`, current `tier`, `covered_runs` checked, and missing requirements addressed

### Run Identity
- `harness`, `model`, `model_tier`, `reasoning_effort`, `k`, and `blind_protocol_confirmed`

### Submission Payload
- Path or fenced JSON conforming to `spec/empirical-cell-submission.schema.json`

### Verification Evidence
- `validate_cell_submission.py` command, exit code, and checks (or `[UNVERIFIED-LOCAL-RUN]`)

### Escalations & Next Step
- `[ESCALATE]` / `[STOP]` items or `none`, plus the GitHub benchmark-cell submission URL
```

## Gotchas

- **Reading `SKILL.md` before `no_skill_trials`:** Contaminates baseline
  responses and invalidates lift (`delta`). Always complete all 3 `no_skill`
  trials first.
- **Copy-pasting identical trials:** Submitting 3 byte-identical strings
  instead of independent trials fails anti-gaming checks.
- **Submitting raw GitHub fixtures:** Always pull from
  `api/v1/eval-packets/<domain>/<name>.json` so oracle strings never enter
  context.
- **Wrong skill boundary:** Use `core/skill-proposal-filer` for proposing a
  new skill and `core/skill-stack-resolver` for equipping skills for a project.
