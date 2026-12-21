# Dependency Risk Matrix

Reference taxonomy, pinning tiers, lockfile rules, lifecycle-script supply-chain risks, and license compatibility categories for `dependency-risk-reviewer`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Version Pinning Tiers](#version-pinning-tiers)
- [Lockfile Presence Rules](#lockfile-presence-rules)
- [Lifecycle-Script Supply-Chain Risks](#lifecycle-script-supply-chain-risks)
- [Direct Git and Tarball URLs](#direct-git-and-tarball-urls)
- [Duplicate and Conflicting Dependencies](#duplicate-and-conflicting-dependencies)
- [License Compatibility Categories](#license-compatibility-categories)

## Severity Taxonomy

| Severity | Finding Codes | Operational Impact | Merge Gate |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `FLOATING_VERSION`, `UNPINNED_URL_DEPENDENCY`, `RISKY_LIFECYCLE_SCRIPT` | Arbitrary remote code execution at install time or completely unreproducible dependency resolution. | Block merge/release (`exit 1` in strict mode). |
| `MODERATE` | `MISSING_LOCKFILE`, `UNPINNED_PYTHON_REQ`, `DUPLICATE_CONFLICTING_DEP`, `COPYLEFT_LICENSE` | Silent transitive drift, conflicting version resolution, or legal distribution obligations. | Require remediation or documented waiver. |
| `INFO` | `LICENSE_MISSING` | Explicit license intent absent from package metadata; may complicate internal reuse or publication. | Track and clarify before publishing. |

## Version Pinning Tiers

### JavaScript / Node.js (`package.json`)

| Specifier Pattern | Tier | Handling |
| :--- | :--- | :--- |
| Exact version (`1.4.2`) | Pinned | Acceptable when paired with a committed lockfile. |
| Workspace / local link (`workspace:*`, `file:../pkg`, `link:../pkg`) | Local | Do not flag as floating external risk. |
| Caret / tilde (`^1.4.2`, `~1.4.2`) | Bounded range | Acceptable only with a committed lockfile; review major bumps on `0.x`. |
| Wildcard (`*`, `""`, `x`, `X`) or dist-tag (`latest`, `next`, `canary`) | Floating | `CRITICAL` (`FLOATING_VERSION`). Replace with an exact version or bounded range plus lockfile. |

### Python (`requirements*.txt`, `pyproject.toml`)

| Specifier Pattern | Tier | Handling |
| :--- | :--- | :--- |
| Exact pin (`==2.31.0`) | Pinned | Preferred for application deployments and reproducible builds. |
| Lower bound only (`>=2.0`), compatible release (`~=2.0`), bare package name | Loose | `MODERATE` (`UNPINNED_PYTHON_REQ`). Pin exact versions for applications; allow loose ranges only for reusable libraries with a separate lockfile. |
| Wildcard (`==*`, `.*`, `*`) | Floating | `CRITICAL` (`FLOATING_VERSION`). Replace with an exact version pin. |

## Lockfile Presence Rules

Every `package.json` outside `node_modules/` should be governed by a committed lockfile at the same directory or an enclosing workspace root:

- **npm:** `package-lock.json` or `npm-shrinkwrap.json`
- **Yarn:** `yarn.lock`
- **pnpm:** `pnpm-lock.yaml`
- **Bun:** `bun.lockb` or `bun.lock`

For Python projects, recommend committing a lockfile (`uv.lock`, `poetry.lock`, `Pipfile.lock`, or compiled hashed `requirements.lock`) alongside `pyproject.toml` when shipping services or containers.

## Lifecycle-Script Supply-Chain Risks

Inspect `scripts.preinstall`, `scripts.install`, `scripts.postinstall`, and `scripts.prepare` in every `package.json`. These hooks execute automatically during standard package installation.

High-risk indicators (`CRITICAL` / `RISKY_LIFECYCLE_SCRIPT`):

- Network download utilities such as `curl` or `wget` fetching remote payloads.
- Shell interpreters (`bash`, `sh`, `zsh`, `powershell`, `pwsh`) executing inline or piped commands.
- Dynamic code evaluation (`eval`, `Invoke-Expression`, `iex`, inline interpreter eval flags).

Safe inspection rule: review manifests statically first and never run an installation command on an untrusted package without disabling lifecycle scripts.

## Direct Git and Tarball URLs

Dependencies pointing directly to external URLs bypass registry immutability guarantees and checksum verification unless strictly anchored:

- **Flagged schemes:** `git+`, `git://`, `http://`, `https://`, `github:`, `gitlab:`, `bitbucket:`, `hg+`, `svn+`.
- **Risk:** Mutable branch names (`#main`, `#master`), floating tags, or unverified tarball URLs can silently serve different code over time.
- **Required anchor:** Pin VCS dependencies to a full 40-character hexadecimal commit SHA (for example, `#` or `@` followed by the full 40-hex commit hash) and prefer registry releases with lockfile integrity hashes.

## Duplicate and Conflicting Dependencies

- **JavaScript:** Flag a package declared in more than one section (`dependencies`, `devDependencies`, `peerDependencies`, `optionalDependencies`) with differing version specifiers.
- **Python:** Normalize names according to PEP 503 (lowercase, collapse runs of `-`, `_`, and `.` to `-`) before comparing across lines, extras, and requirement files.
- Resolve conflicts so a single intended version constraint governs builds and tests.

## License Compatibility Categories

| Category | Examples | Default Finding | Guidance |
| :--- | :--- | :--- | :--- |
| Permissive | `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Unlicense` | None | Generally compatible with proprietary and open-source distribution with attribution. |
| Weak copyleft | `LGPL-2.1`, `LGPL-3.0`, `MPL-2.0` | `MODERATE` for `LGPL` | Verify dynamic linking and modification-notice obligations before shipping. |
| Strong copyleft | `GPL-2.0`, `GPL-3.0`, `AGPL-3.0` | `MODERATE` (`COPYLEFT_LICENSE`) | Escalate for legal review if distributed in proprietary binaries or network services. |
| Missing / unspecified | Absent field, empty string, `UNLICENSED` | `INFO` (`LICENSE_MISSING`) | Document whether the package is private-internal or specify an SPDX identifier. |
