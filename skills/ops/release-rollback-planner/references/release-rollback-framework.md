# Release & Rollback Framework

Reference gates, severity taxonomy, and decision rules for `release-rollback-planner`. Every production change must be fail-closed, pinned to immutable artifacts, observable during rollout, and paired with an executable rollback path.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Pre-Flight Gate Matrix](#pre-flight-gate-matrix)
- [Immutable Artifact and Version Pinning](#immutable-artifact-and-version-pinning)
- [Canary and Smoke Verification Thresholds](#canary-and-smoke-verification-thresholds)
- [Rollback Trigger Criteria and RTO Bounds](#rollback-trigger-criteria-and-rto-bounds)
- [Forward-Fix vs Revert Decision Tree for DB-Coupled Releases](#forward-fix-vs-revert-decision-tree-for-db-coupled-releases)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Fail-closed readiness breach that makes rollback impossible, ambiguous, or uncontrolled. | Missing pre-flight checklist; missing rollback steps; missing rollback trigger thresholds; unpinned version/artifact or use of `:latest`, `:main`, `:edge`, `TBD`, `TODO`. | Block release approval (`exit 1`); escalate until fixed and re-verified. |
| `MODERATE` | Observability or state-safety gap that raises blast radius or delays incident diagnosis. | Missing post-deploy smoke tests / health probe verification; migrations referenced without an explicit reversibility or forward-fix note. | Harden the runbook before production promotion. |
| `MINOR` | Coordination or documentation gap that slows handoffs without blocking safe rollback. | Missing named release owner/on-call handle; missing explicit target RTO bound; vague communication note. | Add before scheduled deploy window. |

## Pre-Flight Gate Matrix

Confirm every applicable gate before promoting an artifact:

| Gate | Evidence Required | Failure Action |
| :--- | :--- | :--- |
| Build & CI integrity | Green automated test/lint/build pipeline tied to the exact target commit SHA. | Hold release. |
| Artifact pinning | Immutable version tag, commit SHA, or OCI `sha256:` digest recorded for both **target** and **previous known-good** revisions. | Block (`CRITICAL`). |
| Configuration parity | Required runtime config flags and feature toggles verified for target environment without exposing secret values. | Hold release. |
| Dependency readiness | Upstream APIs, queues, caches, and certificates confirmed healthy before shift. | Hold release. |
| Backup / checkpoint | Restorable database snapshot or point-in-time recovery confirmed when migrations or stateful writes change. | Hold release. |
| Ownership & window | Named release driver, on-call responder, deploy window, and active freeze status confirmed. | Add owner before start. |

## Immutable Artifact and Version Pinning

- **Approved identifiers:**
  - Exact semantic version tag (`v2.4.1`, `1.18.0-rc.2`) paired with immutable source commit when possible.
  - Git commit SHA (minimum 7 hex characters; full 40-char preferred for regulated releases).
  - Container image digest (`registry/service@sha256:<64-hex-chars>`).
- **Forbidden identifiers:**
  - Mutable tags: `:latest`, `:edge`, `:nightly`, `:main`, `:master`, `:staging`.
  - Placeholders: `TBD`, `TODO`, `FIXME`, `<version>`, `<sha>`, `<digest>`, `UNPINNED`.
- Always record the **previous known-good** pinned artifact alongside the target artifact so rollback steps never waste time hunting through CI history during an outage.

## Canary and Smoke Verification Thresholds

- **Staged rollout pacing (typical web/API service):**
  1. Deploy to canary slice (`5%-10%` traffic) or single non-primary instance.
  2. Execute synthetic smoke tests covering readiness/liveness probes, one read path, and one representative write or auth path.
  3. Hold a minimum bake window (`10-15 minutes` or representative request volume) before stepping to `25% -> 50% -> 100%`.
- **Health verification depth:**
  - Liveness proves the process is running; readiness proves required dependencies (database pool, cache, queue) accept traffic.
  - Pair HTTP `200` checks with functional smoke assertions (status code, response shape, latency budget).
- **Canary vs baseline comparison:** Compare error rates and latency percentiles against the previous known-good revision over the same traffic slice.

## Rollback Trigger Criteria and RTO Bounds

Define explicit, numeric abort conditions before rollout begins so responders act immediately without debate:

- **Typical numeric triggers:**
  - HTTP `5xx` error rate exceeds `1%` (or `> 2x` baseline) for `5 consecutive minutes`.
  - p95 or p99 latency exceeds SLO budget (for example, `p99 > 500 ms` or `+50%` over baseline) for `5 minutes`.
  - Readiness or synthetic smoke probe fails `2 consecutive` checks.
  - Queue backlog, consumer lag, or database lock wait count exceeds safety threshold.
- **Trigger authority:** State explicitly whether rollback is automated (canary controller) or manual (on-call/release driver) and confirm no committee wait is required to abort.
- **RTO bound:** Record target Recovery Time Objective (for example, `RTO <= 10 minutes` from trigger to traffic restored on previous known-good artifact) and the rollback step list that fits inside it.
- **Post-rollback verification:** After reverting, re-run smoke checks, confirm error rate and latency return to baseline, and keep the failed revision quarantined until root cause is diagnosed.

## Forward-Fix vs Revert Decision Tree for DB-Coupled Releases

Evaluate schema compatibility before executing a code rollback:

1. **No schema or data format change:**
   - **Action:** Direct artifact/traffic revert to previous known-good version.
2. **Additive / expand-only migration (new nullable column, new table, concurrent index):**
   - Previous app version ignores added objects and continues operating safely.
   - **Action:** Safe direct code revert; leave expanded schema in place (or run down migration only if verified empty and unused).
3. **Dual-write or active backfill in progress:**
   - Check whether the previous version reads from the legacy column/table that is still populated.
   - **Action:** Revert code if legacy path remains current; pause backfill job and audit parity before retrying.
4. **Destructive / contract migration (dropped/renamed column, tightened constraint, irreversible backfill):**
   - Reverting old code alone will crash against missing columns or incompatible types.
   - **Action:** Do **not** blindly revert code. Choose **forward-fix** (patch release preserving new schema) or execute a verified **database snapshot/point-in-time restore** with explicit incident-commander approval.
