---
name: incident-postmortem-writer
description: Author and audit blameless engineering incident postmortems (.md, .json) covering executive impact summary, verified UTC chronological timeline, root cause vs contributing factors distinguishing trigger from systemic cause, detection/mitigation/recovery metrics (TTD/TTM/TTR), concrete owner- and due-date-bound action items, and strict anti-blame phrasing. Use when writing, reviewing, or gating incident postmortems and outage retrospectives. Do not use for live debugging of an active unresolved bug, planning pre-deploy rollback checklists, auditing structured service logging code, or writing public SemVer changelogs.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "incident,postmortem,blameless,sre,outage,retrospective,reliability"
  status: "VERIFIED"
---

# incident-postmortem-writer

Author and audit blameless engineering incident postmortems so every outage produces verified facts, clear systemic lessons, and accountable remediation rather than individual fault-finding.

## Inputs Expected

- Existing postmortem draft path (`.md` or `.json`), or raw incident notes, UTC event timestamps, impact metrics, and proposed remediation items.
- Optional severity level (`SEV-1`–`SEV-4`) and affected services when drafting a new postmortem.
- Optional stakeholder scope (internal engineering vs leadership summary).

## Abstract Capability Contract

- `read_target`: inspect the postmortem draft, timeline records, root-cause narrative, metrics, and action-item table without mutating source files.
- `run_verifier`: execute `scripts/audit_incident_postmortem.py` offline in `--dry-run` or strict mode to collect deterministic completeness and blame-hygiene findings.
- `analyze_content`: distinguish the immediate trigger from systemic contributing factors and verify TTD/TTM/TTR calculations against timeline timestamps.
- `propose_diff`: draft blameless rewrites, missing UTC timeline anchors, and owner-/due-date-bound action items.
- `verify_state`: confirm verifier JSON counts, exit code, and zero unresolved placeholders before marking a postmortem ready.
- `emit_report`: output either a complete blameless postmortem or an audit verdict (`COMPLETE`, `NEEDS-REVISION`, `BLOCKED`) with prioritized fixes.

## Execution Protocol

1. Load `references/blameless-postmortem-guide.md` for required sections, UTC timeline conventions, trigger-vs-systemic analysis, TTD/TTM/TTR formulas, and the anti-blame rewrite table.
2. When auditing an existing `.md` or `.json` draft, run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_incident_postmortem.py <postmortem-file> --dry-run --format json`
   - To enforce a non-zero exit gate when `CRITICAL` defects remain, run without `--dry-run`: `python scripts/audit_incident_postmortem.py <postmortem-file> --format json`.
3. Verify required structural sections and completeness:
   - **Impact / Summary**: affected services, user-visible symptoms, duration, and blast radius.
   - **Timeline**: chronological events using explicit UTC timestamps (`HH:MM UTC`, `HH:MMZ`, or `+00:00`).
   - **Root Cause & Contributing Factors**: separate the immediate trigger event from underlying systemic gaps, detection blind spots, or guardrail failures.
   - **Action Items**: every follow-up task must include a concrete owner (`@handle` or team) and either an explicit target date (`YYYY-MM-DD`) or priority (`P0`–`P3`).
4. Scan for anti-blame and placeholder defects:
   - Replace individual-fault phrasing (such as blaming human error, negligence, or forgetting a step) with system-centered phrasing explaining what allowed the failure and what guardrail was absent.
   - Resolve or escalate every `TBD`, `TODO`, `FIXME`, or `<insert ...>` placeholder before sign-off.
5. Check reliability metrics (`TTD`, `TTM`, `TTR`) against the UTC timeline:
   - `TTD` = detection time − incident start time.
   - `TTM` = mitigation time − incident start time.
   - `TTR` = full recovery time − incident start time.
6. Re-verify the updated draft with `scripts/audit_incident_postmortem.py` before publishing or escalating remaining unknowns.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt publication readiness instead of inventing facts when:

1. **Missing incident evidence**: No postmortem draft, timeline notes, or outage summary is supplied.
2. **Active unresolved incident**: The incident is still ongoing or unmitigated; route responders to live incident triage rather than writing a closed postmortem.
3. **Fabricated timestamps or metrics**: Exact UTC timestamps, customer impact counts, or TTD/TTM/TTR durations are missing from the source evidence; never invent numbers to silence placeholders.
4. **Unassigned critical action items**: Mitigation or preventive action items lack a confirmed owner or target date/priority.
5. **Multi-pass edit drift**: After context compaction or interrupted revisions, stop publishing edits until the draft and latest verifier JSON output are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Audit manually using `references/blameless-postmortem-guide.md`, print `python scripts/audit_incident_postmortem.py <postmortem-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Fragmented notes or small context window:** Process one section per pass (Summary -> Timeline -> Root Cause -> Action Items) and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <section-or-line> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state, re-read the active postmortem file via `read_target`, verify the latest verifier JSON findings on disk via `verify_state`, and resume only after confirming timeline timestamps and owner assignments match the file.

## Output Contract

```markdown
## Incident Postmortem Audit - <incident-id-or-file>

### Verdict & Summary
- Verdict: `COMPLETE` | `NEEDS-REVISION` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Proposed Blameless Revisions
- Concrete section additions, UTC timeline fixes, anti-blame rewrites, and owner/date-bound action items.

### Escalations & Gaps
- Any `[ESCALATE]` items, missing UTC timestamps, or unconfirmed owners awaiting sign-off.
```

## Gotchas

- Listing "human error" as root cause stops investigation too early; always ask which tooling, alert, runbook, or guardrail allowed a single action to cause an outage.
- Local wall-clock timestamps without `UTC`, `Z`, or `+00:00` create silent ordering bugs across distributed teams and cloud logs.
- Computing `TTR` from alert time instead of incident start time understates customer-facing downtime; anchor `TTD`, `TTM`, and `TTR` to verified incident start unless explicitly labeled otherwise.
- Action items phrased as "be more careful next time" cannot be verified or completed; replace them with automated checks, alerts, runbooks, or architectural safeguards.
