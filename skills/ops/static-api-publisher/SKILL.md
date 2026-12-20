---
name: static-api-publisher
description: Build and deterministically verify pre-baked static JSON APIs under api/v1/, plain-text agent discovery indexes such as llms.txt, subpath-safe relative URLs, and cryptographic SHA-256 integrity manifests for zero-backend static hosting. Use when packaging static catalogs, documentation sites, or immutable registries for automated consumers without a live server. Do not use for dynamic database APIs, frontend CSS styling, or prose copyediting.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "static-api,llms-txt,manifest,sha256,subpath,zero-backend"
  status: "VERIFIED"
---

# static-api-publisher

Build and verify deterministic, zero-backend static API surfaces (`api/v1/`),
plain-text discovery indexes (`llms.txt`), subpath-safe relative URLs, and
SHA-256 integrity manifests. Keep output reproducible across repeated builds
under arbitrary hosting subpaths.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- Canonical source records or catalog metadata and the target output directory.
- Required endpoint schema version (default: `api/v1/`) and discovery outputs (`llms.txt`, manifest).
- Hosting mode or subpath test prefix (for example `/repo-subpath/` vs root `/`).
- Deterministic build and verification commands available in the workspace.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `list_workspace`: enumerate source records, build scripts, and emitted static artifacts.
- `read_target`: inspect generator logic, JSON schemas, `llms.txt`, and manifest entries.
- `search_corpus`: locate root-absolute URLs, unstable timestamps, or hard-coded host prefixes.
- `check_ref`: verify every emitted link and JSON reference resolves to a real output file.
- `propose_diff`: propose minimal fixes for subpath leaks, schema drift, or non-determinism.
- `write_artifact`: emit deterministic `api/v1/` JSON payloads, `llms.txt`, and SHA-256 manifests.
- `run_verifier`: execute static build and verification checks with raw exit status and logs.
- `verify_state`: confirm hash parity, sorted output order, valid JSON, and subpath resolution.
- `emit_report`: deliver the structured publication verification report.

Degraded fallback: if a build runner cannot execute in the current session,
perform static contract and hash-format checks, label results `[STATIC-ONLY]`,
and print exact build and verification commands.

## Execution Protocol

1. Inventory source records, output directory, and existing generator scripts via
   `list_workspace` before emitting or mutating artifacts.
2. Enforce deterministic serialization: sort record keys and list ordering,
   normalize line endings to LF without UTF-8 BOM, and exclude wall-clock
   timestamps or host-specific paths from hashed payloads.
3. Generate versioned `api/v1/` JSON endpoints with stable schema fields,
   compact index summaries, and explicit per-item paths.
4. Generate `llms.txt` as clean plain text with concise section headers, stable
   ordering, one-line descriptions, and relative links resolving within the
   published output tree.
5. Rewrite or assert all internal URLs and API references use subpath-safe
   relative paths (no leading `/` root-absolute links or hard-coded origins) so
   the bundle works identically at `/` and `/subpath/`.
6. Compute lowercase hex SHA-256 digests over exact emitted bytes (never
   re-serialized text) and record size plus digest in the integrity manifest.
7. Run `run_verifier` and `verify_state` to confirm valid JSON, zero broken
   relative references, matching SHA-256 digests, and identical hashes across
   a second clean build when supported.

## STOP and Escalation Rules

- `STOP` if source records contain conflicting duplicate IDs or fail schema validation.
- `STOP` if any emitted `api/v1/` payload or `llms.txt` entry uses root-absolute
  paths that break under subpath hosting without an explicit root-only mandate.
- `STOP` if a manifest digest mismatches the exact bytes of its referenced file
  or if a referenced artifact is missing from the output directory.
- `STOP` if non-deterministic fields (timestamps, random IDs, host paths) leak
  into versioned payloads or integrity manifests.
- `ESCALATE` if breaking changes to an existing `api/v1/` contract are required
  without versioning approval (`api/v2/`).
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Static API publication report

### Output surface and determinism
- Output directory, schema version, encoding (UTF-8 no BOM, LF), determinism status

### Artifact checks
| Artifact | Status | Relative URLs | Integrity / Schema | Evidence |
|---|---|---|---|---|

### Verification evidence
- Build/verify command and raw result, or `[STATIC-ONLY]`

### Escalations and risks
- `[ESCALATE]` or `[UNCERTAIN]` items, or `none`

### Next step
- one concrete action
```

## Degraded-Mode Fallbacks

- If clean rebuild comparison is unavailable, check code for unstable fields
  and mark determinism `[SINGLE-PASS-ONLY]`.
- If cryptographic hashing tools are unavailable in the session, emit exact
  manifest verification commands and mark status `[UNVERIFIED-HASHES]`.
- If compact table output fails on a small tier, emit tagged lines:
  `ARTIFACT: <path> | STATUS: <state> | URLS: <state> | HASH: <state> | EVIDENCE: <ref>`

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
- `fixtures/root-absolute-urls.md`
- `fixtures/manifest-hash-mismatch.md`
- `fixtures/missing-llms-index.md`
- `fixtures/expected.json`
