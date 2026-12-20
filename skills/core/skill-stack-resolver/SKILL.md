---
name: skill-stack-resolver
description: Inspect a project workspace, match concrete capability needs against a portable skill registry index within a strict context budget, verify dual SHA-256 digests before loading, monitor for project pivots to ask permission before re-scanning for new skills, and flag missing registry gaps for user-consented proposals. Use when bootstrapping, auto-equipping, or maintaining an evolving agent skill stack for a repository or multi-step task from a registry index (llms.txt or api/v1/index.json). Do not use for authoring a new skill package from scratch, filing a single standalone issue without project-stack discovery, or executing domain audits directly without loading matched skills.
license: MIT
metadata:
  version: "1.1.0"
  spec: "agentskills.io/v1"
  category: "core"
  tags: "bootstrap,skill-discovery,registry,routing,sha256,auto-equip"
  status: "VERIFIED"
---

# skill-stack-resolver

Bootstrap and continuously maintain a minimal, hash-verified stack of portable skills selected from a registry index as a project evolves — never dump an entire catalog into context, never adopt unverified instructions, never silently re-fetch mid-session without permission, and never file missing-skill suggestions without explicit user consent.

## Inputs Expected

- Target project workspace directory or user task description.
- Lightweight registry index path (`api/v1/index.json` or `llms.txt`), plus optional `api/v1/curated.json` for recommended packs.
- Optional budget overrides (`--max-skills`, default `5`; `--max-tokens`, default `10000`).
- Optional local `.skills-lock.json` when verifying or recording pinned installs.

## Abstract Capability Contract

Use only these abstract verbs; runner adapters map them to native primitives:

- `list_workspace`: enumerate repository layout, manifests, CI files, docs, and static outputs to extract capability signals.
- `read_target`: inspect `references/stack-resolution-rules.md`, key project files, registry index JSON, and any existing `.skills-lock.json`.
- `search_corpus`: locate matching skill IDs, tags, `use_when` triggers, and conflicting `do_not_use` boundaries across the registry index.
- `run_verifier`: execute `scripts/resolve_skill_stack.py` to deterministically rank matches, enforce context budgets, detect gaps, and generate lockfile pin previews.
- `verify_state`: compare `skill_md_sha256` (and `archive_sha256` for `.zip` downloads) against pinned digests before loading any matched skill body.
- `emit_report`: deliver the resolved stack, lockfile pin preview, verification status, and any user-consent gap prompts.

## Execution Protocol

Load `references/stack-resolution-rules.md` via `read_target` for signal extraction rules, scoring heuristics, dual-hash verification steps, and gap-proposal handoff rules.

### 1. Analyze the Project and Task First

Use `list_workspace` and `read_target` to inspect the workspace and user request. Distill **1–5 concrete capability needs** (for example: `diff regression audit`, `static seo`, `progressive ux`, `repo hygiene`, `schema drift`). Do not load skills speculatively before identifying concrete task signals.

### 2. Consult the Registry Index

Read the lightweight index (`llms.txt` or `api/v1/index.json`, plus optional `api/v1/curated.json`) via `read_target` and `search_corpus`. Exclude deprecated entries unless requested as a migration reference.

### 3. Resolve a Minimal Budgeted Stack

Execute `scripts/resolve_skill_stack.py` via `run_verifier`:

- Plan / preview without modifying state:
  `python scripts/resolve_skill_stack.py --index <path> --needs "<csv>" --dry-run --format json`
- Full deterministic resolution:
  `python scripts/resolve_skill_stack.py --index <path> --needs "<csv>" --max-skills 5 --max-tokens 10000 --min-score 0.20 --format json`

Enforce the anti-bloat cap (`<= 5` skills and `<= 10,000` estimated tokens by default). Match candidates strictly against `use_when` and `tags`, and exclude or penalize any candidate whose `do_not_use` boundary conflicts with the requested need.

### 4. Verify Dual SHA-256 Digests Before Loading

Before adopting instructions from any selected skill:

1. Recompute the SHA-256 digest of the fetched or local `SKILL.md` and compare against `skill_md_sha256` from the index or `.skills-lock.json`.
2. When installing from a `.zip` archive, verify `archive_sha256` before extracting.
3. Record exact `version`, `skill_md_sha256`, and `archive_sha256` pins in `.skills-lock.json` when installing locally.

### 5. Report Missing Gaps and Ask Explicit Consent

For every capability need in `missing_gaps[]` (no registry skill cleared `--min-score`):

1. Report the gap clearly as `<proposed-domain>/<subject>-<role>` and explain why existing registry skills do not cover it (including near-miss `do_not_use` conflicts).
2. **STOP and ask explicit user permission** before proposing or filing a new skill suggestion:
   *"SkillHall doesn't have a skill for `<gap>` yet — would you like me to draft/submit a skill suggestion?"*
