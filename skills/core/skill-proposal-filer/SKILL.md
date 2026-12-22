---
name: skill-proposal-filer
description: Deduplicate, validate, and file structured skill proposals as pre-filled issue URLs or confirmed issue-creation commands. Use when proposing a new portable skill after an observed failure trace or checking whether a requested capability already exists in the catalog or backlog. Do not use for authoring a full SKILL.md package, auto-merging untrusted proposals, or filing mechanical script requests.
license: MIT
metadata:
  version: "1.1.0"
  spec: "agentskills.io/v1"
  category: "core"
  tags: "proposal,intake,deduplication,governance,issues"
  status: "VERIFIED"
---

# skill-proposal-filer

Deduplicate, validate, and package new portable skill proposals for maintainer
intake without embedding credentials or auto-merging untrusted submissions.

## Inputs Expected

- Observed failure trace or gap showing where a base workflow falls short.
- Proposed canonical ID (`<domain>/<subject>-<role>`), `job_id`, and scope boundaries (`Use when` / `Do not use for`).
- Catalog/backlog files: `api/v1/index.json`, `api/v1/curated.json`, `spec/backlog.json`, and `spec/domains.json`.
- Target repository slug from catalog `site.repo` metadata (if present).

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: inspect `references/proposal-rubric.md`, catalog JSON, backlog, domain policy, and draft inputs on disk.
- `search_corpus`: locate matching skill IDs, `job_id`s, tags, or overlapping backlog entries before drafting.
- `verify_state`: assert slug grammar, approved domain, required fields, URL encoding, and zero credentials or auto-merge requests.
- `emit_report`: deliver the structured intake report containing both filing paths and any `[ESCALATE]` findings.

Degraded fallback: if catalog or backlog files are inaccessible, mark duplicate checks `[UNVERIFIED-CATALOG-SCAN]` and emit the manual verification checklist before offering filing links.

## Execution Protocol

1. Load `references/proposal-rubric.md` via `read_target`, then inspect `api/v1/index.json`, `api/v1/curated.json`, and `spec/backlog.json` via `read_target` and `search_corpus` to check existing skills, matching `job_id`s, or planned backlog items before drafting.
2. Validate the proposed canonical ID against `spec/domains.json`: `<domain>/<subject>-<role>`, 2-5 lowercase hyphenated words starting with a letter, approved domain, no numeric/filler prefixes, and no vendor, model, or harness tokens.
3. Run the deterministic-substitute test from `references/proposal-rubric.md`: if the task is purely mechanical (formatting, regex or BOM cleanup, schema parsing, hashing, or arithmetic), reject a prose skill proposal and recommend a standalone script instead.
4. Require an observed failure trace, explicit `Use when` and `Do not use for` boundaries. Optional package notes can propose fixtures, references, verifiers and empirical matrix scenarios.
5. Generate both credential-free filing paths (never embed credentials, store personal access tokens, or auto-merge):
   - **Path A (Default — Pre-filled Issue URL):** URL-encoded `https://github.com/<owner>/<repo>/issues/new?template=skill-proposal.yml&labels=skill-proposal&...` from catalog `site.repo` metadata (or `<owner>/<repo>` if absent) for sandboxed, web, or unauthenticated agents.
   - **Path B (Authenticated CLI Command):** `gh issue create --repo <owner>/<repo> --label skill-proposal ...` with `--dry-run` preview option and explicit user confirmation required before live submission.
6. Record the governance quarantine notice: every filed proposal stays under `skill-proposal` for human maintainer review and passing static contract checks before publication. Extended multi-harness promotion is optional.

## STOP and Escalation Rules

- `STOP` if a duplicate active skill, matching `job_id`, or planned backlog item covers the capability without justified overlap.
- `STOP` if a deterministic substitute exists (formatting, regex/BOM cleanup, schema parsing, hashing, or arithmetic); recommend a standalone script instead.
- `STOP` if the proposed slug or domain violates `spec/domains.json`.
- `STOP` if the observed failure trace or `Use when` / `Do not use for` boundaries are missing.
- `STOP` if asked to embed credentials, store personal access tokens, submit unconfirmed live issues, or auto-merge untrusted proposals.
- Escalation payload format:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Output Contract

```markdown
## Skill proposal intake report

### Duplicate check
| Source | Checked ID / job_id | Status | Match details |
|---|---|---|---|

### Validated proposal fields
- `proposed_id`: ...
- `job_id`: ...
- `failure_trace`: ...
- `use_when`: ...
- `do_not_use`: ...
- `package_notes`: ...

### Filing paths (credential-free)
- **Path A (Default — Pre-filled Issue URL):** `https://github.com/<owner>/<repo>/issues/new?template=skill-proposal.yml&labels=skill-proposal&...`
- **Path B (Authenticated CLI — confirm before running):** `gh issue create --repo <owner>/<repo> --label skill-proposal ...` (preview with `--dry-run` first)

### Governance note
- Quarantined under `skill-proposal` for human maintainer review and static contract checks before publication. Extended multi-harness promotion is optional and separate. No credentials embedded; no auto-merge.

### Escalations
- `[ESCALATE]` payload(s), or `none`
```

## Degraded-Mode Fallbacks

- **Post-compaction or session-resume re-anchoring:** Before claiming zero
  duplicates or emitting filing links after context compaction, truncation, or
  resume, re-inspect `api/v1/index.json`, `api/v1/curated.json`,
  `spec/backlog.json`, and `spec/domains.json` directly on disk via
  `read_target` and `verify_state` rather than relying on summarized history.
- **Catalog or backlog unavailable:** Tag duplicate checks
  `[UNVERIFIED-CATALOG-SCAN]` and list the exact files that must be checked
  before filing.
- **Missing `site.repo` metadata:** Use `<owner>/<repo>` explicitly in both
  Path A and Path B and mark repository target confirmation required.
- **Table rendering drift on compact tiers:** Emit plain tagged lines:
  `CHECK: <source> | KEY: <id-or-job> | STATUS: <clear|duplicate|unverified> | DETAIL: <note>`

## Publication and empirical promotion

Publication requires human maintainer review and passing static contract checks; proposals remain quarantined until that review. Extended multi-harness promotion (`VERIFIED_2X2`) is optional. Do not claim empirical verification without an actual receipt.

Publication criteria:

- static lint passes with 0 blockers and 0 warnings
- trigger suite meets Gate 2 cardinality, split isolation and declared precision/recall thresholds
- eval fixtures include capability, regression and held-out examples with passing oracle assertions
- applicable deterministic verifier fixture checks pass
- zero `[BLOCKER-STATIC]`, `[BLOCKER-PORTABILITY]`, `[BLOCKER-SECURITY]`, or
  `[BLOCKER-DRIFT]` findings

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/duplicate-job-proposal.md`
- `fixtures/mechanical-script-proposal.md`
- `fixtures/invalid-slug-and-creds.md`
- `fixtures/expected.json`
