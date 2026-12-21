---
name: dependency-risk-reviewer
description: Audit third-party package manifests and lockfiles (package.json, requirements.txt, pyproject.toml) for unpinned floating versions (*, latest, unpinned git URLs), missing lockfiles, risky lifecycle install scripts (preinstall/postinstall invoking shell downloaders), duplicate or conflicting packages, and copyleft or unlicensed compliance risks before merging or shipping. Use when reviewing dependency updates, verifying reproducible builds, or auditing supply-chain and license risk in package manifests. Do not use for scanning source code for leaked API keys, auditing AI skill packages for prompt injection, reviewing PR application logic regressions, or designing cloud IAM policies.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "dependencies,supply-chain,lockfile,pinning,licensing,manifest"
  status: "VERIFIED"
---

# dependency-risk-reviewer

Audit third-party package manifests and lockfiles before merging or shipping to keep builds reproducible, supply-chain safe, and license compliant. Produce a deterministic inventory first, classify pinning, script, lockfile, and license findings by severity, and propose minimal remediation edits without blind mass upgrades.

## Inputs Expected

- Target repository path, subdirectory, or manifest file (`<target-path>`), such as `package.json`, `requirements.txt`, or `pyproject.toml`.
- Optional lockfile presence listing (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `uv.lock`, `poetry.lock`) when local verifier execution is unavailable.
- Optional organization license policy specifying approved permissive licenses and copyleft restrictions.

## Abstract Capability Contract

- `list_workspace`: locate package manifests, lockfiles, and nested workspace packages while skipping vendor and build directories.
- `read_target`: inspect manifest dependencies, lifecycle scripts, direct URL sources, and declared license metadata.
- `run_verifier`: execute `scripts/audit_dependency_risk.py` in `--dry-run` or strict mode to collect deterministic findings.
- `search_corpus`: check whether duplicated packages or risky install scripts are referenced by build configs or workspace scripts.
- `propose_diff`: emit minimal version pins, commit SHA anchors, lockfile regeneration steps, or license updates without auto-installing untrusted packages.
- `verify_state`: confirm raw verifier JSON output, severity counts, and manifest edits on disk before approving release.
- `emit_report`: output a prioritized risk verdict (`APPROVED`, `CHANGES-REQUIRED`, `BLOCKED`) with actionable remediation steps.

## Execution Protocol

1. Load `references/dependency-risk-matrix.md` for version pinning tiers, lockfile presence rules, lifecycle-script supply-chain risks, direct URL anchoring rules, and license compatibility categories.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_dependency_risk.py <target-path> --dry-run --format json`
   - Use `--format text` when a concise human-readable terminal summary is requested.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-merge checks, re-run without `--dry-run`: `python scripts/audit_dependency_risk.py <target-path> --format json`.
3. Inspect pinning and reproducible-build integrity via `read_target`:
   - Flag wildcard (`*`, `x`) and floating tag (`latest`, `next`) versions as `CRITICAL`.
   - Flag direct VCS or tarball URLs (`git+`, `http://`, `https://`, `github:`) lacking a full 40-character commit SHA as `CRITICAL`.
   - Flag loose Python specifiers (`>=`, `~=`, bare package names without `==`) and missing lockfiles alongside `package.json` as `MODERATE`.
4. Review supply-chain lifecycle scripts and conflicts:
   - Flag `preinstall`, `install`, `postinstall`, and `prepare` scripts invoking shell downloaders (`curl`, `wget`), shell interpreters (`bash`, `sh`, `powershell`), or dynamic evaluation (`eval`) as `CRITICAL`.
   - Flag duplicate package declarations with conflicting version specifiers across dependency sections or manifest files as `MODERATE`.
5. Check license compliance:
   - Flag strong or weak copyleft licenses (`GPL`, `AGPL`, `LGPL`) as `MODERATE` pending legal or distribution review.
   - Flag missing or `UNLICENSED` manifest license fields as `INFO` so internal vs. distributable status is explicit.
6. Confirm remediation plan via `propose_diff` using minimal pinned updates, never executing untrusted lifecycle scripts during inspection.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt merge/release approval instead of guessing when:

1. **Missing or ambiguous target**: No repository path, manifest file, or pasted manifest content is provided, or the target path does not exist.
2. **Risky lifecycle install script**: A `preinstall`, `install`, or `postinstall` script executes remote downloads, shells, or dynamic evaluation. Never instruct running package installation without disabling scripts or obtaining explicit security sign-off.
3. **Unpinned mutable external URL**: A manifest pulls directly from a mutable branch, tag, or tarball URL without an immutable commit SHA or verified integrity hash.
4. **Copyleft license in proprietary or unknown distribution**: A `GPL` or `AGPL` dependency or manifest license appears without documented distribution model or legal approval.
5. **Post-compaction or multi-manifest drift**: After session compaction or when reconciling monorepo conflicts, stop before proposing version pins until active manifests and lockfiles are re-read from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/dependency-risk-matrix.md` manually against the supplied manifests and lockfile list, print `python scripts/audit_dependency_risk.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or truncated monorepo:** Audit one manifest file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR|INFO> | CODE: <id> | FILE: <relpath> | DEP: <name> | ACTION: <minimal fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted multi-manifest review, re-anchor via `read_target` on the target manifest files, lockfile inventory, and latest verifier JSON output on disk before issuing pinning or approval recommendations.

## Output Contract

```markdown
## Dependency Risk Review - <target>

### Verdict & Summary
- Verdict: `APPROVED` | `CHANGES-REQUIRED` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `manifests=<n> | critical=<n> | moderate=<n> | info=<n>`

### Findings
| Severity | Code | Manifest | Dependency / Field | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Supply-chain blockers**: remove or verify risky lifecycle scripts and pin mutable URLs to full commit SHAs.
2. **Reproducibility**: replace floating specs with exact pins and generate/commit the missing lockfile.
3. **Conflicts & compliance**: reconcile duplicate version ranges and confirm license compatibility.

### Escalations & Gaps
- Any `[ESCALATE]` items, skipped manifests, or external compliance approvals required.
```

## Gotchas

- Passing `package.json` without checking for a sibling lockfile misses transitive version drift even when direct ranges look narrow.
- Running a package install to inspect a suspicious package triggers `preinstall` and `postinstall` code immediately; review manifests statically first.
- Case and separator differences (`my_pkg` vs `my-pkg`) hide duplicate Python dependencies if names are not normalized before comparison.
- A copyleft license in a dev-only or internal tool carries different obligations than one shipped to customers; escalate with distribution context rather than ignoring it.
