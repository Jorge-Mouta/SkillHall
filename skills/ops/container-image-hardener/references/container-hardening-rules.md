# Container Image Hardening Rules

Reference taxonomy, security invariants, and build-optimization rules for `container-image-hardener`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Base Image Pinning and Multi-Stage Builds](#base-image-pinning-and-multi-stage-builds)
- [Least-Privilege Runtime Identity](#least-privilege-runtime-identity)
- [Secrets and Remote Installer Hygiene](#secrets-and-remote-installer-hygiene)
- [Build Context and `.dockerignore` Checklist](#build-context-and-dockerignore-checklist)
- [Layer Caching, Package Installs, and Healthchecks](#layer-caching-package-installs-and-healthchecks)
- [Hardening Review Workflow](#hardening-review-workflow)

## Severity Taxonomy

| Severity | Verifier Code | Rule Summary | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `UNPINNED_BASE_IMAGE` | `FROM` uses `:latest` or omits both tag and digest (excluding `scratch` and internal stage aliases). | Block release; pin an explicit version tag or immutable `sha256:` digest. |
| `CRITICAL` | `MISSING_NON_ROOT_USER` | Final build stage declares no `USER` instruction. | Block release; create and switch to an unprivileged user and UID. |
| `CRITICAL` | `ROOT_RUNTIME_USER` | Final build stage sets `USER root`, `USER 0`, or a root UID prefix. | Block release unless explicitly escalated and approved with compensating controls. |
| `CRITICAL` | `INLINE_SECRET_ARG_ENV` | `ARG` or `ENV` with a secret-like name (`PASSWORD`, `SECRET`, `API_KEY`, `TOKEN`) sets an inline literal value. | Block release; remove literal, inject secrets at runtime or build-secret mount, and rotate exposed values. |
| `CRITICAL` | `UNVERIFIED_PIPED_INSTALLER` | `RUN` pipes remote download output directly into a shell interpreter without checksum or signature verification. | Block release; download pinned artifact, verify digest or signature, then install. |
| `MODERATE` | `REMOTE_ADD_URL` | `ADD` references an `http://` or `https://` remote URL. | Replace with explicit verified fetch step or copy artifact from a builder stage. |
| `MODERATE` | `MISSING_DOCKERIGNORE` | No `.dockerignore` file exists beside the Dockerfile. | Create `.dockerignore` excluding VCS, caches, tests, and local private files. |
| `MINOR` | `APT_CACHE_OR_RECOMMENDS` | `apt-get install` omits `--no-install-recommends` or fails to remove `/var/lib/apt/lists/*` in the same `RUN`. | Add flag and clean package lists in the same layer to minimize image size. |
| `MINOR` | `MISSING_HEALTHCHECK` | Final stage defines no `HEALTHCHECK` instruction (or disables it via `HEALTHCHECK NONE`). | Add lightweight HTTP or CLI health probe or document orchestrator-managed exception. |

## Base Image Pinning and Multi-Stage Builds

- **Prefer digest pinning** (`repo/image:tag@sha256:<64-hex>`) for production images so rebuilds resolve to identical bytes even if a tag is republished.
- **Minimum acceptable pin:** explicit immutable patch/minor version tag (never `:latest` or bare untagged image names).
- **Stage separation:**
  1. `builder` stage: full SDK, compilers, build tools, dependency resolution.
  2. `runtime` stage: minimal base image (slim, alpine, or distroless), runtime libraries only, compiled artifacts copied via `COPY --from=builder`.
- **Internal aliases:** `FROM builder AS runtime` is exempt from external pinning rules because `builder` is validated at its own declaration.
- **Minimal base exception:** `FROM scratch` is exempt from tag/digest requirements because it contains no external filesystem.

## Least-Privilege Runtime Identity

- Define an explicit non-root user and group with numeric UID/GID above 1000 (for example `10001:10001`) so file ownership stays predictable across hosts and orchestrators.
- Set ownership during copy (`COPY --chown=10001:10001`) rather than running recursive `chown` in a separate layer that duplicates file bytes.
- Place `USER 10001:10001` in the **final** stage after any package installation or directory creation that requires root privileges.
- Remember that `USER` instructions do not propagate across `FROM` boundaries; verify the last `FROM` block specifically.

## Secrets and Remote Installer Hygiene

- Never assign literal credentials to `ARG` or `ENV` instructions, even if unset in a later stage. Docker build metadata, layer history, and cached layers preserve earlier values.
- If a secret-named literal is discovered in a Dockerfile or committed build script, emit `[ESCALATE]`, remove it from source, switch to BuildKit secret mounts or runtime injection, and flag the credential for rotation.
- Never pipe unverified remote download output directly into a shell interpreter (`sh`, `bash`, `ash`, `zsh`). Instead:
  1. Pin a specific release URL and version.
  2. Verify the downloaded archive against a published `sha256sum`, `sha512sum`, or GPG signature (`gpg --verify`).
  3. Unpack and remove the archive within the same `RUN` instruction.
- Avoid `ADD` for remote HTTP/HTTPS URLs because `ADD` lacks checksum verification, cannot combine cleanup in the same layer, and silently changes caching semantics. Use `COPY` for local files and explicit verified fetches for external artifacts.

## Build Context and `.dockerignore` Checklist

Place a `.dockerignore` file alongside every Dockerfile to prevent accidental secret leakage and unnecessary context transfers:

- Version control directories and metadata (`.git`, `.gitignore`, `.gitattributes`).
- Local caches and compiled artifacts (`__pycache__`, `*.pyc`, `node_modules`, `dist`, `build`, `.pytest_cache`, `coverage`).
- Virtual environments (`.venv`, `venv`).
- Tests, fixtures, docs, and scratch outputs not needed at runtime.
- Local secret configuration files and private key material (ignore private configuration files, `*.pem`, `*.key`, and credential dumps).
- Backup and OS junk files (`*.bak`, `*.tmp`, `.DS_Store`, `Thumbs.db`).

## Layer Caching, Package Installs, and Healthchecks

- Order instructions from least-frequently changed to most-frequently changed:
  1. Base image `FROM` and OS dependencies.
  2. Dependency lockfiles and manifest files (`package.json`, `requirements.txt`, `pyproject.toml`).
  3. Dependency installation step.
  4. Application source code (`COPY`).
- Always pass `--no-install-recommends` to `apt-get install`, pass `-y` for non-interactive installs, and remove `/var/lib/apt/lists/*` in the same `RUN` instruction.
- Add a fast, side-effect-free `HEALTHCHECK` probe in the final stage (for example checking a local `/healthz` endpoint with short `--timeout`, `--interval`, and `--retries`). Note if an orchestrator overrides health checks, and document that choice clearly.

## Hardening Review Workflow

1. Run `python scripts/audit_container_image.py <target-path> --dry-run --format json`.
2. Resolve every `CRITICAL` finding first; escalate any inline secret literal or unapproved root runtime request.
3. Add or tighten `.dockerignore` and replace remote `ADD` URLs.
4. Optimize multi-stage boundaries, cache order, package flags, and `HEALTHCHECK`.
5. Re-run `python scripts/audit_container_image.py <target-path> --format json` and confirm exit code `0` with zero `CRITICAL` items.
