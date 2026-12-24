---
name: verifier-command-mapper
description: "Maps abstract verification verbs and acceptance checks from portable instructions to exact verified local build, test, lint, and schema commands in a specific repository Use when you have portable skill instructions mentioning run_verifier or verify_state and need to know the exact commands to run in this codebase without guessing Do not use for auditing test quality for missing assertions, running untrusted network install scripts, or editing project build configuration."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "verifier-mapping,build-commands,local-checks,portable-verbs,command-binding"
  status: "VERIFIED"
---

# Verifier Command Mapper

Portable skills say run_verifier; real repos say pytest tests/billing -q or npm run typecheck. Bind abstract checks to concrete commands only when the project's own files prove they exist. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Skill or workflow checklist of abstract checks to satisfy (unit tests, type checks, schema validation, build check)
- Repository build manifests and scripts (package.json scripts, pyproject.toml, Makefile, tox/nox files, justfile, CI workflow YAML)
- CI workflow step definitions showing canonical project test/lint commands
- Local runtime availability and installed dependency state

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `list_workspace` to locate package manifests, build scripts, and CI workflow files.
- - `propose_diff` to emit a small verification mapping table (never editing project config).
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Decompose requested abstract checks into discrete verification obligations (for example unit tests for module X, static type check, OpenAPI schema validation, production build).
2. Gather candidate commands ONLY from project-controlled sources via `read_target`: package.json `scripts`, Makefile targets, pyproject/poetry/pdm scripts, and `.github/workflows/*.yml` (or other CI config) run blocks — record exact file and line for each candidate.
3. Cross-check command flags against actual CLI help or installed binary presence where read-only inspection is allowed (`python -m pytest --version`, `make -n <target>` dry-run); never assume a tool is installed just because a script names it.
4. Narrow scope per command when supported: map full-repo test scripts to targeted paths for changed modules (`pytest tests/auth/test_login.py -q`) while marking full-suite command separately for pre-merge verification.
5. Record for each binding: exact command string, working directory (repo root vs package subdirectory in monorepos), expected success exit code (`0`), expected failure signal, network/dependency prerequisite (e.g., database container needed for integration suite), and runtime estimate.
6. Flag unmapped obligations explicitly: if a skill demands 'run contract verifier' and repo has no contract test target, mark UNMAPPED and propose the closest verified local equivalent (clearly labeled partial substitute) plus exact command owner must run externally.
7. Deliver a verification matrix ordered fast-to-slow (format/lint -> unit tests -> typecheck -> integration/e2e) with parallelization safety notes (tests sharing fixed DB ports cannot run concurrently).

## STOP and escalation
- STOP before inventing npm/make targets or pytest flags that do not exist in manifests or tool help — mark UNMAPPED with exact candidate source checked.
- Never auto-execute destructive cleanup, database reset, or deployment targets found in Makefile (e.g., `make reset-db`, `make deploy`) — exclude mutating/infra targets from test verification mappings.
- STOP if repository package manager binary is missing locally — report MISSING_TOOLING and give exact local install prerequisite (not remote pipe-to-shell installers).
- ESCALATE when CI workflow runs checks inside a specific service container or secret environment unavailable locally.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Verification Binding Matrix (obligation, exact command, cwd, source file:line, expected exit code, prerequisites)
- Fast-to-slow execution order with monorepo scope and port-lock warnings
- Unmapped or partially-substituted checks tagged UNMAPPED or PARTIAL_SUBSTITUTE
- Missing local tooling / runtime prerequisites list
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If `run_verifier` cannot execute commands in current environment, emit exact commands for user execution and tag matrix [UNVERIFIED-LOCAL-RUN].
- In monorepos with multiple package managers, detect package manager lockfile per package path and never mix npm and pnpm commands in the same package.
- When CI commands rely on environment variables for feature flags, list variable names needed without reading secret values.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
