---
name: cloud-iam-auditor
description: Audit cloud IAM policy documents (AWS IAM JSON, GCP role and binding JSON, and Azure RBAC JSON) for least-privilege violations including full wildcard Action or Resource grants, privilege-escalation actions (iam:PassRole, iam:CreatePolicyVersion, sts:AssumeRole on *), public principals (Principal *, allUsers, allAuthenticatedUsers), broad service wildcards, and missing Condition blocks on cross-account trust policies. Use when reviewing IAM policies, role definitions, or trust documents before deployment. Do not use for scanning source code for leaked API keys, auditing application JWT/IDOR middleware, auditing Terraform VPC networking, or auditing Kubernetes pod specs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "iam,cloud,aws,gcp,azure,least-privilege,rbac,security"
  status: "VERIFIED"
---

# cloud-iam-auditor

Audit AWS IAM, GCP IAM, and Azure RBAC JSON policy documents for least-privilege violations, privilege-escalation paths, public exposure, and unguarded cross-account trust grants. Produce deterministic findings before deployment and pair every violation with a minimal scoped replacement.

## Inputs Expected

- Target IAM policy file or directory containing `.json` policy documents (`<target-path>`).
- Optional cloud account context (account ID, project ID, or subscription ID) to confirm cross-account trust boundaries.
- Optional compensating-control context (Service Control Policies, permission boundaries, or VPC endpoints) when evaluating broad grants.

## Abstract Capability Contract

- `list_workspace`: locate AWS, GCP, and Azure IAM `.json` policy files in `<target-path>` without modifying files.
- `read_target`: inspect policy statements, bindings, role permissions, principals, resources, and condition blocks.
- `run_verifier`: execute `scripts/audit_cloud_iam.py` in read-only `--dry-run` or strict mode to collect deterministic findings.
- `search_corpus`: confirm whether flagged roles or policies are referenced by live workloads or cross-account automation before proposing tightening.
- `propose_diff`: emit minimal least-privilege JSON diffs scoping actions, resources, principals, and `Condition` blocks without widening access.
- `verify_state`: confirm raw verifier JSON output, exact policy paths, and re-run results after remediation edits.
- `emit_report`: output a prioritized IAM verdict (`PASS`, `NEEDS-REMEDIATION`, `BLOCKED`) with severity-ranked findings and scoped fixes.

## Execution Protocol

1. Load `references/cloud-iam-least-privilege.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, provider-specific check rules (AWS, GCP, Azure), and least-privilege remediation patterns.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_cloud_iam.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or local checks, re-run without `--dry-run`: `python scripts/audit_cloud_iam.py <target-path> --format json`.
   - For human-readable terminal summaries, pass `--format text`: `python scripts/audit_cloud_iam.py <target-path> --format text`.
3. Evaluate every provider schema deterministically:
   - **AWS IAM**: flag `Effect: "Allow"` combining wildcard `Action: "*"` with `Resource: "*"` (`CRITICAL`), public `Principal: "*"` lacking restrictive conditions (`CRITICAL`), escalation actions (`iam:PassRole`, `iam:PutUserPolicy`, `iam:AttachRolePolicy`, `iam:CreatePolicyVersion`, `sts:AssumeRole`) on wildcard resources (`CRITICAL`), broad service wildcards such as `s3:*`, `ec2:*`, `kms:*` (`MODERATE`), and cross-account `AssumeRole` trust policies missing `sts:ExternalId` or `aws:SourceAccount` conditions (`MODERATE`).
   - **GCP IAM**: flag `allUsers` and `allAuthenticatedUsers` bindings lacking restrictive conditions (`CRITICAL`), `roles/owner` or wildcard permissions (`CRITICAL`), and broad service wildcards (`MODERATE`).
   - **Azure RBAC**: flag `*` action grants at root or subscription scope (`CRITICAL`) and broad provider wildcards such as `Microsoft.Storage/*` (`MODERATE`).
4. Check for explicit `Deny` statements and `Condition` guards before escalating borderline rules; never assume an undocumented SCP or org policy neutralizes a wildcard grant.
5. Check active workload usage via `search_corpus` and propose minimal least-privilege JSON diffs that replace wildcards with explicit actions, resource ARNs/scopes, and trust conditions.
6. Verify remediation by re-running the verifier after edits and confirming `critical=0`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation or approval when:

1. **Missing or ambiguous target**: No policy JSON file, directory path, or policy payload is provided, or the target path does not exist.
2. **Unparseable or truncated IAM policy**: Malformed JSON prevents evaluating whether `Allow` statements grant wildcard, escalation, or public access.
3. **Blind production permission removal**: Request asks to strip permissions or revoke live production roles without identifying dependent workloads or checking blast radius.
4. **Undocumented compensating controls**: Risk acceptance relies on unverified external controls (SCPs, org policies, permission boundaries) not present in the audit inputs.
5. **Context drift during multi-policy reviews**: Stop issuing diffs after session loss or compaction until active policy files and verifier output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/cloud-iam-least-privilege.md` manually to each supplied JSON document, print `python scripts/audit_cloud_iam.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or oversized policy bundle:** Audit one policy file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | ACTION: <scoped fix>`
- **Post-compaction re-anchoring:** After context compaction during a multi-policy audit, re-anchor via `read_target` on the target IAM JSON files and saved verifier JSON output on disk, then confirm current finding counts via `verify_state` before proposing further diffs.

## Output Contract

```markdown
## Cloud IAM Least-Privilege Audit - <target>

### Verdict & Summary
- Verdict: `PASS` | `NEEDS-REMEDIATION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | iam_files_parsed=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Provider | Path | Evidence | Scoped Remediation |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Least-Privilege Remediation Plan
1. **Immediate blockers (`CRITICAL`)**: remove full wildcards, public principals, and unguarded escalation actions.
2. **Hardening (`MODERATE`)**: narrow service wildcards and add `sts:ExternalId` or `aws:SourceAccount` trust conditions.
3. **Verification**: re-run `scripts/audit_cloud_iam.py` and confirm workload access in staging before rollout.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified compensating controls, or skipped non-IAM files.
```

## Gotchas

- `Action: ["*"]` inside an explicit `Effect: "Deny"` statement is a valid guardrail, not a privilege violation; always check `Effect`.
- `sts:AssumeRole` with `Principal.AWS` set to an external account ARN is vulnerable to confused-deputy abuse when `Condition` omits `sts:ExternalId` and `aws:SourceAccount`.
- GCP `allAuthenticatedUsers` grants access to every authenticated Google account globally, not only employees inside your organization.
- Azure `dataActions` control data-plane access separately from `actions`; auditing only `actions` misses broad storage or secret-plane grants.
