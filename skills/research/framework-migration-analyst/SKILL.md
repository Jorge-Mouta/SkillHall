---
name: framework-migration-analyst
description: "Builds code-evidenced migration comparisons between two open-source frameworks on a specific codebase, covering API parity, codemod coverage, and manual rewrite surface Use when you are deciding whether and how to move a project from framework A to framework B and need grounded API mapping and migration effort estimates rather than vendor marketing Do not use for planning internal refactor commits on one framework (route to code/safe-refactoring-planner), comparing commercial vendor contracts or market share, or executing code rewrites directly."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "framework-migration,api-parity,oss-evaluation,code-evidence,rewrite-surface"
  status: "VERIFIED"
---

# Framework Migration Analyst

Comparing two frameworks by feature checklists from docs misses how your codebase actually calls them. Map your call sites against exact API equivalents in pinned versions and separate codemod-able changes from semantic rewrites. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Current framework A version in repo and candidate target framework B version pins
- Code usage inventory or sample call sites of framework A APIs in the repository
- Official migration guides, API docs, and codemod repositories for both frameworks at target versions
- Non-functional requirements (performance targets, plugin ecosystem needs, SSR/CLI/deployment model)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to count and classify repository call sites by framework A import and API symbol.
- - `check_ref` to verify API replacements against official docs for exact target version pins.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Pin exact source and target versions (`vA.x.y` -> `vB.x.y`) and fetch official migration guide sections for that exact version pair — flag assumptions from different major versions as VERSION_DRIFT.
2. Inventory repository framework touchpoints via `search_corpus`: group by import symbol, decorator/hook/API method, config file key, and build plugin — report call-site counts per API family.
3. Build API Parity Matrix for top call-site families with columns: A API signature (with doc version locator), B equivalent API signature (with doc version locator), Parity Status (`DIRECT_1_TO_1`, `RENAMED_SIGNATURE`, `SEMANTIC_SHIFT`, `PARTIAL`, or `NO_EQUIVALENT`), and evidence URL/section.
4. Distinguish mechanical rename from semantic shift: `SEMANTIC_SHIFT` covers changed lifecycle timing, async default behavior, state identity rules, or error propagation differences that compile cleanly but behave differently.
5. Evaluate official/community codemods at the exact target version: list what each codemod transforms automatically (citing repo README version bounds) versus what it explicitly leaves manual, and tag unverified codemod coverage [UNVERIFIED] until run on a branch.
6. Estimate manual rewrite surface by category with ranges (not false point precision): config/build files count, API call-site count in `SEMANTIC_SHIFT` or `NO_EQUIVALENT`, test suite rewrite count, and plugin replacements where ecosystem parity is absent; label estimates ESTIMATE with basis.
7. Map verification gates per migration slice: golden behavior test capture on framework A before migration, shadow/dual-run or feature-flag slice plan, and rollback criteria — hand off executable step sequencing to `code/safe-refactoring-planner`.

## STOP and escalation
- STOP if either framework's target version is unspecified — cannot assert API parity across unpinned major versions; request version pins and mark parity [UNRESOLVED].
- Never invent API method names or claim official codemods exist without citing an official doc or repository URL; mark unverified URLs [UNVERIFIED].
- STOP before editing application source code — deliver analysis and action map only.
- ESCALATE to architecture owner when core business logic relies on framework A capability with `NO_EQUIVALENT` in B (requires architectural redesign, not mechanical migration).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Version-pinned scope and repository call-site inventory (counts per API family)
- API Parity Matrix with official doc locators and parity status tags
- Codemod coverage assessment (automated vs manual scope, [UNVERIFIED] items)
- Rewrite surface range estimates with basis and slice verification gates for `code/safe-refactoring-planner`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If network access to official docs is unavailable, mark external API signatures [UNVERIFIED-NO-WEB] and base parity only on supplied local changelogs/docs.
- If call-site grep count is unavailable, work from supplied representative files and label counts sample-based (state sample size N explicitly).
- When framework B is pre-1.0 or moving fast, flag API instability risk and pin to exact commit/release rather than floating range.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
