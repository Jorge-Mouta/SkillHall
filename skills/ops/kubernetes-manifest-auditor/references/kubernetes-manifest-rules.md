# Kubernetes Manifest Security & Reliability Rules

Reference taxonomy and hardening rules for `kubernetes-manifest-auditor`. All checks operate offline on single- or multi-document `.yaml`, `.yml`, and `.json` manifests and rendered Helm output.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Container and Pod SecurityContext Rules](#container-and-pod-securitycontext-rules)
- [Image Pinning Rules](#image-pinning-rules)
- [Resource Bounds and Health Probes](#resource-bounds-and-health-probes)
- [ServiceAccount Tokens and Root Filesystem](#serviceaccount-tokens-and-root-filesystem)
- [Safe Remediation Checklist](#safe-remediation-checklist)

## Severity Taxonomy

| Severity | Code | Definition | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `PRIVILEGED_CONTAINER` | Container or initContainer sets `securityContext.privileged: true`. | Block deploy; remove `privileged: true` and grant only minimal required capabilities. |
| `CRITICAL` | `HOST_NAMESPACE_ENABLED` | Pod spec sets `hostNetwork: true`, `hostPID: true`, or `hostIPC: true`. | Block deploy; isolate pod in cluster network and PID namespaces. |
| `CRITICAL` | `RUN_AS_ROOT` | Pod or container sets `securityContext.runAsUser: 0`. | Block deploy; switch to a non-zero UID (e.g., `10001`). |
| `CRITICAL` | `ALLOW_PRIVILEGE_ESCALATION` | Container or initContainer sets `securityContext.allowPrivilegeEscalation: true`. | Block deploy; set `allowPrivilegeEscalation: false`. |
| `CRITICAL` | `UNPINNED_IMAGE_TAG` | Container or initContainer uses `:latest` or omits an immutable tag or `sha256:` digest. | Block deploy; pin a version tag or `sha256:` digest. |
| `MODERATE` | `MISSING_RUN_AS_NON_ROOT` | Neither pod nor container sets `securityContext.runAsNonRoot: true`. | Add `runAsNonRoot: true` to pod or container `securityContext`. |
| `MODERATE` | `MISSING_RESOURCE_LIMITS` | Container omits `resources.limits` or lacks `cpu` / `memory` limits. | Define explicit CPU and memory limits to prevent noisy-neighbor exhaustion. |
| `MODERATE` | `MISSING_RESOURCE_REQUESTS` | Container omits `resources.requests` or lacks `cpu` / `memory` requests. | Define explicit CPU and memory requests for reliable scheduling. |
| `MODERATE` | `MISSING_LIVENESS_PROBE` | Regular container in `Deployment` or `StatefulSet` omits `livenessProbe`. | Add an appropriate HTTP, TCP, gRPC, or exec liveness probe. |
| `MODERATE` | `MISSING_READINESS_PROBE` | Regular container in `Deployment` or `StatefulSet` omits `readinessProbe`. | Add a readiness probe so traffic only routes to healthy pods. |
| `MINOR` | `AUTOMOUNT_SA_TOKEN_DEFAULT` | Pod spec does not explicitly disable `automountServiceAccountToken: false`. | Set `false` unless the workload genuinely queries the Kubernetes API. |
| `MINOR` | `WRITABLE_ROOT_FILESYSTEM` | Container does not set `securityContext.readOnlyRootFilesystem: true`. | Enable read-only root filesystem and mount `emptyDir` for writable scratch paths. |

## Container and Pod SecurityContext Rules

Evaluate both `podSpec.securityContext` and every container/initContainer `securityContext`:

- **Privileged mode:** Never enable `privileged: true` on application workloads.
- **Host namespaces:** Avoid `hostNetwork: true`, `hostPID: true`, and `hostIPC: true`; they bypass pod isolation boundaries.
- **Non-root identity:** Reject `runAsUser: 0`. Set `runAsNonRoot: true` and a non-zero UID/GID (`runAsUser: 10001`, `runAsGroup: 10001`).
- **Privilege escalation:** Reject `allowPrivilegeEscalation: true` and prefer explicitly setting `allowPrivilegeEscalation: false`.
- **Container overrides:** A container-level `runAsUser: 0` overrides a pod-level `runAsNonRoot: true`; check every container individually.

## Image Pinning Rules

Parse each container and initContainer `image` reference carefully:

1. If the reference contains `@sha256:` (digest pin), accept it as immutable.
2. Otherwise examine only the segment after the final `/` so a registry port (e.g., `registry.internal:5000/team/api`) is not mistaken for a tag.
3. If no `:` exists in the final segment, flag `UNPINNED_IMAGE_TAG` (untagged image defaults to `:latest`).
4. If the tag after `:` is empty or `latest` (case-insensitive), flag `UNPINNED_IMAGE_TAG`.
5. If the image contains Helm template braces (`{{ ... }}`), emit `[ESCALATE]` and audit rendered output instead.

## Resource Bounds and Health Probes

- **Requests and limits:** Require both `cpu` and `memory` under `resources.requests` and `resources.limits` for every container so the scheduler and OOM killer behave predictably.
- **Probes on `Deployment` and `StatefulSet`:** Require both `livenessProbe` and `readinessProbe` on regular `containers` (skip `initContainers`, which run once to completion).
- **Avoid coupling liveness to downstream databases:** Prefer lightweight internal health checks for `livenessProbe` and reserve dependency checks for `readinessProbe`.

## ServiceAccount Tokens and Root Filesystem

- **Token mounting:** Kubernetes mounts a ServiceAccount token by default when `automountServiceAccountToken` is omitted. Set `automountServiceAccountToken: false` on pods that do not interact with the cluster API.
- **Read-only root:** Set `securityContext.readOnlyRootFilesystem: true` and mount bounded `emptyDir` volumes for temporary directories that applications genuinely need to write.

## Safe Remediation Checklist

1. **Run offline verifier:** `python scripts/audit_k8s_manifests.py <target-path> --dry-run --format json`.
2. **Resolve all `CRITICAL` findings first:** remove privileged/host flags, eliminate `runAsUser: 0`, remove `allowPrivilegeEscalation: true`, and pin immutable tags or digests.
3. **Resolve `MODERATE` reliability items:** set `runAsNonRoot: true`, add CPU/memory `requests` and `limits`, and configure `livenessProbe` and `readinessProbe`.
4. **Apply `MINOR` defense-in-depth:** set `automountServiceAccountToken: false` and `readOnlyRootFilesystem: true` where compatible.
5. **Re-verify:** run `python scripts/audit_k8s_manifests.py <target-path> --format json` and confirm exit code `0` before cluster deploy.
