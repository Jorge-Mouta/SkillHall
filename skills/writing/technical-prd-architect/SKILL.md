---
name: technical-prd-architect
description: Turn rough product or feature ideas into concise, engineering-ready Product Requirements Documents (PRDs) with crisp problem statements, quantified goals and success metrics, explicit Non-Goals, user flows, testable acceptance criteria, edge-case and failure modes, rollout metrics, and resolved open questions. Use when drafting a new feature PRD, tightening an ambiguous spec before engineering kickoff, or auditing a Markdown or JSON PRD for missing sections, TBD placeholders, and unmeasurable targets. Do not use for writing low-level code module designs or ADRs, editing philosophical essays, drafting public Show HN launch posts, or generating SemVer git changelogs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "prd,product,requirements,acceptance-criteria,planning,writing"
  status: "VERIFIED"
---

# technical-prd-architect

Convert rough feature ideas into sharp, engineering-ready Product Requirements Documents (PRDs) that answer *why*, *for whom*, *what is excluded*, and *how completion is verified* without bloated prose or vague placeholders.

## Inputs Expected

- Rough product brief, user problem notes, or an existing Markdown/JSON PRD file path (`<target>`).
- Optional constraints: target persona, launch milestone, telemetry baseline, known technical boundaries, or regulatory limits.
- Optional stakeholder list for confirming unresolved business or scope questions.

## Abstract Capability Contract

- `read_target`: inspect the existing PRD draft, notes, or brief for problem framing, metrics, flows, and open questions.
- `run_verifier`: execute `scripts/audit_technical_prd.py` in `--dry-run` or strict mode to detect missing sections, `TBD`/`TODO` placeholders, and vague unmeasurable metrics.
- `propose_diff`: draft or tighten the PRD Markdown/JSON document with concrete Non-Goals, testable acceptance criteria, edge cases, and quantified targets.
- `verify_state`: confirm the updated PRD passes `audit_technical_prd.py` with zero unresolved `CRITICAL` findings and inspect raw JSON output.
- `emit_report`: deliver the engineering-ready PRD (or prioritized audit verdict: `READY`, `NEEDS-REFINEMENT`, `BLOCKED`).

## Execution Protocol

1. Load `references/technical-prd-template.md` for the severity taxonomy, required PRD anatomy, measurable metric rules, testable acceptance-criteria format, and annotated template.
2. When auditing or revising an existing PRD file, run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_technical_prd.py <target> --dry-run --format json`
   - To enforce a non-zero exit gate on `CRITICAL` gaps in CI or pre-kickoff review, re-run without `--dry-run`: `python scripts/audit_technical_prd.py <target> --format json`.
3. Establish scope discipline before writing requirements:
   - **Problem & Context (`CRITICAL`):** State who experiences the problem, how it hurts today, and concrete evidence (never start with a solution pitch alone).
   - **Goals & Success Metrics (`MODERATE`):** Pair every goal with a measurable baseline, target number/percentage, and measurement window. Reject qualitative filler (`better`, `faster`, `seamless`, `improve`) without numeric thresholds.
   - **Explicit Non-Goals (`CRITICAL`):** List at least 2 concrete adjacent features or capabilities deliberately excluded from this release to prevent scope creep.
4. Author engineering-ready specification sections:
   - **User Flows / Requirements (`MODERATE`):** Write ordered happy-path flows and core system behaviors concisely.
   - **Acceptance Criteria (`CRITICAL`):** Express each criterion as a testable condition (e.g., Given/When/Then or verifiable pass/fail checklist) covering both success and error paths.
   - **Edge Cases & Failure Modes (`MODERATE`):** Address empty states, timeouts, permissions, partial failures, rollback behavior, and migration/compatibility impacts.
   - **Rollout & Open Questions (`MINOR`):** Define phased rollout gates, monitoring metrics, and resolve open questions (recording owner + decision + date instead of leaving `TBD`/`TODO`).
5. Re-run `scripts/audit_technical_prd.py <target> --format json` after drafting or editing to confirm zero `CRITICAL` blockers remain.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt finalizing the PRD as `READY` instead of inventing facts when:

1. **Missing problem statement or user intent**: No product idea, user problem, or target PRD content is supplied.
2. **Fabricated metrics or baselines**: Never invent revenue figures, customer counts, latency baselines, or conversion targets. Ask the stakeholder for real numbers or mark the metric as requiring stakeholder input and block `READY` status.
3. **Unresolved product/scope decision**: Conflicting stakeholder requirements, unapproved pricing/legal terms, or unresolved `TBD`/`TODO` items affecting acceptance criteria require explicit human decisions.
4. **Misrouted deliverable**: Requests asking for low-level class/module architecture designs, ADRs, philosophical essays, public launch posts, or SemVer changelogs should be halted and redirected to the appropriate workflow.
5. **Context drift during multi-section edits**: After context compaction or multi-round revisions, re-anchor against the active PRD file and latest verifier output before declaring completion.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/technical-prd-template.md` manually against the provided PRD text, print `python scripts/audit_technical_prd.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or long draft:** Audit one section at a time and emit compact lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | SECTION: <name> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-anchor via `read_target` on the active PRD file and latest verifier JSON output, then confirm active blockers via `verify_state` before finalizing edits.

## Output Contract

```markdown
## Technical PRD Review - <title-or-target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-REFINEMENT` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings (when auditing an existing draft)
| Severity | Code | Path | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Engineering-Ready PRD
- **Problem & Context**
- **Goals & Success Metrics** (quantified targets + window)
- **Explicit Non-Goals**
- **User Flows & Functional Requirements**
- **Acceptance Criteria** (testable pass/fail)
- **Edge Cases & Failure Modes**
- **Rollout Plan & Monitoring**
- **Open Questions** (resolved or escalated)

### Escalations & Gaps
- Any `[ESCALATE]` items, missing stakeholder baselines, or deferred decisions.
```

## Gotchas

- Describing only the solution ("add a bulk export button") without stating the underlying user problem produces unprioritizable PRDs.
- Skipping Explicit Non-Goals invites silent scope expansion during sprint execution and code review.
- "Improve onboarding speed" or "seamless UX" cannot be verified at launch; always attach a concrete metric, target, and observation window.
- Leaving `TBD` or `TODO` inside acceptance criteria pushes product decisions onto engineers mid-implementation.
- Do not pack low-level database schemas, function signatures, or class hierarchies into a PRD; keep it focused on verifiable behavior and hand implementation design to an ADR or technical design doc.
