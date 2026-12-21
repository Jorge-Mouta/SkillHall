---
name: workflow-automation-auditor
description: Audit exported workflow automation definitions (n8n JSON workflows, webhook orchestration configs, .json and .yaml automation graphs) for production hazards including unauthenticated webhook triggers, infinite cycle or loop edges without iteration caps, missing error or fallback branches, inline hardcoded credentials inside node parameters, disabled TLS validation, and HTTP nodes missing timeouts or retry backoff. Use when reviewing automation exports before production activation. Do not use for auditing GitHub Actions CI YAML workflows, auditing Python ETL batch scripts, auditing Home Assistant smart-home YAML, or designing REST OpenAPI contracts.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "workflow,automation,n8n,webhooks,orchestration,reliability"
  status: "VERIFIED"
---

# workflow-automation-auditor

Audit exported workflow automation graphs (`n8n` JSON, generic webhook orchestration JSON/YAML) before production activation so triggers are authenticated, cycles are strictly bounded, credentials stay in secret stores, TLS checks stay enabled, and HTTP steps carry timeouts, retries, and error-handling branches.

## Inputs Expected

- Target workflow file or directory path (`<target>`), containing `.json`, `.yaml`, or `.yml` automation definitions.
- Optional environment context: whether a workflow runs behind an authenticated reverse proxy, expected retry policy, and designated error-notification workflow ID.
- Optional workflow definition pasted inline when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate exported workflow files (`.json`, `.yaml`, `.yml`) under `<target>` while ignoring caches and build directories.
- `read_target`: inspect trigger nodes, connection graphs, node `parameters`/`config`, TLS options, timeouts, retry policies, and error-routing settings.
- `search_corpus`: locate referenced error workflows, shared credential aliases, and upstream webhook ingress rules.
- `run_verifier`: execute `scripts/audit_workflow_automation.py` in `--dry-run` or strict mode to collect deterministic findings.
- `propose_diff`: emit minimal hardening patches (webhook auth, credential references, loop caps, TLS restore, timeouts, error workflow wiring).
- `verify_state`: re-run the verifier after edits and confirm raw JSON findings match disk state.
- `emit_report`: output a prioritized safety verdict (`SAFE`, `NEEDS-HARDENING`, `BLOCKED`) with node-referenced fixes.

## Execution Protocol

1. Load `references/workflow-automation-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, cycle-guard criteria, inline credential patterns, and supported graph schemas.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_workflow_automation.py <target> --dry-run --format json`
   - Pass `--ignore <csv>` only when non-workflow fixture or build directories should be skipped.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or local checks, re-run without `--dry-run`: `python scripts/audit_workflow_automation.py <target> --format json`.
3. Inspect high-risk ingress and credential boundaries via `read_target`:
   - Confirm every webhook trigger node requires explicit authentication (header token, HMAC signature, basic auth, or JWT) instead of `"none"`.
   - Confirm zero hardcoded bearer tokens, passwords, or API keys appear inside node `parameters`, headers, or query configs; move them to managed credentials or runtime expressions.
   - Confirm zero disabled TLS validation flags (`allowUnauthorizedCerts: true`, `ignoreSslErrors: true`, `rejectUnauthorized: false`).
4. Verify graph termination and loop safety:
   - Inspect every cycle or self-loop detected in node `connections` or `next`/`transitions`.
   - Require an explicit loop/batch/iteration guard (`maxIterations`, `batchSize`, `limit`, `maxLoops`) on every cycle.
5. Verify resilience and failure observability:
   - Confirm an error workflow (`settings.errorWorkflow` / `on_error`) or node-level `onError` / `continueOnFail` fallback covers actionable steps.
   - Confirm HTTP request nodes configure finite `timeout` values and bounded retry backoff (`retryOnFail`, `maxTries`, `waitBetweenTries`).
6. Emit prioritized remediations without exposing full raw secret values in the report (redact middle characters when referencing detected tokens).

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt activation approval when:

1. **Missing or ambiguous target**: No workflow file, directory, or definition payload was supplied, or `<target>` does not exist.
2. **Hardcoded live secret detected**: Inline API keys, bearer tokens, or passwords are present inside exported JSON/YAML. Never echo the full secret value; redact it and require immediate rotation plus migration to a credential vault before activation.
3. **Unauthenticated public webhook waiver**: Request asks to approve or ignore `authentication: "none"` on a webhook trigger without documented upstream gateway authentication evidence.
4. **Unbounded production cycle**: Workflow contains a graph cycle without an explicit max-iteration guard; block activation until termination bounds are proven.
5. **Multi-workflow audit drift**: During multi-file hardening or after context compaction, stop before proposing further changes until verifier state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/workflow-automation-rules.md` manually against the pasted JSON/YAML, print `python scripts/audit_workflow_automation.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large workflow bundle or small context window:** Audit one workflow file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file:node> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After compaction or lost session state during multi-file hardening, re-anchor via `read_target` on the active workflow files and latest verifier JSON output on disk, and re-run `verify_state` before emitting further edits.

## Output Contract

```markdown
## Workflow Automation Audit - <target>

### Verdict & Summary
- Verdict: `SAFE` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | workflows=<n> | nodes=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File / Node | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Hardening Plan
1. **Immediate blockers**: enable webhook auth, rotate and remove inline secrets, restore TLS validation, cap cycles.
2. **Resilience & observability**: configure error workflow / fallback branches and finite HTTP timeouts.
3. **Retry hygiene**: enable bounded retry backoff on transient HTTP errors.

### Escalations & Gaps
- Any `[ESCALATE]` items, redacted secret rotation reminders, or unverified external gateway rules.
```

## Gotchas

- Never print raw hardcoded tokens copied from node `parameters` into reports or PR comments; always redact them and flag rotation.
- Some `n8n` exports omit `authentication` entirely on Webhook nodes, which defaults to unauthenticated public ingress—treat omitted auth the same as `"none"`.
- A `SplitInBatches` or loop node without a bounded batch cap or stop condition still risks runaway execution when upstream APIs return duplicate cursor pages.
- Checking `continueOnFail: true` alone hides failures silently unless paired with an error branch, dead-letter queue, or `settings.errorWorkflow`.
