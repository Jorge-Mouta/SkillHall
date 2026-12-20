---
name: static-site-auditor
description: Audit static web frontends, client-side renderers, and package installers for XSS and unsafe HTML injection sinks, unpinned external CDN supply-chain dependencies, root-absolute path leaks, archive Zip Slip traversal, UTF-8 BOM corruption, and missing dual-hash SHA-256 verification. Use when hardening static site generators, client scripts, or download installers before publishing. Do not use for visual UI styling, network penetration testing, or prose editing.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "security,xss,supply-chain,subpath,zip-slip,sha256,utf8"
  status: "VERIFIED"
---

# static-site-auditor

Audit static web frontends, client renderers, build scripts, and package
installers for client-side injection, supply-chain drift, archive traversal,
encoding corruption, and integrity gaps. Report exact `file:line` evidence and
minimal remediations without executing untrusted payloads.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Target static site files, client scripts, generator code, or installer scripts.
- External dependency policy (pinned versions + integrity hashes vs self-hosted).
- Expected hosting path assumptions (subpath-safe relative paths) and archive rules.
- Optional manifest or release checksum files used for dual-hash SHA-256 verification.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate HTML, JS, CSS, build, installer, and manifest files in scope.
- `read_target`: inspect sinks, extraction loops, URL builders, and hash checks with line numbers.
- `search_corpus`: locate HTML injection sinks, remote CDN URLs, leading-slash paths, and extract calls.
- `check_ref`: cross-check declared checksums, pins, and archive paths against safety invariants.
- `propose_diff`: draft minimal hardening patches using safe DOM APIs and containment checks.
- `run_verifier`: execute static security, encoding, and integrity checks and capture raw output.
- `verify_state`: assert zero unresolved blockers, no BOM bytes, and valid dual-hash checks.
- `emit_report`: deliver the structured static security audit report.

Degraded fallback: if automated scanners cannot execute, perform static source
inspection only, label checks `[STATIC-ONLY]`, and print exact verification
commands for local execution.

## Execution Protocol

1. Map frontend assets, generators, and installer scripts via `list_workspace`;
   search for high-risk sinks (`innerHTML`, `outerHTML`, `document.write`,
   `insertAdjacentHTML`, inline event handlers, `eval`, unsafe URL schemes) via
   `search_corpus`.
2. Verify every dynamic value entering DOM or template output is either rendered
   through safe text APIs (`textContent`, attribute allowlists) or strictly
   escaped, and reject `javascript:` or `data:` URLs in href/src sinks.
3. Inspect external scripts, stylesheets, fonts, and installer fetches for
   unpinned floating versions (`@latest`, unversioned URLs) or missing
   subresource integrity hashes and supply-chain provenance.
4. Scan emitted HTML, JS, CSS, and JSON references for root-absolute path leaks
   (`/assets/...`, `/api/...`) that break under subpath hosting or misroute
   relative integrity lookups.
5. Audit archive extraction code (zip, tar, bundle installers) for Zip Slip path
   traversal: require resolved destination containment checks, reject `..`,
   absolute paths, symlinks escaping root, and overwrite outside target directory.
6. Check text source and generated files for UTF-8 BOM (`EF BB BF`) corruption
   and mixed encoding that can break JSON parsers, shell scripts, or hash parity.
7. Verify dual-hash SHA-256 checks: confirm installer/downloader compares both
   the outer archive digest and expected manifest/inner-file digests using
   lowercase hex SHA-256 before extraction or execution.

## STOP and Escalation Rules

- `STOP` if untrusted input flows directly into an unsafe HTML/script sink
  without strict escaping or safe text-node rendering.
- `STOP` if an archive extractor permits `..`, absolute entry paths, or
  symlink targets to escape the destination root (Zip Slip).
- `STOP` if an installer extracts or executes downloaded artifacts without
  verifying dual-hash SHA-256 integrity (archive and manifest/file digests).
- `STOP` if external CDN scripts load unpinned versions or lack integrity hashes
  without an explicit approved exception.
- `ESCALATE` if remediation requires rotating compromised release keys or
  changing downstream trust boundaries outside owned files.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Static site security audit

### Scope and threat checks
- Files inspected, check categories covered, execution mode

### Findings
| ID | Severity | Category | File:Line | Evidence | Minimal remediation |
|---|---|---|---|---|---|

### Integrity and encoding summary
- XSS sinks / CDN pinning / Subpath leaks / Zip Slip / UTF-8 BOM / Dual-hash SHA-256

### Verification evidence
- Automated check command and raw result, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If runtime scanners or byte-level tools are unavailable, inspect source files
  directly and label unexecuted checks `[STATIC-ONLY]`.
- If an external CDN resource or archive cannot be fetched to compute its digest,
  mark the hash `[UNVERIFIED-EXTERNAL]` rather than fabricating a checksum.
- If compact table rendering fails on a small tier, emit tagged lines:
  `FINDING: <id> | SEV: <sev> | CAT: <category> | LOC: <file:line> | FIX: <remediation>`

## Promotion Gate

`[UNVALIDATED-DRAFT]` may not be removed until all of the following hold:

- static lint passes with 0 blockers
- trigger suite meets Gate 2 cardinality and 0.90 validation thresholds
- at least 3 repeat runs pass on deterministic graders
- at least 2 held-out fixtures and 1 regression fixture pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/unsafe-html-sink.md`
- `fixtures/zip-slip-installer.md`
- `fixtures/unpinned-cdn-bom.md`
- `fixtures/expected.json`
