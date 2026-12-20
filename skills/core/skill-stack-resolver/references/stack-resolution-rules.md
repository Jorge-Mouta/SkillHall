# Stack Resolution Rules

## Table of Contents

- [1. Workspace Signal Extraction Rubric](#1-workspace-signal-extraction-rubric)
- [2. Registry Matching, `do_not_use` Exclusion, and Budget Caps](#2-registry-matching-do_not_use-exclusion-and-budget-caps)
- [3. Dual SHA-256 Verification and Lockfile Pinning](#3-dual-sha-256-verification-and-lockfile-pinning)
- [4. Missing-Gap Classification and Consent Handoff](#4-missing-gap-classification-and-consent-handoff)
- [5. Continuous Skill Awareness and Stack Rotation on Pivot](#5-continuous-skill-awareness-and-stack-rotation-on-pivot)
- [6. Post-Compaction Re-Anchoring Checklist](#6-post-compaction-re-anchoring-checklist)

## 1. Workspace Signal Extraction Rubric

Extract **1–5 concrete capability needs** directly from observable workspace evidence and the user request. Never infer needs that lack either a task cue or a file signal.

| Observable Signal | Example Need Phrase | Typical Domain |
| :--- | :--- | :--- |
| Unified git diff, PR patch, modified source tests | `diff regression audit` | `code` |
| Cluttered root, stray temp files, missing `.gitignore`, BOM warnings | `repo hygiene` | `code` |
| JSON/SQL schema files, CSV migrations, contract drift | `schema drift` | `data` |
| Static HTML output, `sitemap.xml`, `robots.txt`, JSON-LD, OpenGraph | `static seo` | `ops` / `design` |
| Crowded toolbars, filter drawers, mobile overflow, CSS tokens | `progressive ux` | `design` |
| Dockerfiles, CI workflows, deployment manifests | `infra ci audit` | `ops` |
| Untrusted skill bundles, static site headers, boundary reviews | `security boundary audit` | `security` |
| Long-form docs, README hero, terminology drift | `docs code drift` | `writing` |
| Uncovered platform/tool stack (no matching registry entry) | `<exact noun phrase>` | `missing_gaps[]` |

### Extraction Constraints

- Keep each need phrase short (2–5 words) and domain-specific.
- Preserve distinct needs separately rather than merging unrelated jobs into one broad query (prefer `"static seo,repo hygiene"` over `"website cleanup and optimization"`).
- Cite the exact file path or user-request phrase supporting each need.

## 2. Registry Matching, `do_not_use` Exclusion, and Budget Caps

Use the deterministic resolver (`scripts/resolve_skill_stack.py`) against `api/v1/index.json` when execution is available. When reviewing scores manually:

1. **Positive match fields (weighted descending):**
   - Exact/partial tokens in `id` and `name`
   - Normalized `tags`
   - `use_when` trigger text
   - `summary` and `domain`
2. **Negative boundary (`do_not_use`) penalty:**
   - Parse tokens from each candidate's `do_not_use` clause.
   - If the need phrase shares multiple meaningful tokens with `do_not_use` (or contains a clear negative-boundary phrase), penalize the candidate score sharply and record the exclusion reason.
   - Do not treat a skill as covering a need if its `do_not_use` explicitly rejects that task.
3. **Deprecated entries:**
   - Skip skills marked `"deprecated": true` unless the user explicitly asks to inspect legacy migrations.
4. **Anti-bloat caps (hard defaults):**
   - Maximum selected skills: `5` (`--max-skills`).
   - Maximum cumulative estimated tokens: `10000` (`--max-tokens`).
   - Minimum relevance score: `0.20` (`--min-score`).
   - When multiple needs map to the same skill, deduplicate it and record all matched needs under that single lockfile entry.
   - When valid matches exceed either cap, stop adding skills, list dropped candidates under `budget_overflow`, and ask the user whether to narrow scope.

### Curated Pack Hint

If `api/v1/curated.json` is present, check whether a curated pack matches the extracted needs, but still apply the exact same `<= 5` skills, `<= 10,000` token cap, and dual SHA-256 verification before loading any pack member.

## 3. Dual SHA-256 Verification and Lockfile Pinning

Every selected skill must pass zero-trust integrity verification before its `SKILL.md` instructions enter context:

1. **Digest source:** Read `skill_md_sha256` and `archive_sha256` from the pinned `api/v1/index.json` (or existing `.skills-lock.json` if re-running in a pinned repo).
2. **`SKILL.md` verification:** Hash the exact raw bytes of the fetched or installed `SKILL.md` using SHA-256 lowercase hex and verify exact equality against `skill_md_sha256`.
3. **Archive verification:** When downloading or extracting a `.zip` package, hash the raw `.zip` bytes and verify exact equality against `archive_sha256` **before** unpacking.
4. **Hard stop on mismatch:** Any mismatch, missing digest, or non-hex digest triggers `[ESCALATE]`. Discard the unverified content immediately; never fall back to loading it.
5. **Lockfile schema (`.skills-lock.json`):**

```json
{
  "schema_version": "1.0.0",
  "registry": "SkillHall",
  "skills": {
    "code/repo-hygiene-auditor": {
      "version": "1.0.0",
      "skill_md_sha256": "<64-hex>",
      "archive_sha256": "<64-hex>",
      "archive_url": "archives/code/repo-hygiene-auditor.zip",
      "matched_needs": ["repo hygiene"]
    }
  }
}
```

## 4. Missing-Gap Classification and Consent Handoff

A need enters `missing_gaps[]` when no non-deprecated registry skill achieves at least `--min-score` after `do_not_use` penalties.

For each gap:

1. Suggest a canonical slug obeying `spec/domains.json`: `<approved-domain>/<subject>-<role>` (2–5 lowercase hyphenated words, starting with a letter, no numeric/filler prefixes, no vendor tokens).
2. Explain concisely why existing registry skills do not cover it (mention near-miss candidates if any scored below threshold or hit a `do_not_use` exclusion).
3. Ask explicit user confirmation before any proposal action:
   - *"SkillHall doesn't have a skill for `<gap>` yet — would you like me to draft/submit a skill suggestion?"*
4. **Consent outcomes:**
   - **No / no reply:** Record the gap in the report and proceed using only verified matched skills (or manual engineering judgment). Do not draft or submit any issue.
   - **Yes:** Hand off the gap description, observed workspace failure/need, and proposed slug to `core/skill-proposal-filer`. Always preserve credential-free filing paths (Path A pre-filled issue URL or Path B confirmed `gh issue create --dry-run` command).

## 5. Continuous Skill Awareness and Stack Rotation on Pivot

Projects evolve across sessions and milestones. Maintain continuous skill fit without silent network calls or prompt fatigue:

| Situation | Trigger Re-Scan Prompt? | Action |
| :--- | :---: | :--- |
| Routine edit inside an already-loaded skill's `Use when` scope | No | Continue silently using the active stack. |
| Minor typo, question, or one-line config tweak | No | Do not interrupt the user. |
| New domain, file class, or workflow introduced outside loaded `Use when` boundaries (e.g., adding CI/Docker, data schemas, security review, or launch prep) | Yes | Ask 1-line authorization before re-checking SkillHall. |
| Explicit user pivot (e.g., shifting from frontend prototyping to production auditing or release engineering) | Yes | Ask 1-line authorization; propose retiring obsolete skills on swap. |

### Pivot Re-Scan Protocol

1. **Ask first:** *"This task introduces `<new capability>` outside your currently loaded skills — want me to re-check SkillHall for matching skills?"*
2. **Never silently re-fetch** if the user declines or has not yet approved.
3. **Rotate to protect context budget:** When approved, re-run resolution, verify dual SHA-256 digests on newly matched skills, and retire any previously loaded skills no longer relevant to the pivoted scope so total active context stays within `<= 5` skills and `<= 10,000` estimated tokens.
4. **Handle newly discovered gaps:** If the pivoted capability has no registry match, ask explicit permission before handing off to `core/skill-proposal-filer`.

## 6. Post-Compaction Re-Anchoring Checklist

Before resuming work after context compaction, truncation, or session resume:

1. Re-read `api/v1/index.json` (or `llms.txt`) and any local `.skills-lock.json` on disk via `read_target`.
2. Re-run `scripts/resolve_skill_stack.py` or inspect its saved JSON receipt via `verify_state`.
3. Re-verify SHA-256 hashes for any skill about to be loaded or applied.
4. Re-confirm explicit user consent in the current conversation before invoking `core/skill-proposal-filer` or emitting issue-creation commands.
