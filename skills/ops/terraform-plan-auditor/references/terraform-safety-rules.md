# Terraform Plan & HCL Safety Rules

Reference taxonomy and pre-apply verification rules for `terraform-plan-auditor`. All checks operate offline on `.tf` HCL definitions and `terraform show -json` plan exports without invoking cloud APIs or mutating state.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Stateful Resource Delete and Replacement Rules](#stateful-resource-delete-and-replacement-rules)
- [Network Ingress and Sensitive Port Matrix](#network-ingress-and-sensitive-port-matrix)
- [Storage Encryption and Public Exposure Checks](#storage-encryption-and-public-exposure-checks)
- [Credential Hygiene](#credential-hygiene)
- [State Locking and Lifecycle Guards](#state-locking-and-lifecycle-guards)
- [Safe Remediation Decision Tree](#safe-remediation-decision-tree)

## Severity Taxonomy

| Severity | Code | Definition | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `STATEFUL_RESOURCE_DELETE` | Plan `resource_changes` schedules `"delete"` (destroy or replace) on a stateful database or object-storage resource. | Block `apply`; require snapshot/backup proof and explicit human approval. |
| `CRITICAL` | `OPEN_INGRESS_SENSITIVE_PORT` | Ingress allows `0.0.0.0/0` or `::/0` on ports `22`, `3389`, `5432`, `3306`, `6379`, `27017`, or wildcard protocol (`-1` / `all`). | Block `apply`; restrict CIDR blocks to approved VPN, bastion, or private subnet ranges. |
| `CRITICAL` | `PUBLIC_EXPOSURE` | Resource enables `publicly_accessible = true` or sets a public bucket ACL (`public-read`, `public-read-write`). | Block `apply`; disable public access and enforce bucket public-access blocks. |
| `CRITICAL` | `UNENCRYPTED_STORAGE` | Storage volume, bucket, or database explicitly sets `encrypted = false` or `storage_encrypted = false`. | Block `apply`; enable encryption at rest with provider- or customer-managed KMS keys. |
| `CRITICAL` | `HARDCODED_CREDENTIAL` | Literal secret/password assigned in HCL or plan attributes instead of a variable, secret store, or random resource reference. | Block `apply`; remove literal, move to secret manager/input variable, and rotate exposed value. |
| `MODERATE` | `PREVENT_DESTROY_DISABLED` | Stateful resource explicitly sets `prevent_destroy = false` in `lifecycle`. | Remediate to `true` or document temporary decommissioning window. |
| `MODERATE` | `MISSING_STATE_LOCKING` | Remote backend (`s3` or `local`) lacks state locking (`dynamodb_table` or `use_lockfile = true`) or stores state locally. | Enable remote backend with state locking to prevent concurrent state corruption. |
| `MODERATE` | `MISSING_REMOTE_BACKEND` | Directory contains resources and a `terraform {}` block with no `backend` configuration. | Configure an encrypted remote backend with locking for shared environments. |

## Stateful Resource Delete and Replacement Rules

Inspect `resource_changes[].change.actions` in every `terraform show -json` export:

- `["delete"]`: direct destruction of the managed resource.
- `["delete", "create"]`: destroy-then-create replacement (downtime and data loss risk).
- `["create", "delete"]`: create-before-destroy replacement (still deletes the original stateful resource and any data not migrated).

Tracked stateful resource type tokens:

- Relational and managed databases: `db_instance`, `rds_cluster`, `sql_database`
- Object storage buckets: `s3_bucket`, `storage_bucket`
- Additional high-impact data stores: `dynamodb_table`, `ebs_volume`, `managed_disk`

When a stateful delete or replacement is unavoidable, require:

1. Verified snapshot or point-in-time backup taken immediately prior to apply.
2. Documented restore test or migration verification plan.
3. Explicit human sign-off on the exact resource address (`module.x.aws_db_instance.y`).

## Network Ingress and Sensitive Port Matrix

Flag any ingress block or rule allowing `0.0.0.0/0` or `::/0` where the port range overlaps:

| Port | Typical Service | Risk |
| :--- | :--- | :--- |
| `22` | SSH | Remote shell brute-force and key-theft exposure |
| `3389` | RDP | Remote desktop brute-force and exploit exposure |
| `5432` | PostgreSQL | Direct database authentication and data exfiltration |
| `3306` | MySQL / MariaDB | Direct database authentication and data exfiltration |
| `6379` | Redis | Unauthenticated or weak-auth cache/session compromise |
| `27017` | MongoDB | Direct NoSQL collection dump or ransomware |

Rules for range evaluation:

- Check inclusive overlap: `[from_port, to_port]` covers port `p` when `from_port <= p <= to_port`.
- Treat `protocol = "-1"` or `protocol = "all"` (or `from_port = 0` and `to_port = 0` with `-1`) as covering all ports.
- Allow `0.0.0.0/0` on ports `80` or `443` for intentionally public load balancers unless an organization policy prohibits it.

## Storage Encryption and Public Exposure Checks

- **Encryption at rest:** Reject explicit `encrypted = false` and `storage_encrypted = false` on RDS instances, EBS volumes, clusters, and buckets.
- **Public databases:** Reject `publicly_accessible = true` on database instances and clusters; place databases in private subnets accessed through application tiers or secure bastions.
- **Public buckets:** Reject `acl = "public-read"` and `acl = "public-read-write"`. Prefer private ACLs plus explicit CDN origin access controls for intentionally public static assets.

## Credential Hygiene

Never commit or plan literal secrets in attributes such as `password`, `master_password`, `admin_password`, `db_password`, `secret_key`, or `access_key`.

- **Acceptable references:** `var.<name>`, `data.<type>.<name>.<attr>`, `local.<name>`, `random_password.<name>.result`, `module.<name>.<output>`.
- **Rejected values:** non-empty quoted string literals in `.tf` files or plaintext string values in `change.after` inside plan JSON.
- **Post-detection action:** removing a literal from HCL is insufficient on its own because Terraform state and VCS history retain prior values. Rotate the exposed credential immediately and restrict state bucket access.

## State Locking and Lifecycle Guards

- **Remote state:** Use an encrypted remote backend (`s3`, `gcs`, `azurerm`, or managed Terraform backend) rather than `local` for team or CI-managed infrastructure.
- **Locking:** For `s3` backends, require either `dynamodb_table = "<lock-table>"` or `use_lockfile = true`.
- **Lifecycle protection:** Stateful resources should set:
  ```hcl
  lifecycle {
    prevent_destroy = true
  }
  ```
  Flag explicit `prevent_destroy = false` on stateful resources as `MODERATE`.

## Safe Remediation Decision Tree

1. **Run offline verifier:** `python scripts/audit_terraform_plan.py <target-path> --dry-run --format json`.
2. **Any `CRITICAL` findings?**
   - `STATEFUL_RESOURCE_DELETE`: emit `[ESCALATE]`, halt apply, require backup proof + explicit approval.
   - `HARDCODED_CREDENTIAL`: emit `[ESCALATE]`, replace literal with secret/variable reference, trigger credential rotation.
   - `OPEN_INGRESS_SENSITIVE_PORT`, `PUBLIC_EXPOSURE`, `UNENCRYPTED_STORAGE`: propose minimal HCL fix and re-plan.
3. **Only `MODERATE` findings?**
   - Add `prevent_destroy = true` on stateful resources and configure remote backend locking.
4. **Re-verify:** Re-export plan JSON after fixes and re-run `python scripts/audit_terraform_plan.py <target-path> --format json` (exit code `0`) before approving `apply`.
