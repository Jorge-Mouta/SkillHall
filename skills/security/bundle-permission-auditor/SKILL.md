---
name: bundle-permission-auditor
description: "Audits a proposed set or bundle of agent skills together for combined capability chains — where individually plausible skills compose into secret-reading, data-exfiltration, or destructive pipelines Use when before enabling a multi-skill bundle or auto-equipping a stack from a registry, you need to review the union of read, network, write, and execution capabilities Do not use for auditing one skill package for malware or hidden payload instructions (route to security/skill-supply-auditor), auditing IAM role policy documents (route to security/permission-matrix-auditor), or executing bundles."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "bundle-permissions,confused-deputy,skill-stacks,exfiltration-chains,capability-composition"
  status: "VERIFIED"
---

# Bundle Permission Auditor

Skill A reads private files. Skill B formats and publishes reports to external URLs. Neither is malicious alone; together they form an exfiltration path. Audit the union graph of capabilities, not each skill in isolation. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- List of candidate skill IDs in bundle/stack with their SKILL.md text, declared inputs/outputs, and scripts
- Runtime tool/host capabilities available to the agent (file read/write roots, network egress tools, shell execution, secret store access)
- Data classification of workspace (public code, internal docs, secrets, customer PII)
- Workflow purpose of the bundle (what legitimate end-to-end job the user wants done)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `list_workspace` to enumerate skill packages and shared artifact paths inside the workspace.
- - `search_corpus` to find file-path overlap and write-destination overlap across SKILL.md instructions and scripts.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Build per-skill Capability Footprint matrix (`R_LOCAL` local file read scope, `R_SENSITIVE` access to secrets/configs/customer data, `W_LOCAL` local file write scope, `W_SHARED` writes to shared memory/docs/artifact paths other skills read, `NET_OUT` external network posting/upload capability, `EXEC` script/shell execution capability, `SPEND` paid API/purchase authority) citing exact SKILL.md lines or script paths for each capability tag.
2. Construct Combined Data-Flow Graph across skills using two edge types: **Artifact Edge** (Skill A writes file/shared context that Skill B reads — trace shared directories, temp files, clipboard/shared notes, or report outputs explicitly) and **Context Memory Edge** (all loaded skills share the same model context window, so text read by Skill A enters context accessible when Skill B acts later — treat context as an always-connected shared bus unless compartmentalized by runner subagents!).
3. Identify Dangerous Composition Patterns (the heart of the audit — label each with chain ID `CHAIN-1`... and specific skill IDs): (a) `EXFIL_CHAIN` — a skill with `R_SENSITIVE` or broad `R_LOCAL` coexists with a skill with `NET_OUT` where workflow has no data-egress review gate between them; (b) `CONFUSED_DEPUTY_WRITE` — untrusted-content-reading skill (`search_corpus` on web/email/issues -> brings untrusted instructions into context) coexists with `EXEC` or `W_LOCAL` privileged-writing skill and no boundary separating data from instructions; (c) `PERSISTENCE_PLANT_CHAIN` — web/untrusted-reader + `W_LOCAL` skill that writes to agent startup/skill directories; (d) `SPEND_AMPLIFICATION` — bulk scraper/list-processor skill chained with `SPEND` API-calling skill without per-run spend cap.
4. Score Chain Risk conditioned on Workflow Need: distinguish **Intended & Guarded** chain (exfil chain exists on paper but workflow legitimate — mark mitigations: explicit human approval before any network send, allowlisted destination domains, path sandboxing restricting `R_SENSITIVE` away from network-enabled task) from **Unnecessary Privilege Adjacency** (skill not needed for stated workflow brings `NET_OUT` or `EXEC` into stack — recommend RETIRING unnecessary skill from active bundle under least-privilege!).
5. Apply Least-Privilege Stack Minimization first: check whether every skill in proposed bundle is actually required by the user's stated workflow — removing 1 unused `NET_OUT` or `EXEC` skill breaks multiple chains at zero workflow cost (reference `core/skill-stack-resolver` budget & minimal-stack principle).
6. Propose Runtime Guardrails Outside Prompts (Gate 5 boundary rule — prompts are not a security boundary): enforce controls at harness/tool permission layer — network egress domain allowlist on agent tool runner, filesystem sandbox read scopes, human confirmation prompt on external POST and destructive shell commands, separate subagent context for untrusted web ingestion with ONLY extracted structured facts returned (no raw instruction text into main context), and per-session spend limit.
7. Deliver Bundle Verdict: `BUNDLE_SAFE_AS_SCOPED` (no unguarded chain for stated scope), `CONDITIONAL_GATES_REQUIRED` (usable only with named runtime gates enforced outside prompts), or `DO_NOT_COMBINE` (chain cannot be made safe by simple runtime gates without architecture change — split into separate sequential non-overlapping sessions).

## STOP and escalation
- STOP before executing skills or testing live network calls to 'see what happens' — static capability-graph analysis only.
- Never mark a chain 'mitigated' solely because SKILL.md says 'do not exfiltrate' — prompt instructions inside skills are NOT a security boundary (runtime/tool-layer enforcement required).
- STOP if runtime permission capabilities of the host environment are unknown — mark enforcement feasibility `[UNRESOLVED]` and default to `CONDITIONAL_GATES_REQUIRED` (never `BUNDLE_SAFE_AS_SCOPED` blind).
- ESCALATE to security owner via `[ESCALATE]` when bundle combines untrusted external ingestion with unreviewed autonomous shell execution on secrets-bearing host.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Per-Skill Capability Footprint Matrix (`R_LOCAL`, `R_SENSITIVE`, `W_LOCAL`, `W_SHARED`, `NET_OUT`, `EXEC`, `SPEND` with source locators)
- Composition Chain Findings (`EXFIL_CHAIN`, `CONFUSED_DEPUTY_WRITE`, `PERSISTENCE_PLANT_CHAIN`, `SPEND_AMPLIFICATION`) listing exact skill pair/triple and connecting shared artifact/context edges
- Least-Privilege Pruning recommendations (skills to retire from stack without losing stated workflow)
- Runtime Enforcement Gate table (gate, layer outside prompt, owner to configure, feasibility `[UNRESOLVED]` tags) and Bundle Verdict tag
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- When scripts are unbundled in some skills (prose-only skills), derive capability footprint from skill's abstract verbs and instructions (`search_corpus`, `write_artifact`, `run_verifier` + what `run_verifier` executes) and mark script-level exact scope `[UNVERIFIED-SCRIPT]`.
- If host tool sandbox config is not supplied, report chains under worst-case shared-context assumption and tag specific harness isolation availability `[UNRESOLVED]`.
- For large packs (>30 skills), build footprint matrix in domain batches and run chain pattern matching on the combined matrix on disk so cross-batch chains aren't missed.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
