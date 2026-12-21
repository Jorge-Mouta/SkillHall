# Cloud IAM Least-Privilege Reference

Deterministic rules, provider schemas, and remediation patterns for `cloud-iam-auditor` across AWS IAM, GCP IAM, and Azure RBAC JSON documents.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [AWS IAM Checks](#aws-iam-checks)
- [GCP IAM Checks](#gcp-iam-checks)
- [Azure RBAC Checks](#azure-rbac-checks)
- [Remediation Patterns](#remediation-patterns)
- [Escalation and Rollout Decision Tree](#escalation-and-rollout-decision-tree)

## Severity Taxonomy

| Severity | Definition | Examples | Gate Behavior |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Unbounded administrative reach, anonymous/global exposure, or direct privilege-escalation primitive on wildcard scope. | AWS `Allow` with `Action: "*"` + `Resource: "*"`; AWS `Principal: "*"` without restrictive `Condition`; GCP `allUsers` or `allAuthenticatedUsers` without `condition`; `iam:PassRole`, `iam:PutUserPolicy`, `iam:AttachRolePolicy`, `iam:CreatePolicyVersion`, `sts:AssumeRole` on `*`; GCP `roles/owner`; Azure `*` action at `/` or subscription scope. | Verdict `NEEDS-REMEDIATION`; exit `1` without `--dry-run`. |
| `MODERATE` | Over-broad access or missing trust guardrails that increase blast radius even when not full admin. | AWS service wildcards (`s3:*`, `ec2:*`, `kms:*`); GCP service wildcards (`storage.*`); Azure provider wildcards (`Microsoft.Storage/*`); cross-account `sts:AssumeRole` trust policy missing `sts:ExternalId` or `aws:SourceAccount`; malformed JSON file. | Verdict `NEEDS-REMEDIATION` (no exit failure alone). |
| `MINOR` | Hygiene or maintainability notes that do not grant immediate excess privilege. | Missing policy `Sid` identifiers, overly wide date ranges on expiring conditions, or informational notes. | Tracked for routine hardening. |

Never classify an explicit `Effect: "Deny"` guardrail as a wildcard grant. Always inspect `Effect` and `Condition` before assigning severity.

## AWS IAM Checks

1. **Full wildcard allow (`AWS_WILDCARD_ALLOW`, `CRITICAL`)**:
   - Trigger: `Effect == "Allow"` AND `Action` contains `"*"` (or `"*:*"`) AND `Resource` contains `"*"`.
   - Remediation: enumerate exact API operations and concrete ARN prefixes (including region and account ID).
2. **Public principal (`AWS_PUBLIC_PRINCIPAL`, `CRITICAL`)**:
   - Trigger: `Effect == "Allow"` AND `Principal` is `"*"` or contains `"*"` (e.g., `{"AWS": "*"}`) without a restrictive `Condition` key (`aws:SourceAccount`, `aws:SourceArn`, `aws:PrincipalOrgID`, `aws:SourceIp`, `aws:SourceVpc`, `aws:SourceVpce`, `sts:ExternalId`).
   - Remediation: replace `"*"` with exact principal ARNs or add strict `aws:PrincipalOrgID` / `aws:SourceArn` conditions.
3. **Privilege-escalation actions on wildcard resources (`PRIVILEGE_ESCALATION_ACTION`, `CRITICAL`)**:
   - High-risk actions: `iam:PassRole`, `iam:PutUserPolicy`, `iam:AttachRolePolicy`, `iam:CreatePolicyVersion`, `iam:AttachUserPolicy`, `iam:AttachGroupPolicy`, `iam:PutRolePolicy`, `iam:PutGroupPolicy`, `iam:SetDefaultPolicyVersion`, `iam:UpdateAssumeRolePolicy`, `sts:AssumeRole`.
   - Trigger: `Effect == "Allow"` AND matching action AND resource is `"*"` or contains a wildcard segment (e.g., `arn:aws:iam::*:role/*`).
   - Remediation: scope `Resource` to exact role/policy ARNs and pair `iam:PassRole` with `iam:PassedToService`.
4. **Broad service wildcards (`BROAD_SERVICE_WILDCARD`, `MODERATE`)**:
   - Trigger: `Effect == "Allow"` AND action matches `<service>:*` (for example `s3:*`, `ec2:*`, `kms:*`, `lambda:*`).
   - Remediation: split read (`Get*`, `List*`, `Describe*`) and write operations to match the workload's real API calls.
5. **Cross-account trust missing guardrails (`TRUST_MISSING_EXTERNAL_ID_OR_SOURCE_ACCOUNT`, `MODERATE`)**:
   - Trigger: `Effect == "Allow"`, action includes `sts:AssumeRole`, `Principal.AWS` names specific account(s) or role ARN(s) (non-wildcard), and `Condition` omits `sts:ExternalId`, `aws:SourceAccount`, and `aws:SourceArn`.
   - Remediation: add `StringEquals` on `sts:ExternalId` (third-party SaaS) or `aws:SourceAccount` / `aws:SourceArn` (service/internal cross-account).

## GCP IAM Checks

Recognizes policy binding documents (`bindings[]`) and custom role definitions (`includedPermissions[]`):

1. **Public member bindings (`GCP_PUBLIC_PRINCIPAL`, `CRITICAL`)**:
   - Trigger: `bindings[].members` contains `allUsers` or `allAuthenticatedUsers` with no `condition.expression`.
   - Note: `allAuthenticatedUsers` grants access to any authenticated Google account on the internet, not just domain users.
2. **Primitive owner or wildcard role (`PRIVILEGE_ESCALATION_ACTION`, `CRITICAL`)**:
   - Trigger: `bindings[].role` is `roles/owner`, or custom role `includedPermissions` contains `*` or `resourcemanager.projects.setIamPolicy`.
   - Remediation: replace primitive roles with predefined job-function roles (for example `roles/storage.objectViewer`) or minimal custom roles.
3. **Broad service wildcards (`BROAD_SERVICE_WILDCARD`, `MODERATE`)**:
   - Trigger: `includedPermissions` contains entries ending in `.*` (for example `storage.*`, `compute.*`).
   - Remediation: list explicit `<service>.<resource>.<verb>` permissions.

## Azure RBAC Checks

Recognizes custom role definition JSON with `properties.permissions` or top-level `permissions`:

1. **Full wildcard action (`AZURE_WILDCARD_ALLOW`, `CRITICAL`)**:
   - Trigger: `actions` or `dataActions` contains `"*"` (especially with `assignableScopes` containing `"/"` or `/subscriptions/...`).
2. **Privilege escalation actions (`PRIVILEGE_ESCALATION_ACTION`, `CRITICAL`)**:
   - Trigger: `actions` grants `Microsoft.Authorization/*/Write` or `Microsoft.Authorization/roleAssignments/write` across wildcard or root scopes.
3. **Broad provider wildcard (`BROAD_SERVICE_WILDCARD`, `MODERATE`)**:
   - Trigger: `actions` or `dataActions` matches `Microsoft.<Provider>/*` (for example `Microsoft.Storage/*`).
   - Remediation: enumerate exact read/write operations and restrict `assignableScopes` to a dedicated resource group.

## Remediation Patterns

- **Replace `Action: "*"` + `Resource: "*"`** with discrete actions and explicit resource ARNs:
  - Prefer `s3:GetObject` and `s3:PutObject` on `arn:aws:s3:::app-artifacts/releases/*` over `s3:*` on `*`.
- **Guard `iam:PassRole`** with a service condition:
  - Constrain `Resource` to the exact execution role ARN and require `StringEquals: {"iam:PassedToService": "lambda.amazonaws.com"}`.
- **Harden cross-account trust policies**:
  - Require `StringEquals` on `sts:ExternalId` (unique per tenant) or `aws:SourceAccount` plus `ArnLike` on `aws:SourceArn`.
- **Separate read-only and mutating roles**:
  - Split CI deploy roles from runtime application roles so read workloads never inherit write or IAM mutation rights.

## Escalation and Rollout Decision Tree

1. **Run offline scan first**: execute `scripts/audit_cloud_iam.py <target-path> --dry-run --format json`.
2. **Classify every finding**:
   - Malformed JSON -> emit `[ESCALATE]`; do not mark compliant.
   - Public principal or full wildcard -> block rollout until scoped.
   - Cross-account `AssumeRole` lacking `Condition` -> coordinate `sts:ExternalId` / `aws:SourceAccount` rollout with the caller before enforcing.
3. **Verify blast radius**: confirm which workloads assume the role using `search_corpus` and telemetry logs before removing permissions in production.
4. **Enforce gate**: re-run `scripts/audit_cloud_iam.py <target-path> --format json` after edits and require exit code `0` (`critical=0`).
