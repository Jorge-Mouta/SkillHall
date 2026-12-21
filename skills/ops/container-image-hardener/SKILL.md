---
name: container-image-hardener
description: Harden Dockerfiles and container build contexts for minimal image size, reproducible layer caching, and least-privilege runtime security using multi-stage builds, pinned base digests or versions, non-root USER enforcement, .dockerignore hygiene, HEALTHCHECK probes, and secret-free build definitions. Use when authoring, reviewing, or hardening Dockerfiles, Containerfiles, or container build contexts before release. Do not use for auditing Kubernetes Deployment YAML pods/NetworkPolicies, auditing GitHub Actions workflow permissions, auditing Terraform cloud state, or scanning Python application code for SQL injection.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "container,dockerfile,dockerignore,hardening,security,least-privilege"
  status: "VERIFIED"
---

# container-image-hardener

Harden container image definitions and build contexts for small attack surface, deterministic builds, and least-privilege runtime execution. Run the deterministic Dockerfile and `.dockerignore` verifier first, then review multi-stage separation, layer cache ordering, and runtime identity before approving an image for release.

## Inputs Expected

- Target repository path, container build directory, or single `Dockerfile` path (`<target-path>`).
- Optional `.dockerignore` file alongside the Dockerfile when local verifier execution is unavailable.
- Optional build-stage target, base image registry policy, or approved runtime UID/GID constraints.

## Abstract Capability Contract

- `list_workspace`: locate `Dockerfile*` definitions and companion `.dockerignore` files in the build context without mutating files.
- `read_target`: inspect base image references, build stages, package install commands, `USER`, `ARG`, `ENV`, `ADD`, `HEALTHCHECK`, and ignore rules.
- `run_verifier`: execute `scripts/audit_container_image.py` in read-only or `--dry-run` mode to collect deterministic findings.
- `propose_diff`: emit minimal, reviewable hardening patches for Dockerfile stages, pinning, non-root execution, and `.dockerignore`.
- `verify_state`: confirm raw verifier JSON output, pinned image references, final-stage runtime identity, and post-edit cleanliness.
- `emit_report`: output a prioritized hardening verdict (`HARDENED`, `NEEDS-HARDENING`, `BLOCKED`) with actionable remediations.

## Execution Protocol

1. Load `references/container-hardening-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, digest pinning standards, multi-stage layout, `.dockerignore` checklist, and layer-caching rules.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_container_image.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-release checks, re-run without `--dry-run`: `python scripts/audit_container_image.py <target-path> --format json`.
3. Verify `CRITICAL` container security gates:
   - **Base image pinning**: confirm every external `FROM` stage pins an immutable tag or `sha256:` digest; reject `:latest` and untagged images (allow `scratch` and internal stage aliases).
   - **Non-root final stage**: verify the final build stage defines a non-root `USER` (not `root` or UID `0`).
   - **Secret-free build definitions**: ensure `ARG` and `ENV` declarations named like `PASSWORD`, `SECRET`, `API_KEY`, or `TOKEN` never carry inline literal values.
   - **Verified remote installers**: block unverified shell-piped remote downloads in `RUN` commands; require pinned release artifacts and checksum or signature verification.
4. Verify `MODERATE` and `MINOR` build hygiene gates:
   - Replace remote `ADD` URL fetches with explicit verified download steps or `COPY` from build stages.
   - Confirm a `.dockerignore` exists beside each Dockerfile and excludes VCS metadata, caches, local tests, build outputs, and private config files.
   - Verify package installs avoid recommended extras (`--no-install-recommends`) and clear package index caches in the same layer.
   - Confirm an explicit `HEALTHCHECK` instruction exists unless health probing is intentionally delegated and documented.
5. Check multi-stage separation and layer cache ordering: copy dependency manifests before application source, compile in builder stages, and copy only runtime artifacts into the minimal final stage.
6. Emit minimal, diff-ready Dockerfile and `.dockerignore` patches, then re-run `run_verifier` to verify zero remaining `CRITICAL` blockers.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt release approval instead of guessing when:

1. **Missing or ambiguous target**: No Dockerfile path, build directory, or Dockerfile content is supplied, or the target path does not exist.
2. **Inline secrets in `ARG`/`ENV`**: Secret-named variables contain literal values baked into image metadata or layer history; treat exposed values as potentially compromised requiring rotation.
3. **Privileged root runtime request**: A user asks to ship the final stage as `root` or UID `0` without an explicit documented exception and compensating sandbox controls.
4. **Unverified remote binary or installer**: A `RUN` step downloads and executes remote scripts or binaries without pinned versions and checksum verification.
5. **Multi-stage edit drift or compaction**: During iterative hardening or after context compaction, stop approving Dockerfile changes until active base pins, final-stage `USER`, and latest verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/container-hardening-rules.md` manually against the supplied Dockerfile and `.dockerignore`, print `python scripts/audit_container_image.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or multiple Dockerfiles:** Audit one Dockerfile per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | TARGET: <file:line> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or resumed review on multi-stage hardening, re-anchor via `read_target` on the Dockerfile and companion `.dockerignore`, verify final-stage `USER` and pinned `FROM` lines, and re-read the latest verifier JSON output via `verify_state` before proposing further edits.

## Output Contract

```markdown
## Container Image Hardening Audit - <target>

### Verdict & Summary
- Verdict: `HARDENED` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `dockerfiles=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Hardened Patch Plan
1. **Critical security fixes**: base pinning, non-root `USER`, secret removal (plus rotation note), verified installers.
2. **Build context & fetch hygiene**: `.dockerignore` additions and replacing remote `ADD` URLs.
3. **Size, caching & probes**: multi-stage separation, `--no-install-recommends` + cache cleanup, `HEALTHCHECK`.

### Escalations & Gaps
- Any `[ESCALATE]` items, rotation requirements, or unverified runtime constraints.
```

## Gotchas

- Passing a secret via `ARG` still leaks it in image build history and layer caches; use build-time secret mounts instead of `ARG` or `ENV` literals.
- Setting `USER appuser` in an early builder stage does not carry over to a later `FROM` final stage; the final stage needs its own non-root `USER` instruction.
- Clearing package lists in a separate `RUN` instruction leaves the downloaded index bytes permanently inside the earlier layer; combine install and cleanup in one `RUN`.
- Forgetting `.dockerignore` lets local caches, VCS history, and private config files invalidate layer caches and accidentally leak into image layers via broad `COPY . .` commands.
