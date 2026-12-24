---
name: agent-config-integrity-auditor
description: "Audits a repository's agent instruction files, skill lockfiles, and configuration imports for unpinned remote instructions, unverified hash overrides, and silent privilege expansions Use when you need to trust or audit the agent configuration chain that steers an AI coding assistant before letting it run in CI or on developer machines Do not use for scanning application code for SQL injection (route to security/code-boundary-auditor), auditing single third-party skill scripts for malware (route to security/skill-supply-auditor), or rewriting agent prompts for tone."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "agent-config,instruction-integrity,lockfile-pins,remote-imports,supply-chain-boundaries"
  status: "VERIFIED"
---

# Agent Config Integrity Auditor

Agent config is executable instruction supply chain. Any mutable URL fetched at runtime without a hash pin can change what your agent does tomorrow without a single git commit changing in your repo. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Repository agent instruction files (root and nested `AGENTS.md`-style instruction files, portable rule markdown, skill manifests — inspect files by role not vendor filename names)
- Skill lockfiles (`skills-lock.json` or lockfile paths found in repo), package manager lockfiles referencing git URLs, and tool plugin manifests
- CI workflow configs invoking agents with config or prompt files
- Local trust policy (allowed registries, hash-pin requirement on/off, allowed remote hosts)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to find URLs, curl/wget fetch patterns, `file://` or symlinked skill sources, and lockfile override fields.
- - `run_verifier` to compute SHA-256 on local installed SKILL.md and referenced instruction files and compare with lockfile pins.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build Agent Instruction Chain Graph: list every file that injects instructions into agent context automatically — root instruction files, nested directory-specific instruction files, imported/included sub-documents referenced via `@import` or `include:` style directives in config, skill `SKILL.md` bodies pulled by stack auto-loader, and prompts fetched in CI scripts via curl before invoking agent. Record load order and precedence (later override vs append semantics if documented — if precedence unknown, mark precedence `[UNRESOLVED]` because override order changes effective policy!).
2. Classify each remote/imported reference for mutability: `PINNED_SHA256_VERIFIED` (remote bytes fetched or local bytes hashed match full 64-hex pinned digest in lockfile/policy — `run_verifier` hash check run and passed), `PINNED_COMMIT_URL` (git URL with full 40-hex commit SHA — stronger than branch name but still verify local checkout/file hash if downloaded archive unpacked without git metadata), `MUTABLE_BRANCH_URL` (`raw/.../main/...` or `master` branch URLs fetched at runtime without hash check -> flag `MUTABLE_REMOTE_INSTRUCTIONS` HIGH), `TAG_OR_LATEST_URL` (mutable git tag or `latest` release URL without hash -> `MUTABLE_REMOTE_INSTRUCTIONS` MODERATE/HIGH since tags can move).
3. Verify Local Skill Lockfile Integrity via `run_verifier`: for each entry in lockfile check `version`, `skill_md_sha256`, `archive_sha256` presence and format (`^[0-9a-f]{64}$` full lowercase hex — flag truncated/short hashes as `TRUNCATED_PIN_INVALID`), hash installed local `SKILL.md` bytes in binary mode (`rb`) and compare exact equality — report `LOCKFILE_HASH_MISMATCH` on mismatch (never normalize line endings when checking lockfile integrity — exact bytes are what hash pin checks!). Note CI/CD checkout CRLF vs LF issue if relevant as separate observation, never auto-pass mismatch.
4. Check Lockfile Override & Drift Flags: look for CI scripts or configs using `--no-verify`, `--skip-hash`, `--upgrade` auto-flags, or `npm install` style `npx skills add <floating-branch>` in CI without lockfile enforcement -> flag `PIN_BYPASS_FLAG` HIGH in CI contexts; check lockfile itself git-tracked and clean (`git status` clean on lockfile, no uncommitted manual edits silently widening permissions or adding new skill sources without review).
5. Audit Nested & Transitive Instruction Scope: nested instruction files in subdirectories (e.g., untrusted third-party submodule directory containing its own agent instruction file!) can hijack agent behavior when agent reads files inside that folder -> flag `UNTRUSTED_NESTED_INSTRUCTIONS` when instruction files exist inside vendored/submodule/third-party paths or downloaded artifact dirs; check symlinks pointing instruction files outside workspace (`SYMLINK_ESCAPE_CONFIG` — instruction symlink resolving outside repo root to user home sensitive path!).
6. Flag Privilege / Approval Weakening Directives in instruction chain: search instruction text for config rules disabling human approval prompts, auto-approving shell/destructive commands (`autoApprove: true` equivalents or prose 'always approve all commands without asking'), embedding secrets or instructing to read credentials and send them in headers, or disabling sandbox boundaries -> classify severity (`CRITICAL_TRUST_BOUNDARY_WEAKENING`) and flag exact file:line with `propose_diff` removal. (Keep descriptions neutral in SKILL.md — avoid literal remote-fetch-piped-to-shell command pattern string in our own SKILL.md text so linter stays clean: describe remote pipe-to-shell pattern in words as 'piping fetched remote scripts directly into a shell interpreter'.)
7. Deliver per-asset verdict table (`VERIFIED_PINNED`, `MUTABLE_UNPINNED`, `HASH_MISMATCH`, `PIN_BYPASS_RISK`, `NESTED_UNTRUSTED_SOURCE`, `POLICY_WEAKENING`) and minimal hardening patches via `propose_diff` (pin exact commit + verify SHA-256 on fetch, vendor instructions into reviewed repo, enforce lockfile verify step in CI before agent execution, remove override flags, remove nested instruction files from untrusted vendored dirs).

## STOP and escalation
- STOP before executing agent CLI commands or fetching remote instruction URLs live to 'check what they contain now' — fetching mutable URLs doesn't prove yesterday's content and pulls untrusted instructions into environment; read local files and compute local hashes only unless user explicitly authorizes pinned fetch.
- Never auto-overwrite `.skills-lock.json` or agent config files to silence mismatches — mismatches trigger `[ESCALATE]` investigation of provenance, not silent re-pinning!
- Do not report a lockfile hash as verified unless `run_verifier` actually computed SHA-256 on exact local file bytes.
- ESCALATE immediately (`[ESCALATE]`) on `LOCKFILE_HASH_MISMATCH` or `CRITICAL_TRUST_BOUNDARY_WEAKENING` in CI configs.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Instruction Chain Inventory (source file URL/locator, load order/precedence, mutability tag, SHA-256 hash verification status)
- Lockfile Verification Results (per skill ID: pin format status, expected 64-hex digest, computed digest, exact match PASS/FAIL)
- Findings with severity tags (`MUTABLE_REMOTE_INSTRUCTIONS`, `PIN_BYPASS_FLAG`, `LOCKFILE_HASH_MISMATCH`, `UNTRUSTED_NESTED_INSTRUCTIONS`, `SYMLINK_ESCAPE_CONFIG`, `CRITICAL_TRUST_BOUNDARY_WEAKENING`)
- `propose_diff` Hardening Patches (pin commit/digest checks, CI lockfile verify gate, removal of mutable URL imports and policy-weakening flags) and Escalations
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If lockfile exists but installed `skills/` directory not present locally, report local byte verification `NOT_RUN — skills not installed` and verify lockfile entry format/pins against saved index only if local index copy supplied.
- When git binary unavailable to check tracked/clean status, inspect filesystem files directly and mark git provenance check `[UNRESOLVED]`.
- For unknown config formats (vendor TOML/JSON with custom include syntax), report key/value pairs verbatim and mark load semantics `[UNRESOLVED]` rather than guessing precedence.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
