---
name: home-automation-auditor
description: "Audit Home Assistant and smart-home YAML automations (automations.yaml, configuration.yaml, blueprints) for reliability and safety defects including hardcoded passwords, API tokens, or webhooks instead of !secret, infinite trigger-action feedback loops, missing id or alias fields, unbounded wait_for_trigger or delay steps without timeouts, deprecated service syntax, and broad entity_id: all targets on safety-sensitive domains (lock, alarm_control_panel, cover). Use when reviewing Home Assistant configs or gating smart-home YAML changes. Do not use for auditing cloud n8n business webhook workflows, auditing Kubernetes cluster manifests, auditing Terraform cloud state, or scanning general web application source code."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "home-assistant,smart-home,yaml,automation,safety,iot,audit"
  status: "VERIFIED"
---

# home-automation-auditor

Audit Home Assistant and smart-home YAML automation files for safety hazards, credential leaks, infinite loops, and reliability bugs before deploying changes to a live home controller. Produce a deterministic, redacted, read-only report prioritizing physical-safety and feedback-loop defects.

## Inputs Expected

- Target Home Assistant `.yaml` / `.yml` file or config directory (`<target>`, e.g. `automations.yaml`, `configuration.yaml`, or `blueprints/`).
- Optional context specifying whether an automation intentionally manages safety domains (`lock`, `alarm_control_panel`, `cover`) or receives `!input` blueprint parameters.

## Abstract Capability Contract

- `list_workspace`: locate Home Assistant YAML files and blueprints without modifying controller configs.
- `read_target`: inspect automation triggers, conditions, actions, `mode`, target entities, and `!secret` usage.
- `search_corpus`: trace referenced scripts, groups, scenes, and helper entities across sibling YAML files before concluding a target or condition is safe.
- `run_verifier`: execute `scripts/audit_home_automation.py` in `--dry-run` or strict mode to collect deterministic offline findings.
- `propose_diff`: emit minimal YAML remediation patches (redacting any discovered literal credential) without overwriting live configs automatically.
- `verify_state`: confirm raw verifier JSON output and re-run after approved edits.
- `emit_report`: output a prioritized safety verdict (`SAFE`, `NEEDS-FIX`, `BLOCKED`) with file and line references.

## Execution Protocol

1. Load `references/home-automation-safety.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, `!secret` rules, feedback-loop analysis, and safety-domain targeting guidelines.
2. Run the deterministic read-only verifier via `run_verifier`:
   - `python scripts/audit_home_automation.py <target> --dry-run --format json`
   - Use `--format text` for compact terminal triage.
   - To enforce a non-zero exit gate on `CRITICAL` defects in CI or pre-reload checks, re-run without `--dry-run`: `python scripts/audit_home_automation.py <target> --format json`.
3. Inspect `CRITICAL` safety and security blockers first:
   - Hardcoded credentials, tokens, or webhook URLs (`HARDCODED_SECRET`) missing `!secret` indirection. Always redact literal secret values in your report.
   - Broad `entity_id: all` targets (`UNSAFE_ALL_TARGET`) on `lock`, `alarm_control_panel`, or `cover` domains.
   - Self-trigger feedback loops (`SELF_TRIGGER_LOOP`) where a `trigger` entity matches a mutated `action` entity without `mode: single` and a guard `condition`.
   - Duplicate automation IDs (`DUPLICATE_AUTOMATION_ID`) causing reloads or UI editors to collide.
4. Review `MODERATE` and `MINOR` reliability findings:
   - `wait_for_trigger` steps missing `timeout` (`WAIT_WITHOUT_TIMEOUT`).
   - Legacy `service:` syntax (`DEPRECATED_SERVICE_SYNTAX`) instead of modern `action:`.
   - Automations missing a descriptive `alias` (`MISSING_ALIAS`).
5. Use `search_corpus` to confirm whether indirect targets (scenes, groups, scripts, `!include` files) expand onto safety-sensitive entities before signing off.
6. Emit minimal YAML fix proposals and recommend rotating any exposed credential or webhook URL.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt changes instead of guessing when:

1. **Missing or unparseable YAML target**: No file path, directory, or YAML snippet is supplied.
2. **Physical-safety automation change**: Any proposed edit alters `lock`, `alarm_control_panel`, `cover`, or alarm/hazard shutoff logic without explicit human review and physical fallback confirmation.
3. **Exposed live credential**: A hardcoded password, API token, or webhook URL is found; never echo the full secret value in output—redact it, block approval, and require rotation alongside `!secret` migration.
4. **Opaque external targets**: Actions call scripts, groups, templates, or `!include` files outside the inspected directory that may indirectly actuate safety-sensitive entities.
5. **Context or multi-file drift**: During multi-file config audits or after context compaction, stop before proposing edits until file state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/home-automation-safety.md` manually against the supplied YAML, print `python scripts/audit_home_automation.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large config folder:** Audit one YAML file or automation block per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file:line> | DETAIL: <redacted evidence> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state during a multi-file Home Assistant audit, re-anchor via `read_target` on the active YAML files and `!include` topology, and re-run `verify_state` on the latest verifier JSON output before emitting further diffs.

## Output Contract

```markdown
## Home Automation Audit - <target>

### Verdict & Summary
- Verdict: `SAFE` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | automations=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence (Redacted) | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Unblock CRITICAL safety & secret issues**: move literals to `!secret` and rotate, remove `entity_id: all` on safety domains, break self-trigger loops, deduplicate IDs.
2. **Fix reliability defects**: add `timeout` to `wait_for_trigger` steps, modernize `service:` to `action:`, add missing `alias`.
3. **Verify before reload**: re-run verifier and confirm safe physical-device behavior.

### Escalations & Gaps
- Any `[ESCALATE]` items, credential rotations required, or uninspected `!include`/script targets.
```

## Gotchas

- `mode: single` alone suppresses concurrent runs, not necessarily repeated trigger-on-state-change oscillation; pair it with an explicit `condition:` guard when an automation watches the same entity it mutates.
- Never paste discovered tokens, passwords, or webhook URLs verbatim into reports, commit messages, or diff previews—redact values and cite only file, line, and key name.
- `entity_id: all` inside `lock`, `alarm_control_panel`, or `cover` actions can unexpectedly unlock every door or open every garage/blind, including newly paired devices.
- Both legacy keys (`trigger`, `action`, `service`) and newer Home Assistant plural/modern keys (`triggers`, `actions`, `action`) appear in mixed configs; check both forms.
