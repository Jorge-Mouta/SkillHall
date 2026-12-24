---
name: build-cache-graph-auditor
description: "Audits monorepo build graphs, incremental caches, and affected-only CI selection for stale-cache risks, missing transitive inputs, dependency cycles, and dropped dependent tests Use when reviewing a monorepo, task runner, or CI cache configuration and needing evidence that cache keys include all transitive inputs, affected-only runs include dependents, and package graph ordering is acyclic Do not use for auditing Dockerfiles, IaC, or CI workflow security permissions (route to ops/infra-ci-auditor), diagnosing flaky nondeterministic tests (route to ops/ci-flakiness-triage), auditing test suite coverage gaps (route to code/test-suite-auditor), or designing module boundaries from scratch (route to code/modular-architecture-designer)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "build-cache,monorepo-graph,affected-tests,cache-keys,ci-correctness"
  status: "VERIFIED"
---

# Build Cache & Graph Auditor

A cache is a correctness bet on inputs; audit whether the key covers every transitive input and whether affected-only selection keeps dependents, because both failures ship stale artifacts silently. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Package graph or workspace manifests and import paths
- Task runner and cache configuration, including cache key inputs, restore keys, and scopes
- CI workflow cache restore and save rules, lockfiles, and affected-change or test-selection configuration

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `trace_graph` to build the package dependency graph from workspace manifests and imports.
- - `inspect_cache_keys` to inspect cache key inputs, restore keys, and cache scopes.
- - `compute_affected` to compute affected packages for a sample change and compare with CI selection rules.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Map the Package Graph: build the dependency graph from workspace manifests and imports; detect cycles (`DEPENDENCY_CYCLE`) and implicit undeclared dependencies (`UNDECLARED_DEPENDENCY`) that caches and affected selection will miss.
2. Audit Cache Key Inputs: for each cache or task key verify it includes package source, transitive workspace dependency outputs, lockfile and version, environment or toolchain version, and relevant config; flag `MISSING_TRANSITIVE_INPUT`, `MISSING_LOCKFILE_INPUT`, `MISSING_TOOLCHAIN_INPUT`, or `UNSCOPED_CACHE_KEY`.
3. Audit Cache Scope and Poisoning: check cache sharing across branches and pull requests and whether untrusted pull requests can write cache entries consumed by protected branches (`CACHE_POISONING_RISK`); check whether restore keys allow fallback to stale partial matches (`STALE_RESTORE_KEY`).
4. Audit Affected-Only Selection: simulate a change to a shared leaf package and verify dependents across workspace boundaries are selected; missing dependents are `AFFECTED_GRAPH_GAP`; check deleted or moved package handling and root config invalidation (`ROOT_CONFIG_NOT_INVALIDATING`).
5. Audit Output Declarations: verify each task declares its output paths and that undeclared outputs such as generated code or type stubs do not leak into builds (`UNDECLARED_OUTPUT`); check that restored outputs match fresh outputs where evidence is supplied.
6. Write the Remediation Plan: for each finding give the exact cache key change, graph edge fix, or affected rule update; rank stale-cache correctness risks above cost savings; require owner confirmation before changing shared cache scopes.
7. Emit the Audit Receipt: table of packages and cache entries with key coverage checklist and status `SAFE` / `STALE_RISK` / `[UNRESOLVED]`, plus the simulated affected-change output showing expected versus actual selection.

## STOP and escalation
- STOP and flag `STALE_RISK` when a cache key omits a transitive workspace dependency or lockfile input; do not approve cache reuse as safe.
- Never claim affected-only CI is correct without tracing at least one change through the full dependent graph.
- Do not edit shared cache scopes or force cache invalidation without owner confirmation.
- If cache config or graph manifests are not supplied, mark affected checks `[UNRESOLVED]`.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Package Graph Summary (nodes, cycles, undeclared edges)
- Cache Key Coverage Matrix per cache or task (source, transitive dependencies, lockfile, toolchain, config) with `PASS` or `MISSING_*`
- Cache Scope and Poisoning findings (`CACHE_POISONING_RISK`, `STALE_RESTORE_KEY`)
- Affected-Only Simulation result (`AFFECTED_GRAPH_GAP`, `ROOT_CONFIG_NOT_INVALIDATING`) and remediation plan
- Audit Receipt with `SAFE` / `STALE_RISK` / `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only manifests are supplied without CI or cache configuration, complete the graph analysis and mark cache checks `[UNRESOLVED]`.
- If task outputs cannot be observed, list declared outputs and mark byte-identity verification `[UNRESOLVED]`.
- If affected selection rules are implicit in a third-party service, document assumptions and flag them `[UNRESOLVED]`.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
