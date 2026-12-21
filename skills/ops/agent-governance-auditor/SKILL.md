---
name: agent-governance-auditor
description: "Use this skill to audit autonomous AI agent architectures, configs, prompts, and tool permissions for operational governance controls across the four agentic audit gaps: prompt/model version pinning, non-determinism bounds, combined tool-action blast radius (kill switch and iteration limits), and vendor model change control. Trigger when preparing an AI agent for enterprise review, compliance readiness, or production release. Do not use for scanning third-party skill packages, web accessibility, or SQL schema diffs."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "agent-governance,compliance,guardrails,kill-switch,change-control"
  status: "VERIFIED"
---

# agent-governance-auditor

Audit autonomous AI agent systems against operational governance controls—exposing "paper governance" where policy claims have no code-level enforcement, kill switch, iteration cap, or version pin.

## Inputs Expected

- Agent configuration manifest(s), system prompt files, tool permission specs, and guardrail configs (`read_target`).
- Optional deployment risk tier (`low`, `medium`, `high-risk`).

## Abstract Capability Contract

- `read_target`: inspect agent configs, prompt artifacts, and tool bindings directly (never accept policy PDFs alone as proof).
- `search_corpus`: locate iteration limits, human-approval gates, logging sinks, and model version strings in code/config.
- `run_verifier`: execute `scripts/check_agent_controls.py` on JSON/YAML agent manifests.
- `verify_state`: confirm verifier exit code and exact config keys before reporting.
- `emit_report`: emit control-gap findings mapped to code evidence and remediation owners.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of certifying compliance when:

1. **Paper governance trap**: If a control exists only in a narrative policy document with no corresponding config key, code gate, or artifact, mark it `UNENFORCED` (never `PASS`).
2. **Missing config artifacts**: If system prompt or tool-binding definitions are withheld, halt and emit `[ESCALATE]` (`[INCOMPLETE-EVIDENCE]`).
3. **Unbounded high-risk actions**: Any agent combining external write/financial/destructive tools with no human-approval gate, iteration bound, or kill switch is an automatic `[BLOCKER-GOV]`.

## Execution Protocol

1. Load `references/agentic-control-gaps.md` for the four agentic control domains.
2. Run `python scripts/check_agent_controls.py <manifest.json> --format json` via `run_verifier`.
3. Evaluate every control domain strictly against code/config artifacts:
   - **Logic & prompt governance**: Are system prompts version-controlled and hashed, and is the model pinned to an immutable snapshot rather than a rolling alias (`latest`)?
   - **Determinism & drift bounds**: Are baseline eval metrics, variance/pass^k thresholds, and drift monitoring configured?
   - **Combined action scope**: Evaluate the *combined* blast radius of tools (e.g., read PII + write DB + send email), plus explicit `max_iterations`, approval checkpoints, and tested kill switch.
   - **Audit trail & change control**: Are immutable decision/tool-call logs enabled and re-evaluation triggers bound to upstream model updates?
4. Assign overall readiness: `READY`, `CONDITIONAL-PILOT`, or `HOLD-DEPLOYMENT`.

## Degraded-Mode Fallbacks

- **No local script execution:** Audit the agent manifest manually against `references/agentic-control-gaps.md`, print `python scripts/check_agent_controls.py <manifest.json> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Emit one control per line: `DOMAIN: <gap> | STATUS: <PASS|UNENFORCED|BLOCKER-GOV> | EVIDENCE: <key/missing> | FIX: <control>`.

## Output Contract

```markdown
## Agentic Governance Audit Report

### Readiness Verdict
- Verdict: `READY` | `CONDITIONAL-PILOT` | `HOLD-DEPLOYMENT`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Four-Gap Control Matrix
| Control Domain | Status | Code/Config Evidence | Risk / Gap | Required Control |
| :--- | :--- | :--- | :--- | :--- |

### Paper-Governance & Escalations
- ...
```

## Gotchas

- Reviewing individual tool permissions in isolation misses combined-scope risks (e.g., read-only CRM + send-external-email = data exfiltration chain).
- Rolling model aliases silently alter production behavior outside organizational change management.
