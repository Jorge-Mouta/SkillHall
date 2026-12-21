---
name: kubernetes-manifest-auditor
description: Audit Kubernetes YAML and JSON manifests and rendered Helm templates for cluster security and reliability hazards including :latest or untagged container images, privileged containers, root UID or missing runAsNonRoot settings, hostNetwork or hostPID exposure, allowPrivilegeEscalation, missing CPU/memory requests and limits, missing livenessProbe or readinessProbe on Deployments and StatefulSets, automountServiceAccountToken defaults, and writable root filesystems. Use when reviewing Kubernetes manifests, rendered Helm charts, or pre-deploy cluster gates. Do not use for auditing Dockerfiles, reviewing Terraform cloud infrastructure plans, auditing GitHub Actions CI YAML, or reviewing application-level REST APIs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "kubernetes,k8s,helm,yaml,security,manifests"
  status: "VERIFIED"
---

# kubernetes-manifest-auditor

Audit Kubernetes YAML/JSON manifests and rendered Helm templates before deployment to catch privileged execution, host-namespace escapes, unpinned images, missing resource bounds, missing health probes, and unnecessary service-account token mounts. Always run the offline deterministic verifier first and block unresolved `CRITICAL` findings before applying manifests to a cluster.

## Inputs Expected

- Target manifest directory or single `.yaml`, `.yml`, or `.json` file (`<target-path>`).
- Optional workload context (batch job vs long-running service) and approved exception list.
- Optional rendered Helm output when reviewing chart templates containing values overrides.

## Abstract Capability Contract

- `list_workspace`: locate Kubernetes `.yaml`, `.yml`, and `.json` manifests without mutating cluster state or files.
- `read_target`: inspect workload specs, `securityContext`, container `image` references, `resources`, probes, and token mounting settings.
- `run_verifier`: execute `scripts/audit_k8s_manifests.py` in offline read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal, reviewable YAML/JSON patches for pinned images, restricted `securityContext`, resource bounds, and probes.
- `verify_state`: confirm raw verifier JSON output, pinned container tags/digests, non-root runtime settings, and zero remaining `CRITICAL` blockers.
- `emit_report`: output a prioritized readiness verdict (`READY`, `NEEDS-HARDENING`, `BLOCKED`) with actionable remediations.

## Execution Protocol

1. Load `references/kubernetes-manifest-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, Pod Security hardening defaults, image pinning rules, probe expectations, and remediation checklist.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_k8s_manifests.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-deploy checks, re-run without `--dry-run`: `python scripts/audit_k8s_manifests.py <target-path> --format json`.
3. Verify `CRITICAL` container and pod security gates:
   - **Privileged containers**: reject `securityContext.privileged: true`.
   - **Host namespaces**: reject `hostNetwork: true` and `hostPID: true` (and flag `hostIPC: true`).
   - **Root execution**: reject `runAsUser: 0` at either pod or container level.
   - **Privilege escalation**: reject `allowPrivilegeEscalation: true` on containers and initContainers.
   - **Image pinning**: reject `:latest` tags and untagged images; require explicit version tags or `sha256:` digests.
4. Verify `MODERATE` reliability and defense-in-depth gates:
   - Confirm `runAsNonRoot: true` is set at the pod or container level when not already blocked as `runAsUser: 0`.
   - Confirm every container defines both `resources.requests` (`cpu`, `memory`) and `resources.limits` (`cpu`, `memory`).
   - Confirm every regular container in `Deployment` and `StatefulSet` workloads defines `livenessProbe` and `readinessProbe`.
5. Verify `MINOR` hardening hygiene gates:
   - Recommend `automountServiceAccountToken: false` when the workload does not call the Kubernetes API.
   - Recommend `readOnlyRootFilesystem: true` with explicit writable `emptyDir` mounts for scratch paths.
6. Emit minimal, diff-ready YAML/JSON patches and re-run `run_verifier` after edits to verify zero remaining `CRITICAL` findings.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt deployment approval instead of guessing when:

1. **Missing or ambiguous target**: No manifest path, directory, or YAML/JSON content is supplied, or the target path does not exist.
2. **Privileged or host-namespace request**: A workload enables `privileged: true`, `hostNetwork: true`, or `hostPID: true` without a documented infrastructure justification and explicit exception approval.
3. **Root UID execution**: A manifest pins `runAsUser: 0` without documented compensating sandbox controls and explicit approval.
4. **Unrendered Helm templates**: Manifests still contain unresolved template expressions (`{{ ... }}`) so security fields and image tags cannot be deterministically verified; render first before approving.
5. **Post-compaction or multi-manifest drift**: During iterative remediation or after context compaction, stop approving manifests until active YAML/JSON files and the latest verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/kubernetes-manifest-rules.md` manually against the supplied YAML/JSON manifests, print `python scripts/audit_k8s_manifests.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large multi-document bundle or small context window:** Audit one workload manifest per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | TARGET: <kind/name:container> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or resumed review on a multi-manifest chart, re-anchor via `read_target` on the active manifest files, confirm pod/container `securityContext` and image references, and re-read the latest verifier JSON output via `verify_state` before proposing further edits.

## Output Contract

```markdown
## Kubernetes Manifest Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `manifests=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Workload / Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Hardening Plan
1. **Critical security fixes**: remove `privileged`, `hostNetwork`/`hostPID`, `runAsUser: 0`, `allowPrivilegeEscalation: true`; pin image tags/digests.
2. **Reliability & non-root enforcement**: add `runAsNonRoot: true`, CPU/memory `requests`/`limits`, `livenessProbe`, and `readinessProbe`.
3. **Least-privilege hygiene**: set `automountServiceAccountToken: false` and `readOnlyRootFilesystem: true`.
4. **Verification**: re-run `scripts/audit_k8s_manifests.py` after rendering/edits.

### Escalations & Gaps
- Any `[ESCALATE]` items, unrendered Helm expressions, or approved daemon/CNI exceptions.
```

## Gotchas

- An untagged image like `nginx` implicitly resolves to `:latest`; always check both explicit `:latest` and missing tag segments after the final `/` (without confusing a registry port like `registry:5000/app` for a tag).
- Pod-level `securityContext` sets defaults, while container-level `securityContext` can override `runAsUser: 0` or `allowPrivilegeEscalation: true`; inspect both levels plus `initContainers`.
- Omitting `allowPrivilegeEscalation` defaults to allowing privilege escalation unless explicitly set to `false` under restricted Pod Security standards.
- Auditing raw unrendered Helm templates produces false confidence; always audit rendered manifests with production values applied.
