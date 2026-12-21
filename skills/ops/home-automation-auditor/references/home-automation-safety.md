# Home Automation Safety Rules

Reference taxonomy, detection rules, and remediation checklist for `home-automation-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Credential and !secret Hygiene](#credential-and-secret-hygiene)
- [Feedback-Loop Prevention](#feedback-loop-prevention)
- [Safety-Domain Targeting Rules](#safety-domain-targeting-rules)
- [Wait Timeouts, Deprecated Syntax, and Metadata](#wait-timeouts-deprecated-syntax-and-metadata)
- [Remediation Checklist](#remediation-checklist)

## Severity Taxonomy

| Severity | Code | Meaning | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `HARDCODED_SECRET` | Credential, token, password, API key, bearer value, or webhook URL written literally instead of `!secret`. | Block deploy; redact value in report, move to `secrets.yaml` via `!secret`, and rotate exposed credential. |
| `CRITICAL` | `UNSAFE_ALL_TARGET` | `entity_id: all` (or list containing `all`) used on a safety-sensitive domain (`lock`, `alarm_control_panel`, `cover`). | Block deploy; replace with explicit, reviewed entity IDs. |
| `CRITICAL` | `SELF_TRIGGER_LOOP` | Automation trigger entity matches an entity mutated by its own action without both `mode: single` and a guard `condition`. | Block deploy; add `mode: single`, guard condition, or trigger on a distinct attribute/state. |
| `CRITICAL` | `DUPLICATE_AUTOMATION_ID` | Two or more automations share the same `id` string across the audited file(s). | Block deploy; assign unique IDs so UI edits and traces stay unambiguous. |
| `MODERATE` | `WAIT_WITHOUT_TIMEOUT` | `wait_for_trigger` step omits `timeout:`, risking indefinitely hung automation runs. | Add an explicit bounded `timeout` and optional `continue_on_timeout` handling. |
| `MINOR` | `DEPRECATED_SERVICE_SYNTAX` | Legacy `service:` key used inside automation actions instead of modern `action:` syntax. | Migrate `service:` to `action:` during routine config maintenance. |
| `MINOR` | `MISSING_ALIAS` | Automation block lacks a non-empty `alias:` description. | Add a clear, descriptive `alias` for logs and trace debugging. |

## Credential and !secret Hygiene

- **Move literals out of config:** Store passwords, API keys, access tokens, client secrets, bearer headers, and third-party webhook URLs in Home Assistant's local secrets store and reference them via `!secret <key_name>`.
- **Allowed non-literal forms:** `!secret ...`, `!input ...` (blueprint inputs), Jinja templates (`{{ ... }}`), and empty/boolean/null placeholders are not flagged as hardcoded literals.
- **High-risk keys audited:** `password`, `api_key`, `access_token`, `auth_token`, `client_secret`, `bearer_token`, `webhook_url`, `webhook`, `token`, `secret`, `authorization`.
- **Webhook URL patterns:** Direct Slack, Discord, and Telegram bot webhook URLs are flagged even under generic keys like `url:`.
- **Redaction discipline:** Never include raw secret values in audit outputs, issue descriptions, or proposed patches. Report only file path, line number, and key name.

## Feedback-Loop Prevention

A self-trigger feedback loop occurs when an automation listens to an entity (e.g., `light.hallway`, `switch.pump`, `climate.living_room`) and mutates that same entity in its action sequence.

- **Risk modes:**
  - `mode: restart` or `mode: parallel` on a self-referencing entity can spin continuously or flood the controller event bus.
  - Omitting a `condition:` guard allows every state change (including the automation's own write) to re-enter the action sequence.
- **Safe remediation pattern:**
  1. Set `mode: single` explicitly so overlapping triggers are dropped cleanly.
  2. Add a guard `condition:` checking the target state or `context` / `trigger.from_state` so self-caused writes exit immediately.
  3. Prefer triggering on an upstream sensor or explicit event instead of the actuator being mutated.

## Safety-Domain Targeting Rules

The following domains carry direct physical security or access-control consequences:

- `lock` (doors, deadbolts, smart latches)
- `alarm_control_panel` (security arming/disarming)
- `cover` (garage doors, gates, shutters)

Rules:

- **Never use `entity_id: all` on safety domains.** Adding a new lock, gate, or garage cover later automatically brings it into scope of an `all` action.
- List explicit entity IDs and keep unlocking/disarming behind explicit presence, confirmation, or arming guards.
- Note that `search_corpus` should verify indirect `group.*`, `scene.*`, or `script.*` targets because static single-file analysis cannot expand external YAML groups automatically.

## Wait Timeouts, Deprecated Syntax, and Metadata

- **`wait_for_trigger` without `timeout`:** Always specify `timeout: "00:05:00"` (or an appropriate bounded duration) and decide `continue_on_timeout: false` so stalled sensors do not leave automations stuck indefinitely.
- **Unbounded `delay` review:** Manually double-check long `delay:` steps (hours or templated durations), as Home Assistant restarts cancel in-flight delays.
- **Deprecated `service:` syntax:** Newer Home Assistant versions favor `action:` over `service:` inside automation action steps. Migrate opportunistically when touching an automation.
- **Unique `id` and clear `alias`:**
  - Every automation should have a globally unique `id:` for trace logs and UI correlation.
  - Every automation should have a concise, human-readable `alias:` describing what triggers it and what it does.

## Remediation Checklist

1. Run `python scripts/audit_home_automation.py <target> --dry-run --format json` and record baseline counts.
2. Rotate any credential flagged by `HARDCODED_SECRET` and replace literal values with `!secret`.
3. Replace `entity_id: all` on `lock`, `alarm_control_panel`, and `cover` actions with explicit entity IDs.
4. Break `SELF_TRIGGER_LOOP` hazards by setting `mode: single` and adding a guard `condition:`.
5. Deduplicate any `DUPLICATE_AUTOMATION_ID` entries.
6. Add bounded `timeout:` values to `wait_for_trigger` steps, modernize `service:` to `action:`, and fill missing `alias:` fields.
7. Re-run `python scripts/audit_home_automation.py <target> --format json` to verify exit code `0` and `critical=0` before reloading automations.
