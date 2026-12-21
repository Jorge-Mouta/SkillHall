---
name: architecture-decision-writer
description: Author and audit agent-optimized Architecture Decision Records (ADRs) documenting context, explicit trade-offs, rejected alternatives, consequences, and machine-readable boundary constraints ("Never do X") so humans and agents avoid architectural drift. Use when recording a significant technical decision, drafting a new ADR, superseding an older decision, or auditing an ADR directory for completeness and enforceable invariants. Do not use for writing user-facing product PRDs, documenting REST API endpoint schemas, authoring end-user tutorials, or refactoring single functions without architectural impact.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "adr,architecture,decisions,invariants,trade-offs,governance,documentation"
  status: "VERIFIED"
---

# architecture-decision-writer

Author and audit concise, durable Architecture Decision Records (ADRs) designed for both human engineers and coding agents. Capture why a choice was made, which alternatives were rejected and why, what consequences must be accepted, and explicit imperative boundary constraints ("Never do X", "Must Y") that prevent silent architectural drift.

## Inputs Expected

- Target ADR Markdown file or ADR directory path (`<target-path>`), or draft decision facts/constraints when authoring a new record or when local execution is unavailable.
- Optional ADR numbering scheme, status (`Proposed`, `Accepted`, `Deprecated`, `Superseded`, `Rejected`), decision date (`YYYY-MM-DD`), and superseded ADR reference when replacing an older record.

## Abstract Capability Contract

- `read_target`: inspect existing ADR files, index conventions, status headers, and related records without mutating files.
- `run_verifier`: execute `scripts/audit_adr_records.py` in `--dry-run` or strict mode to verify required sections, dates, placeholders, superseding links, and constraint rules.
- `propose_diff`: draft a complete agent-optimized ADR or minimal patch filling missing trade-offs, consequences, superseding links, or boundary constraints.
- `verify_state`: confirm every accepted ADR carries concrete decision dates, non-empty required sections, explicit rejected alternatives, and machine-readable invariants with zero unresolved placeholders.
- `emit_report`: emit either a completed ADR draft plus checklist or a prioritized audit verdict (`COMPLETE`, `NEEDS-REVISION`, `BLOCKED`).

## Execution Protocol

1. Load `references/adr-agent-format.md` for the `CRITICAL` / `MODERATE` / `MINOR` audit taxonomy, canonical agent-optimized ADR template, lifecycle transition rules, and boundary constraint patterns.
2. **When auditing existing ADRs**, run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_adr_records.py <target-path> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_adr_records.py <target-path> --format json`.
3. **When authoring a new ADR**, inspect existing ADRs via `read_target` to match numbering (`NNNN-kebab-title.md`), status conventions, and avoid contradicting active invariants.
4. Ensure every ADR documents all six required sections:
   - **Status** (one of `Proposed`, `Accepted`, `Deprecated`, `Superseded`, `Rejected`, `Draft`) plus decision **Date** (`YYYY-MM-DD`) and **Supersedes / Superseded by** links when applicable.
   - **Context** (forces, constraints, problem statement, non-goals).
   - **Decision** (single clear statement of what is chosen, stated actively and unambiguously).
   - **Alternatives Considered / Rejected Alternatives** (at least two realistic options with explicit rejection reasons).
   - **Consequences / Trade-offs** (both positive gains and accepted costs/risks).
   - **Explicit Constraints / Invariants** (bulleted, machine-readable `"Never do X"` / `"Must Y"` rules that future changes and agents can check deterministically).
5. Eliminate every `TBD`, `TODO`, `FIXME`, or placeholder token before marking an ADR `Accepted`.
6. Return the drafted ADR or audit report via `propose_diff` / `emit_report`, highlighting any conflict with existing accepted decisions.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt finalizing an ADR as `Accepted` instead of fabricating rationale when:

1. **Missing decision facts or trade-offs**: Context, chosen decision, or rejected-alternative rationale is not supplied — never invent fake benchmarks, team consensus, or unstated constraints.
2. **Orphaned superseded record**: An ADR marked `Superseded` lacks a link or ID pointing to the replacement ADR.
3. **Unresolved placeholders in accepted record**: An `Accepted` ADR still contains `TBD`, `TODO`, `FIXME`, or placeholder brackets inside Status, Decision, or Explicit Constraints.
4. **Contradicting active invariants**: A proposed decision violates an existing `Accepted` ADR's `"Never do X"` rule without explicitly proposing to supersede that ADR.
5. **Missing target path or scope**: Auditing is requested with neither a file/directory path nor ADR text supplied.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/adr-agent-format.md` manually against each supplied ADR, print `python scripts/audit_adr_records.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large ADR directory or small context window:** Audit one ADR file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <name> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After context compaction during multi-ADR authoring or audits, re-anchor via `read_target` on the ADR directory index, active `Accepted` invariants, and latest verifier JSON output before drafting or modifying any record.

## Output Contract

```markdown
## ADR Audit & Decision Report - <target>

### Verdict & Summary
- Verdict: `COMPLETE` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Draft or Revision Guidance
- Complete ADR text (when authoring) or targeted section additions (when auditing), preserving immutable historical records.

### Escalations & Gaps
- Any `[ESCALATE]` items, missing facts awaiting owner input, or superseded-link updates needed.
```

## Gotchas

- Never silently rewrite the Decision of an `Accepted` ADR to reverse a choice; create a new ADR and mark the older one `Superseded by ADR-NNNN`.
- Listing only the winning option under "Options Considered" defeats the record — future engineers and agents will re-propose already-rejected designs.
- Vague constraints like "keep code clean" are unenforceable; write crisp boundary rules like `"Never import adapters from domain/ modules"`.
- Keep ADRs focused on one decision per file so superseding one choice does not invalidate unrelated invariants.
