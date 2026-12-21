---
name: release-rollback-planner
description: Produce and audit fail-closed pre-flight release checklists, staged rollout and canary criteria, immutable artifact and version pinning, post-deploy health probes, and verified step-by-step rollback runbooks before deploying application, infrastructure, or schema changes. Use when drafting or reviewing a deployment plan, release runbook, or rollback readiness gate. Do not use for writing raw SQL migration scripts, auditing Dockerfile or GitHub Actions privilege escalation, planning public Show HN or social launch marketing copy, or triaging flaky unit tests in PRs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "release,rollback,deployment,canary,runbook,sre"
  status: "VERIFIED"
---

# release-rollback-planner

Ensure every application, infrastructure, or schema release is reversible, pinned to immutable artifacts, and gated by measurable abort criteria before deployment starts. Run the deterministic plan verifier first, then review rollout pacing, recovery bounds, and database coupling.

## Inputs Expected

- Path to a Markdown or JSON release plan or runbook (`<plan-path>`), or raw release plan text.
- Target environment, service name, immutable artifact reference (semver tag, commit SHA, or OCI `sha256:` digest), and whether schema migrations are included.
- Optional traffic-shifting strategy (canary percentages, bake window, blue/green swap), owner/on-call handle, and recovery time objective (RTO).

## Abstract Capability Contract

- `read_target`: inspect the release plan, runbook sections, artifact tags, health probes, and migration notes.
- `run_verifier`: execute `scripts/audit_release_plan.py` in read-only or `--dry-run` mode to verify required fail-closed gates.
- `propose_diff`: emit minimal runbook additions for missing pre-flight checks, rollback steps, abort triggers, or pinning gaps.
- `verify_state`: confirm raw verifier JSON output, pinned artifact identifiers, and database reversibility alignment before approval.
- `emit_report`: output a release readiness verdict (`READY`, `NEEDS-HARDENING`, `BLOCKED`) with an executable rollback runbook summary.

## Execution Protocol

1. Load `references/release-rollback-framework.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, pre-flight gate matrix, immutable pinning rules, canary thresholds, rollback trigger criteria, and database-coupled forward-fix vs revert decision tree.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_release_plan.py <plan-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` gaps in CI or change-advisory checks, re-run without `--dry-run`: `python scripts/audit_release_plan.py <plan-path> --format json`.
3. Verify critical fail-closed gates:
   - **Pre-flight checks**: CI status, config parity, backup verification (when stateful), change freeze check, and owner sign-off.
   - **Immutable pinning**: exact semver, commit SHA, or `sha256:` digest; reject `:latest`, `:edge`, `:main`, `TBD`, `TODO`, or placeholder tokens.
   - **Rollback steps**: concrete, ordered commands or traffic-shift actions to restore the previous known-good revision.
   - **Trigger thresholds**: explicit numeric abort criteria (error rate, latency, failed health probes, or saturation limits) and who holds rollback authority.
4. Verify operational and database-coupling checks:
   - Confirm post-deploy smoke tests, readiness/liveness probes, and canary bake windows are stated (`MODERATE` if missing).
   - When database or schema migrations are referenced, require an explicit reversibility note specifying safe revert, expand-and-contract compatibility, forward-fix path, or snapshot restore (`MODERATE` if missing).
   - Recommend naming a release owner and target RTO bound (`MINOR` if omitted).
5. Deliver a hardened release-and-rollback plan where every step has a verification signal and clear abort action.

## STOP and Escalation Rules

Emit `[ESCALATE]` and block release approval instead of guessing when:

1. **Missing or ambiguous plan artifact**: No release plan path or deployment description is supplied, or the target file does not exist.
2. **Unpinned or mutable release target**: The plan deploys `:latest`, `:main`, `:edge`, `TBD`, `TODO`, or omits an immutable version, commit SHA, or artifact digest.
3. **Missing rollback runbook or trigger thresholds**: No concrete rollback procedure or numeric abort condition is documented before rollout.
4. **Irreversible schema coupling without decision**: Migrations are bundled with the release and no expand-and-contract compatibility, forward-fix strategy, or verified restore path is recorded.
5. **Mid-rollout drift or compaction**: During a multi-stage rollout review or after context compaction, stop approving promotion steps until active version pin, canary telemetry, and latest verifier output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/release-rollback-framework.md` manually against the supplied runbook text, print `python scripts/audit_release_plan.py <plan-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Constrained context window:** Audit one gate group at a time (`preflight`, `pinning`, `smoke`, `rollback`, `triggers`, `db-reversibility`) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | SECTION: <name> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or resumed review on a staged rollout, re-anchor via `read_target` on the release plan file, confirm pinned source and target versions, and re-check the latest verifier JSON output via `verify_state` before authorizing the next stage.

## Output Contract

```markdown
## Release & Rollback Readiness - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `critical=<n> | moderate=<n> | minor=<n>`
- Migrations referenced: `YES` | `NO`

### Gate Findings
| Severity | Code | Section | Evidence | Required Fix |
| :--- | :--- | :--- | :--- | :--- |

### Staged Rollout & Rollback Runbook
1. **Pre-flight**: owner sign-off, immutable version pin, backup/config checks.
2. **Rollout stages**: canary percentage, bake window, and smoke/health probes.
3. **Abort triggers**: numeric thresholds and rollback authority.
4. **Rollback steps**: ordered revert commands, traffic restoration, and post-revert verification.
5. **Database/state note**: safe revert, forward-fix, or snapshot restore procedure (when applicable).

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified dependencies, or RTO/owner gaps.
```

## Gotchas

- Rolling back application code alone does not reverse an incompatible schema migration; always confirm whether old replicas can read and write the migrated schema.
- Mutable tags like `:latest` destroy rollback determinism because the tag may already point to a different build when an incident hits.
- Rollback runbooks written without numeric trigger thresholds stall during incidents while responders debate whether metrics are "bad enough."
- Untested smoke checks that only hit a static health string miss broken database pools, queues, and authentication paths.