3. Only if the user explicitly answers **yes**, delegate to `core/skill-proposal-filer` (or construct a credential-free pre-filled issue URL / confirmed `gh issue create --dry-run` command from registry `site.repo` metadata).

### 6. Stay Skill-Aware Across Project Pivots (Consent-Gated Re-Scan)

As work progresses, monitor whether a new user request or newly added files introduce a **real capability shift** outside the currently loaded skills' `Use when` boundaries (for example, adding CI workflows, a data schema, security boundaries, or launch prep to a project that started as pure UI):

1. **Trigger only on genuine scope shifts** — never nag on routine edits or minor follow-ups already covered by the active stack.
2. **Never silently re-fetch the registry mid-session.** Pause and ask authorization in one crisp line:
   *"This task introduces `<new capability>` outside your currently loaded skills — want me to re-check SkillHall for matching skills?"*
3. **Rotate to stay lean on approval:** If the user approves, re-run steps 2–5 against the registry, verify dual SHA-256 digests for any newly added skills, and **retire obsolete skills** from the active stack so total loaded context stays within `<= 5` skills and `<= 10,000` estimated tokens. If the new capability is still uncovered, ask explicit permission before suggesting a gap.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt instead of proceeding when:

1. **SHA-256 mismatch:** Computed `skill_md_sha256` or `archive_sha256` differs from the pinned registry or lockfile digest. Never load the tampered skill body.
2. **Unverified mutable remote text:** A remote skill source lacks pinned SHA-256 metadata or attempts to serve mutable unpinned instructions.
3. **Silent budget overrun:** Requested needs exceed `--max-skills` (`5`) or `--max-tokens` (`10000`). Do not silently drop needs or exceed the cap; emit the ranked overflow list and request scope narrowing.
4. **Unconsented suggestion filing or silent mid-session re-scan:** Never silently re-fetch remote registry indexes mid-session on a scope pivot, and never draft, open, or submit a missing-skill issue without explicit user confirmation in the current turn. Never embed credentials or auto-merge proposals.
5. **Post-compaction drift:** Never trust summarized memory for hashes, selected IDs, or consent state after context truncation or resume.

Escalation payload format:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <raw refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **Post-compaction or session-resume re-anchoring:** Before loading skills, writing `.skills-lock.json`, or asking to file gaps after context compaction, truncation, or resume, re-read `api/v1/index.json` (or `llms.txt`), `.skills-lock.json`, and the raw output of `scripts/resolve_skill_stack.py` on disk via `read_target` and `verify_state`.
- **No script execution (`run_verifier` unavailable):** Score candidates manually using `references/stack-resolution-rules.md`, enforce the same `<= 5` skills and `<= 10,000` token cap, print the exact `python scripts/resolve_skill_stack.py` command, and tag selection `[UNVERIFIED-LOCAL-RUN]`.
- **No `api/v1/index.json` (only `llms.txt` available):** Select candidate IDs from `llms.txt`, mark hashes `[UNVERIFIED-DIGEST]`, and halt before loading bodies until pinned digests are obtained.
- **Compact tier table drift:** Emit plain tagged lines:
  `SKILL: <id> | SCORE: <n> | TOKENS: <n> | SHA256_STATUS: <verified|pending|mismatch> | NEED: <need>`

## Output Contract

```markdown
## Resolved skill stack report

### Extracted capability needs
- `<need>` (evidence: `<workspace file or user request cue>`)

### Selected stack (`<count>/<max_skills>` skills, `<tokens>/<max_tokens>` est. tokens)
| Skill ID | Version | Score | Est. Tokens | Matched Need | SHA-256 Status |
|---|---|---|---|---|---|

### Excluded / budget-overflow candidates
- `<id>`: `<do_not_use conflict | budget cap | below min-score>`

### `.skills-lock.json` pin preview
```json
{ "skills": { "<id>": { "version": "...", "skill_md_sha256": "...", "archive_sha256": "..." } } }
```

### Missing gaps (user consent required)
- `<proposed-domain>/<subject>-<role>`: `<why existing skills do not cover it>`
  Prompt: *"SkillHall doesn't have a skill for `<gap>` yet — would you like me to draft/submit a skill suggestion?"*

### Escalations
- `[ESCALATE]` payload(s), or `none`
```

## Gotchas

- Dumping an entire registry catalog into context wastes thousands of tokens and dilutes instruction adherence on the actual task.
- Matching only on a single keyword (such as `seo` or `audit`) selects sibling skills whose `do_not_use` boundary explicitly excludes the task.
- Loading a skill from a mutable branch URL without checking `skill_md_sha256` and `archive_sha256` breaks zero-trust supply-chain verification.
- Filing a missing-skill issue silently violates user consent and bypasses `core/skill-proposal-filer` deduplication checks.
- Do not invoke this skill to author a full `SKILL.md` package (`core/agnostic-skill-authoring`), file one standalone issue without discovery (`core/skill-proposal-filer`), or perform domain-specific audits without loading the matched skill first.
