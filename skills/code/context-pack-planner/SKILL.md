---
name: context-pack-planner
description: "Selects and orders the minimal source files, interfaces, and test excerpts needed for a multi-file code change under a hard token budget Use when a coding task touches several modules and cannot fit the whole repository into context and you need a dependency-grounded reading list and excerpt budget Do not use for editing the source files directly, auditing prose documentation length, or executing tests on the user's behalf."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "context-budget,code-retrieval,dependency-graph,excerpt-planning,agent-context"
  status: "VERIFIED"
---

# Context Pack Planner

Stuffing whole directories wastes context on irrelevant lines, while grabbing only the target file misses the interface contract three imports up. Budget context by dependency distance and verification value. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Task statement describing behavior change or bug symptom and target symbol(s)
- Workspace file tree, import/include graph, or symbol index for the repository
- Candidate file sizes or line counts and test file locations
- Hard context budget in estimated tokens for code inputs (excluding system instructions)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate symbol definitions, call sites, and contract tests across modules.
- - `write_artifact` to save a machine-readable context-pack manifest with per-file byte/token budgets when requested.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Identify anchor symbols and files directly named by the task; seed Tier 0 (must-load full or near-full target body) with the primary implementation files.
2. Build a 1-hop and 2-hop dependency ring: direct callers/callees and imported type/interface definitions at 1 hop (Tier 1), broader consumers and shared base classes at 2 hops (Tier 2); cap depth so dependency rings do not expand to half the repo.
3. Include verification anchors alongside code: nearest unit tests covering anchor symbols and public contract/schema files (serializers, API schemas, feature flags) — assign tests explicit slots rather than dropping them first when budget tightens.
4. Choose excerpt granularity per file by relevance: full file (<300 lines), named function/class span plus its header/imports, or interface signature + type definitions only; specify exact line ranges or symbol names so excerpts are extractable deterministically.
5. Estimate tokens per excerpt (`chars / 4` unless exact tokenizer supplied) and check sum against hard budget; reserve 15% contingency buffer for newly discovered symbols during implementation.
6. If Tier 0 + Tier 1 + contract tests exceed budget, do NOT drop binding type contracts to fit prose comments — strip comments/blank blocks conceptually where runner supports snippets, tighten to symbol signatures, and emit overflow list of deferred files with explicit follow-up read triggers.
7. Pin each listed file with commit hash or working-tree content hash (via `verify_state` on local hashes) and instruct post-compaction re-anchoring on the saved manifest rather than memory.

## STOP and escalation
- STOP before claiming complete coverage of transitive impact if import graph is unavailable (e.g., dynamic dispatch, reflection, or code generation) — mark unmapped call sites [UNRESOLVED] and list exact grep/symbol searches to run first.
- Never silently exceed the stated hard token budget for initial pack; report budget overflow explicitly with options.
- Do not include secret/credential material or unrelated personal files in a context pack — exclude them explicitly.
- ESCALATE to user when task itself spans too many independent subsystems to fit one context pack and needs to be decomposed into sequential subtasks.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Context Pack Manifest (ordered entries: file path, tier T0/T1/T2/TEST/CONTRACT, symbol or line span, estimated tokens, inclusion reason)
- Budget summary (allocated tokens, 15% reserve, total estimated tokens vs hard cap, status PASS or OVERFLOW)
- Deferred / Overflow list with exact triggers for reading later
- Unmapped dependency risks (dynamic imports/reflection) and initial search queries
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If line-level symbol positions are unknown, specify function/class names and instruct loading containing blocks via `read_target` with approximate line ranges marked [ASSUMED].
- If file sizes are unknown, estimate from wc/line counts fetched via `list_workspace` before finalizing budget, and label pre-estimate budgets provisional.
- On very small budgets (<2,000 tokens), emit an interface-and-test-only skeleton pack plus one targeted anchor function and flag implementation reading as step-2 follow-up.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
