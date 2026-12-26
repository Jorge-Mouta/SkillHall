# Context and State Contracts (Quality-First v2.4)

Define explicit boundaries between runtime context management, skill-level progressive disclosure, and external ground truth. Load this reference whenever authoring or auditing stateful, cached, or long-horizon multi-step workflows. Context discipline controls bloat and doc-script rot; it does **not** authorize stripping real failure modes, anti-patterns, worked examples, or deterministic verifiers from a skill.

## Table of Contents

- [1. The Three-Way Responsibility Split](#1-the-three-way-responsibility-split)
- [2. Mandatory Post-Compaction Re-Anchoring Rules](#2-mandatory-post-compaction-re-anchoring-rules)
- [3. Skill-vs-Script Boundary Table](#3-skill-vs-script-boundary-table)
- [4. Anti-Patterns to Reject](#4-anti-patterns-to-reject)
- [5. Quality-First Context Discipline](#5-quality-first-context-discipline)

## 1. The Three-Way Responsibility Split

Every portable agent workflow separates transient context from durable state across three distinct layers:

| Layer | Owns | Must NOT Own |
| :--- | :--- | :--- |
| **Harness / Runtime** | Context windowing, output truncation, compaction and summarization, session checkpointing, spend limits, and permission enforcement | Domain judgment rules, skill-specific stop conditions, or unverified pass/fail verdicts |
| **Skill Contract (`SKILL.md`)** | Progressive disclosure (what enters context and when), explicit load triggers for `references/`, `STOP` / `ESCALATE` anchors, output schemas, explicit failure modes and anti-patterns, a worked example, verification-before-done protocol, and degraded-mode fallbacks | Runtime compaction mechanics, persistent cross-session memory, or prose replacements for deterministic checks |
| **External Ground Truth** | Lockfiles (`.skills-lock.json`), dual SHA-256 hashes (`skill_md_sha256` and `archive_sha256`), AST/schema verifiers, deterministic test scripts, and raw transcripts/receipts on disk | Judgment calls, trade-off scoping, or ambiguity escalation |

### Responsibility Rules

1. Keep `SKILL.md` independent of how a host runtime truncates, compresses, or checkpoints transcripts.
2. Persist any fact that must survive across steps, retries, or sessions in external files or verifier outputs rather than in conversation history.
3. Emit `[ESCALATE]` when a candidate workflow depends on transient context for deterministic state, hashes, exit codes, or lockfile integrity.

## 2. Mandatory Post-Compaction Re-Anchoring Rules

For any stateful, cached, or multi-step workflow, enforce all four re-anchoring steps after compaction, context truncation, or session resume:

1. **Re-anchor the active contract:** Call `read_target` on the active `SKILL.md` (or verify its pinned `skill_md_sha256` via `verify_state`) before resuming mutating steps.
2. **Verify files directly on disk:** Inspect modified targets via `read_target` and `verify_state` rather than trusting summarized conversation memory about what was changed.
3. **Never trust summarized receipts:** Do not rely on compacted summaries for exit codes, file hashes, test counts, or pass/fail verdicts; re-run `run_verifier` or inspect raw verifier receipts on disk.
4. **Re-confirm boundaries before closing:** Re-check declared scope limits, output contract parity, and `STOP` / `ESCALATE` conditions before committing changes or calling `emit_report`.

### Degraded-Mode Re-Anchoring

When `run_verifier` is unavailable or context capacity is constrained:

- Re-read one target file per pass via `read_target` and request raw command outputs from the user rather than paraphrased summaries.
- Tag unverified runtime or hash checks `[UNVERIFIED-LOCAL-RUN]` and preserve the exact command required to establish ground truth.

## 3. Skill-vs-Script Boundary Table

Assign judgment to prose and deterministic mechanics to scripts or external state files:

| Task Type | Correct Layer | Rationale |
| :--- | :--- | :--- |
| Scoping, trade-offs, and architecture judgment | Prose contract (`SKILL.md`) | Requires contextual reasoning and explicit heuristics |
| Ambiguity escalation and `STOP` / `ESCALATE` triggers | Prose contract (`SKILL.md`) | Protects boundaries when inputs conflict or drift |
| Review checklists and qualitative critique | Prose contract (`SKILL.md` + `references/`) | Structured guidance without pretending to be a proof |
| SHA-256 hashing (`skill_md_sha256`, `archive_sha256`) | Deterministic verifier script / lockfile | Exact byte integrity cannot be approximated in prose |
| JSON, YAML, or XML schema parsing and validation | Deterministic verifier script | Structural correctness requires a real parser |
| AST security inspection and flag-drift checks | Deterministic verifier script | Prevents silent exemptions and missed call patterns |
| Regex checks, encoding, and UTF-8 BOM hygiene | Deterministic verifier script | Byte-level rules fail silently under model sampling |
| Exact counts, token ratios, and arithmetic gates | Deterministic verifier script | Prevents rounding and hallucinated calculations |
| Lockfile integrity and cross-step artifact tracking | External state file (`.skills-lock.json`) + `verify_state` | Survives truncation, compaction, and multi-session runs |

## 4. Anti-Patterns to Reject

Reject or `[ESCALATE]` any skill draft exhibiting these failure modes:

- **Relying on model memory across long horizons:** Tracking modified paths, hashes, exit codes, or lockfile revisions solely inside conversation context across multi-step edits or compactions.
- **Encoding runtime compaction mechanics in `SKILL.md`:** Prescribing host-specific summarization algorithms, window sizes, or checkpoint formats inside a canonical portable skill.
- **Solving deterministic state/hash/math checks in prose alone:** Asking the model to compute SHA-256 digests, parse schemas, verify BOM bytes, or enforce exact arithmetic without a verifier script.
- **Accepting summarized verdicts as proof:** Reporting pass/fail status, test counts, or exit codes copied from a compacted summary without citing raw verifier receipts on disk.
- **Omitting degraded-mode fallbacks:** Failing to define how a stateful or cached workflow re-anchors safely when external scripts or full context are unavailable.
- **Starving a skill to save tokens:** Cutting explicit failure modes, anti-patterns, worked examples, verification-before-done rules, output contracts, or deterministic verifiers solely to reduce `SKILL.md` length; offload detail to `references/` instead of deleting it.
- **Claiming empirical verification from static compliance:** Treating a clean lint run as `status: VERIFIED` without a SHA-pinned `promotion-receipt.json` bound to the published `SKILL.md`.

## 5. Quality-First Context Discipline

Quality-First Methodology v2.4 keeps the 500-line / 5,000-token `SKILL.md` ceiling as an attention-dilution guard, not as a target to minimize token spend at the cost of competence.

1. **Spend context on load-bearing substance:** failure modes observed in real runs, concrete anti-patterns, a worked example, verification-before-done checks, explicit output contracts, negative `Do not use for` boundaries, and degraded/`STOP` rules are mandatory for L1 Playbook and L2 Verifier-Backed skills.
2. **Offload, do not amputate:** move long rubrics, decision tables, and extended examples into one-level-deep `references/` files with explicit load triggers and a Table of Contents for files over 100 lines.
3. **Prefer deterministic scripts over longer prose:** for mechanical checks (hashing, schema validation, encoding, exact counts, flag drift), provide a Python 3.10+ stdlib verifier in `scripts/` with good and bad fixtures instead of asking the model to approximate the check.
4. **Enforce depth deterministically:** run `python scripts/lint_skill.py --strict-quality <skill_dir>` before publication; `[BLOCKER-DEPTH]` and `[BLOCKER-SCRIPT]` catch token-minimization regressions that ordinary lint only warns about.
5. **Keep honesty about verification tier:** static compliance yields Layer-1 contract status (`Lint-Pass` / `Playbook` / `Verifier-Backed`). Only a SHA-pinned `promotion-receipt.json` earned across the 2x2 matrix grants `verification_tier: VERIFIED_2X2` and the `2×2 Verified` badge.