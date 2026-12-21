---
name: terraform-plan-auditor
description: Audit Terraform .tf HCL configurations and terraform show -json plan exports for destructive stateful resource replacements, open 0.0.0.0/0 or ::/0 ingress on admin and database ports, unencrypted S3/RDS/EBS storage, public bucket or database exposure, missing remote state locking, disabled prevent_destroy guards, and hardcoded credentials. Use when reviewing Terraform plans, pre-apply CI gates, or infrastructure-as-code changes before apply. Do not use for auditing Kubernetes pod YAML manifests, reviewing AWS IAM JSON policy statements in isolation, auditing Dockerfiles, or writing SQL database migrations.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "terraform,iac,plan,security,cloud,infrastructure"
  status: "VERIFIED"
---

# terraform-plan-auditor

Audit Terraform `.tf` configurations and `terraform show -json` plan exports before `apply` to catch destructive replacements, overly permissive ingress, unencrypted or public data stores, missing state locking, and inline credentials. Always run the offline deterministic verifier first and block unapproved destructive changes on stateful resources.

## Inputs Expected

- Target directory, `.tf` HCL file, or `terraform show -json` plan export (`<target-path>`).
- Optional environment context (production vs ephemeral sandbox) and approved CIDR allowlists.
- Optional state backend policy indicating whether lockfile or lock-table locking is required.

## Abstract Capability Contract

- `list_workspace`: locate `.tf` configuration files and exported plan JSON files without mutating infrastructure or local state.
- `read_target`: inspect `resource_changes`, `planned_values`, backend configuration, lifecycle guards, ingress rules, encryption flags, and credential assignments.
- `run_verifier`: execute `scripts/audit_terraform_plan.py` in offline read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal, reviewable HCL remediation patches (restricted CIDRs, encryption flags, `prevent_destroy`, variable references, backend locking).
- `verify_state`: confirm raw verifier JSON output, resolved ingress/encryption settings, and zero remaining unapproved `CRITICAL` blockers.
- `emit_report`: output a prioritized safety verdict (`SAFE-TO-APPLY`, `NEEDS-REMEDIATION`, `BLOCKED`) with actionable remediations.

## Execution Protocol

1. Load `references/terraform-safety-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, stateful resource types, sensitive port list, state-locking checklist, and destructive-change decision rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_terraform_plan.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-apply checks, re-run without `--dry-run`: `python scripts/audit_terraform_plan.py <target-path> --format json`.
3. Verify `CRITICAL` pre-apply gates:
   - **Stateful deletions and replacements**: flag any `resource_changes` entry with `"delete"` in `change.actions` (including replace sequences `["delete","create"]` or `["create","delete"]`) on stateful resources (`db_instance`, `rds_cluster`, `s3_bucket`, `storage_bucket`, `sql_database`).
   - **Open sensitive ingress**: reject `0.0.0.0/0` or `::/0` ingress rules covering admin or database ports (`22`, `3389`, `5432`, `3306`, `6379`, `27017`) or wildcard protocols (`-1` / `all`).
   - **Public exposure**: reject `publicly_accessible = true` and public bucket ACLs (`public-read`, `public-read-write`).
   - **Unencrypted storage**: reject `encrypted = false` and `storage_encrypted = false` on storage volumes, buckets, and databases.
   - **Hardcoded credentials**: flag literal `password` (and related credential) assignments instead of variable, data source, or secret-manager references; treat exposed literals as requiring rotation.
4. Verify `MODERATE` reliability and governance gates:
   - Flag `prevent_destroy = false` on stateful resources.
   - Confirm remote state backend configuration exists and enables locking (lock table or native lockfile) rather than unguarded local state.
5. Note any plan gaps that cannot be proven from static `.tf` files alone (computed module inputs, remote policy attachments, or unknown `(known after apply)` values).
6. Emit minimal, diff-ready HCL remediations and re-run `run_verifier` after edits to confirm zero unresolved `CRITICAL` findings.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt `apply` approval instead of guessing when:

1. **Missing or ambiguous target**: No `.tf` directory, HCL file, or plan JSON export is supplied, or the target path does not exist.
2. **Stateful delete or replacement**: A plan schedules `"delete"` or replacement on any stateful database or object-storage resource without documented backup verification and explicit human approval.
3. **Hardcoded literal credentials**: Plaintext passwords or access keys appear in `.tf` files or plan JSON; treat exposed values as potentially compromised requiring rotation.
4. **Open internet access to admin/DB ports**: Ingress allows `0.0.0.0/0` or `::/0` on `22`, `3389`, `5432`, `3306`, `6379`, or `27017` without documented compensating controls and explicit exception approval.
5. **Post-compaction or multi-pass drift**: During iterative remediation or after context compaction, stop approving plan changes until active `.tf` files, exported plan JSON, and latest verifier output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/terraform-safety-rules.md` manually against the supplied `.tf` or plan JSON excerpts, print `python scripts/audit_terraform_plan.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large plan JSON or small context window:** Filter `resource_changes` in batches (stateful deletes first, then ingress/public/encryption, then backend/lifecycle) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | RESOURCE: <addr_or_file:line> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or resumed review of a multi-file remediation, re-anchor via `read_target` on the target `.tf` files and plan JSON export, confirm `resource_changes` actions on stateful resources, and re-read the latest verifier JSON output via `verify_state` before approving apply steps.

## Output Contract

```markdown
## Terraform Plan Safety Audit - <target>

### Verdict & Summary
- Verdict: `SAFE-TO-APPLY` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Resource / Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Critical blockers**: stateful delete confirmation/snapshot, ingress restriction, encryption, public access removal, credential removal (plus rotation note).
2. **Lifecycle & state governance**: `prevent_destroy = true`, remote backend with locking.
3. **Verification**: re-generate plan and re-run `scripts/audit_terraform_plan.py`.

### Escalations & Gaps
- Any `[ESCALATE]` items, credential rotation requirements, or unknown computed plan values.
```

## Gotchas

- A plan replacement can appear as `["delete", "create"]` or `["create", "delete"]` inside `change.actions`; checking only `actions == ["delete"]` misses silent data-destroying replacements.
- Changing an immutable database attribute (such as engine version, subnet group, or KMS key) can force replacement even when no `destroy` command was requested.
- Setting `protocol = "-1"` with `0.0.0.0/0` opens every port, including SSH, RDP, and database ports, even when `from_port` and `to_port` are both `0`.
- Removing a hardcoded password from HCL does not clean prior state files or version-control history; always rotate exposed credentials and inspect state storage access.
