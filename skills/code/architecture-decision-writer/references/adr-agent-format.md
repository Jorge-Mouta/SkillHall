# Agent-Optimized ADR Format & Audit Reference

Canonical structure, severity taxonomy, lifecycle rules, and boundary constraint patterns for `architecture-decision-writer`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Required Sections and Machine-Readable Invariants](#required-sections-and-machine-readable-invariants)
- [ADR Lifecycle and Superseding Rules](#adr-lifecycle-and-superseding-rules)
- [Writing Enforceable Boundary Constraints](#writing-enforceable-boundary-constraints)
- [Canonical Agent-Optimized ADR Template](#canonical-agent-optimized-adr-template)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Integrity or drift-causing gaps that make an ADR unusable or misleading as an authoritative boundary. | Missing `Status`, `Context`, or `Decision` section (or empty body); `Superseded` ADR lacking a superseding link/reference; `TBD`/`TODO`/`FIXME`/placeholder markers inside an `Accepted` ADR. | Block `COMPLETE` verdict (`BLOCKED`); emit `[ESCALATE]` until resolved. |
| `MODERATE` | Missing decision rationale or guardrails that allow engineers and agents to repeat rejected approaches. | Missing `Alternatives Considered` / `Rejected Alternatives` section (or fewer than 2 options); missing `Consequences` / `Trade-offs`; missing `Explicit Constraints` / `Invariants` (or no imperative rules); missing `YYYY-MM-DD` decision date; unrecognized status value; placeholders in `Draft`/`Proposed` ADRs. | Mark `NEEDS-REVISION`; add missing facts or keep status as `Draft`/`Proposed`. |
| `MINOR` | Low-risk formatting or discoverability drift. | Missing top-level `# Title` heading; filename not matching `NNNN-kebab-title.md` convention; single-line thin section with minimal context. | Normalize during routine ADR maintenance. |

## Required Sections and Machine-Readable Invariants

Every authoritative ADR must include all six sections:

1. **Status** (metadata line or heading): One of `Draft`, `Proposed`, `Accepted`, `Deprecated`, `Superseded`, `Rejected`, paired with **Date** (`YYYY-MM-DD`).
2. **Context**: Objective problem statement, technical/business drivers, and hard constraints forcing a decision now.
3. **Decision**: One unambiguous, active-voice statement of the selected approach.
4. **Alternatives Considered / Rejected Alternatives**: At least two concrete options evaluated, with brief, falsifiable reasons each non-selected option was rejected.
5. **Consequences / Trade-offs**: Both positive outcomes and accepted costs, risks, or operational burdens (never list only benefits).
6. **Explicit Constraints / Invariants**: Short, testable imperative rules (`Never ...`, `Must ...`, `Must not ...`, `Always ...`, `Forbidden ...`) written so both humans and automated agents can enforce boundaries during future edits.

## ADR Lifecycle and Superseding Rules

- **Draft -> Proposed**: Author fills in facts and open questions; placeholders are allowed only as `MODERATE` warnings while not yet accepted.
- **Proposed -> Accepted**: All six sections complete, zero `TBD`/`TODO`/`FIXME` placeholders, decision date set, invariants concrete.
- **Accepted is immutable in intent**: Fix typos or clarify links only. If the architecture changes, author a **new** ADR (`NNNN+1`) and change the old record's status to `Superseded` with an explicit link (`Superseded by [ADR-NNNN](NNNN-new-title.md)`).
- **Deprecated / Rejected**: Keep the record in history with a concise reason so future teams understand why the path is closed.

## Writing Enforceable Boundary Constraints

Compare weak guidance against agent-optimized invariants:

- **Weak (avoid):** "Keep dependencies clean and avoid tight coupling."
  - **Enforceable (prefer):** "NEVER import `infra/` or HTTP client packages inside `domain/` modules."
- **Weak (avoid):** "Handle errors reliably across retries."
  - **Enforceable (prefer):** "MUST use an explicit idempotency key on all non-GET outbound payment requests."
- **Weak (avoid):** "Store config safely."
  - **Enforceable (prefer):** "MUST NOT read runtime secrets from checked-in JSON or YAML fixtures."

Target 3 to 7 crisp rules per ADR. Link verification checks (linters, tests, or architecture scripts) where available.

## Canonical Agent-Optimized ADR Template

```markdown
# ADR-0001: <Short Imperative Decision Title>

- **Status:** Accepted
- **Date:** 2026-04-12
- **Deciders:** <team or owner roles>
- **Supersedes:** None
- **Superseded by:** None

## Context

<2-5 sentences describing the problem, constraints, and forces driving this decision.>

## Decision

<1-3 crisp active-voice sentences stating the exact chosen design.>

## Alternatives Considered

### Option A: <Chosen Option> (Selected)
- **Pros:** <concrete strengths>
- **Cons:** <accepted drawbacks>

### Option B: <Rejected Option> (Rejected)
- **Pros:** <why it was seriously considered>
- **Why rejected:** <specific trade-off, constraint, or failure mode>

## Consequences

### Positive
- <concrete benefit>

### Negative / Trade-offs
- <accepted cost, complexity, or operational obligation>

## Explicit Constraints

- MUST <enforceable positive invariant>.
- NEVER <prohibited pattern or dependency direction>.
- MUST NOT <forbidden runtime, data, or schema behavior>.
```
