---
name: support-triage-designer
description: Design and audit customer-support triage playbooks and automated support-agent routing specs (.json, .yaml, .md) for safe autonomous resolution, including intent taxonomy with fallback routing, confidence thresholds for auto-reply versus draft-for-review, numeric refund and credit caps, mandatory human-escalation triggers, and response SLA bounds. Use when designing support automation workflows, reviewing AI ticket-routing configs, or gating support playbooks before launch. Do not use for writing marketing cold-email sequences, auditing backend payment webhook code, auditing LLM prompt-injection defenses in code, or authoring technical incident postmortems.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "support,triage,routing,escalation,sla,automation,playbook"
  status: "VERIFIED"
---

# support-triage-designer

Design and audit customer-support triage playbooks and automated routing specs so autonomous replies stay bounded, predictable, and safely escalated to humans when risk is high. Produce deterministic findings before authorizing auto-send or autonomous refund/credit actions.

## Inputs Expected

- Target support routing spec or playbook path (`<target-path>`), such as a `.json`, `.yaml`/`.yml`, or `.md` file or directory.
- Optional custom minimum auto-send confidence threshold (`--min-confidence`, default `0.80`).
- Optional business constraints (refund tiers, VIP segments, support hours, escalation queues) when designing a new playbook from scratch.

## Abstract Capability Contract

- `read_target`: inspect support routing specs, intent definitions, escalation rules, refund policies, and SLA tables.
- `run_verifier`: execute `scripts/audit_support_playbook.py` in `--dry-run` or strict mode to detect missing guardrails deterministically.
- `search_corpus`: locate referenced escalation queues, fallback routes, and duplicate or conflicting intent rules across companion playbook files.
- `propose_diff`: draft minimal, explicit routing rules, numeric caps, confidence gates, and SLA targets without bypassing human approvals.
- `verify_state`: confirm target files, raw verifier JSON output, and absence of placeholders or uncapped actions after edits.
- `emit_report`: emit a clear readiness verdict (`READY`, `NEEDS-GUARDRAILS`, `BLOCKED`) with prioritized findings and remediation steps.

## Execution Protocol

1. Load `references/support-triage-guardrails.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, mandatory human-escalation matrix, refund cap tiers, confidence bands, and SLA defaults.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_support_playbook.py <target-path> --dry-run --format json`
   - Pass `--min-confidence <float>` (default `0.80`) only when policy mandates a stricter auto-send threshold.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or launch checks, re-run without `--dry-run`: `python scripts/audit_support_playbook.py <target-path> --format json`.
3. Verify mandatory human-escalation coverage via `read_target` and `search_corpus`:
   - Legal threats, regulatory inquiries, security or breach reports, and payment disputes or chargebacks must route directly to human queues without autonomous resolution.
   - VIP and churn-risk accounts must have an explicit retention or senior-support escalation path.
4. Verify autonomous action bounds and confidence gating:
   - Confirm autonomous refund or credit actions declare an explicit finite numeric ceiling (such as `max_refund_amount` or dollar cap per ticket); never allow uncapped or null limits.
   - Confirm auto-send or auto-reply actions require an explicit numeric confidence threshold (`>= 0.80`), with lower-confidence tickets routed to draft-for-review or human triage.
5. Verify routing completeness and operational readiness:
   - Confirm an explicit fallback or unknown-intent route catches unclassified tickets.
   - Confirm response SLA targets exist for standard and escalated priorities, and zero placeholder markers (`TBD`, `TODO`, `FIXME`) remain.
6. Emit minimal remediation diffs (`propose_diff`) when requested, then re-run `scripts/audit_support_playbook.py` to confirm `verify_state`.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt launch approval instead of guessing when:

1. **Missing or unreadable target**: No routing spec, playbook path, or inline policy text is supplied, or the target cannot be parsed.
2. **Uncapped financial authority**: Request asks to enable autonomous refunds, credits, or account compensations without an explicit numeric ceiling approved by operations or finance.
3. **Bypassing high-risk human handoff**: Request asks to auto-resolve or suppress human escalation for legal threats, security/breach disclosures, or payment disputes/chargebacks.
4. **Auto-send below threshold floor**: Request asks to enable unreviewed auto-reply without a confidence threshold or below the approved `0.80` floor without documented risk sign-off.
5. **Multi-file state drift**: During multi-file playbook edits or after context compaction, stop issuing launch verdicts until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Audit manually against `references/support-triage-guardrails.md`, print `python scripts/audit_support_playbook.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large multi-file support repo or tight context:** Audit one playbook or routing file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <relpath> | ACTION: <minimal guardrail fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted edits on a multi-file triage spec, re-anchor via `read_target` on the active routing files and latest verifier JSON output on disk via `verify_state` before proposing further changes or issuing a readiness verdict.

## Output Contract

```markdown
## Support Triage Audit - <target>

### Verdict & Summary
- Verdict: `READY` | `NEEDS-GUARDRAILS` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File | Evidence | Required Guardrail |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Blocking guardrails (`CRITICAL`)**: escalation triggers, numeric refund/credit caps, auto-send confidence floor, and placeholder removal.
2. **Operational bounds (`MODERATE`)**: fallback/unknown intent route, SLA response targets, and VIP/churn routing.
3. **Hardening (`MINOR`)**: draft-for-review handoff clarity and queue ownership tags.

### Escalations & Gaps
- Any `[ESCALATE]` items, unapproved financial limits, or skipped checks.
```

## Gotchas

- Setting `auto_send: false` (draft-only mode) is safe without a confidence threshold; apply the `>= 0.80` floor only when autonomous replies can reach customers unreviewed.
- A numeric cap of `0` disables autonomous refunds and is safe; `null`, `"unlimited"`, or an omitted cap field when auto-refund is enabled is a critical exposure.
- Matching `"legal"` only inside an FAQ description is not an escalation rule; verify the intent explicitly routes to a human queue or escalation handoff.
- Re-check SLA bounds for both business hours and urgent security/dispute queues so high-severity tickets do not sit behind standard backlog timers.
