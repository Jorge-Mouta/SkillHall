---
name: review-ownership-mapper
description: "Audits CODEOWNERS and review-routing maps for precedence mistakes, unowned paths, dead patterns, stale handles, and reviewer bottlenecks before code review stalls or misses owners Use when reviewing CODEOWNERS files, reviewer routing rules, or ownership maps and needing evidence that every path resolves to a real owner, precedence rules behave as intended, and review load is not concentrated on one person Do not use for auditing general commit or PR hygiene (route to ops/git-pr-workflow), planning task delegation across workers (route to ops/worker-task-delegator), auditing module architecture boundaries (route to code/modular-architecture-designer), or reviewing PR diff quality (route to code/diff-regression-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "codeowners,review-routing,ownership-map,bus-factor,reviewer-load"
  status: "VERIFIED"
---

# Review Ownership Mapper

Ownership maps fail silently by precedence and negation; audit every rule against the actual file tree, resolve each path to its effective owner, and measure concentration before review requests get lost. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- CODEOWNERS or review-routing configuration file
- Repository file tree or directory listing to resolve patterns against
- Team membership or handle validity information and historical review assignment data if supplied

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `resolve_ownership` to evaluate every file path against the ownership rules in host precedence order.
- - `validate_owners` to verify referenced users and teams exist and can be assigned as reviewers.
- - `measure_concentration` to compute per-owner file and critical-path concentration.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record Rule Inventory and Precedence: list every rule in order with its owners; state the host precedence semantics (for example last matching pattern wins) and flag rules whose effective precedence differs from author intent (`PRECEDENCE_TRAP`), especially negation patterns and broad rules placed after narrow ones.
2. Resolve Every Path to Effective Owner: evaluate the supplied file tree against the rules and produce a path-to-effective-owner mapping; paths matching no rule are `UNOWNED_PATH`; critical paths without an explicit owner are `CRITICAL_UNOWNED`.
3. Validate Patterns and Handles: detect patterns matching zero files (`DEAD_PATTERN`), malformed glob syntax, and owners that are invalid handles, deleted teams, or cannot be assigned (`STALE_HANDLE` or `UNASSIGNABLE_OWNER`).
4. Find Coverage and Bus-Factor Gaps: locate directories covered only by a catch-all rule or by one individual rather than a team (`BUS_FACTOR_RISK`) and directories with no fallback reviewer.
5. Measure Review Load Concentration: if review history or ownership mapping shows one owner covering a large share of files or critical paths, flag `REVIEW_BOTTLENECK` with counts; without review history base concentration on file and critical-path counts and mark load evidence `[UNRESOLVED]`.
6. Write the Remediation Map: propose an ordered rule list (specific rules after broad ones where last-match-wins applies), replacement handles or teams, missing directory owners, and backup reviewers; require owner confirmation before changing team assignments.
7. Emit the Audit Receipt: table with rule, pattern, effective match count, status, and unresolved items, plus sample path resolution tests showing expected versus actual effective owner.

## STOP and escalation
- STOP before approving ownership maps where any critical path resolves to no owner or only to an individual with no backup reviewer.
- Never assume CODEOWNERS precedence; state the host semantics used and flag rules whose order produces unintended effective ownership.
- Do not modify team membership or repository access; emit findings and require owner confirmation.
- If the repository file tree is not supplied, mark path coverage `[UNRESOLVED]` rather than guessing coverage from patterns alone.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Rule Inventory with precedence order and `PRECEDENCE_TRAP` findings
- Path-to-Owner Resolution table and unowned path list (`UNOWNED_PATH`, `CRITICAL_UNOWNED`)
- Pattern and handle validation (`DEAD_PATTERN`, `STALE_HANDLE`, `UNASSIGNABLE_OWNER`)
- Concentration findings (`BUS_FACTOR_RISK`, `REVIEW_BOTTLENECK`) and ordered remediation map
- Audit Receipt with `PASS` / `FAIL` / `[UNRESOLVED]` and sample path resolution tests
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If no file tree is supplied, validate rule syntax and handle references only and mark coverage `[UNRESOLVED]`.
- If team membership data is unavailable, list referenced handles and mark validity `[UNRESOLVED]`.
- If host precedence semantics are unknown, analyze under last-match-wins and note that the result depends on host behavior.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
