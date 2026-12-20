---
name: code-boundary-auditor
description: Use this skill to audit application source code for concrete trust-boundary failures, OWASP Top 10 vulnerabilities, broken authentication/authorization, injection sinks, and hardcoded secrets. Trigger when performing a read-only security review before release or triaging security leads by confirmed impact. Do not use for vetting third-party agent skills, auditing Docker/CI files, or checking general PR style regressions.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "security-audit,trust-boundary,owasp,injection,authz"
  status: "VERIFIED"
---

# code-boundary-auditor

Audit application code for exploitable trust-boundary failures with strict separation between confirmed vulnerabilities, conditional leads, defense-in-depth hardening notes, and refuted alarms.

## Inputs Expected

- Target source directory or file paths (`read_target`).
- Optional threat model or trust-boundary map (public vs. authenticated vs. admin surfaces).

## Abstract Capability Contract

- `read_target`: read source files and route handlers strictly read-only.
- `search_corpus`: trace untrusted input from entrypoints (HTTP params, headers, files) to sinks (SQL, shell, templates, deserializers, auth checks).
- `run_verifier`: execute `scripts/scan_security_sinks.py` for deterministic sink and secret detection.
- `verify_state`: verify exact file:line citations and verifier exit codes before reporting.
- `emit_report`: emit impact-ranked security findings and unresolved owner questions.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of fabricating exploitability when:

1. **Read-only default**: Do not execute target application code, run exploit payloads, or modify source files during the audit.
2. **External control unknown**: If exploitability depends on an unprovided proxy, WAF, IAM policy, or deployment config, mark the finding `CONDITIONAL` with an explicit `Holds if:` statement and list it under `Facts for Owners`.
3. **Defense-in-depth separation**: If Layer A fully blocks an attack path, do not classify missing Layer B as a vulnerability; record it under `Hardening Notes`.
4. **No checklist noise**: Every `CONFIRMED` vulnerability must trace `Attacker -> Entrypoint -> Sink -> Missing Control -> Impact`.

## Execution Protocol

1. Load `references/boundary-audit-taxonomy.md` for impact-based severity grading and triage categories.
2. Run `python scripts/scan_security_sinks.py <target-dir> --format json` via `run_verifier`.
3. Trace each flagged sink and auth/authz boundary across the actual source code to confirm whether attacker-controlled input reaches the sink without validation or enforcement.
4. Classify every lead into exactly one bucket:
   - `CONFIRMED`: complete attacker-to-sink path proved in source code.
   - `CONDITIONAL`: path proved in source code, contingent on an external config fact (`Holds if: ...`).
   - `HARDENING`: defense-in-depth improvement with no current exploitable path.
   - `REFUTED`: initial lead disproved by an existing control (cite the control's `file:line`).
5. Rank findings by `likelihood x impact` (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) and supply minimal code-level remediation.

## Degraded-Mode Fallbacks

- **No local script execution:** Manually trace auth middleware, SQL/command/template sinks, and secret literals; print `python scripts/scan_security_sinks.py <target-dir> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Audit one module per pass with plain lines: `BUCKET: <CONFIRMED|CONDITIONAL|HARDENING|REFUTED> | SEV: <level> | LOC: <file:line> | PATH: <entry->sink> | FIX: <minimal change>`.

## Output Contract

```markdown
## Code Boundary Security Audit

### Scope & Verification
- Scope: ...
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Confirmed & Conditional Findings
| Severity | Bucket | Location | Attacker Path & Missing Control | Holds If / Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Hardening Notes & Refuted Leads
- ...

### Facts for Owners
- ...
```

## Gotchas

- Never report a generic OWASP checklist item without citing a real `file:line` path in the audited repository.
- Hardcoded secrets in unit test fixtures clearly marked dummy (`test_secret_123`) belong in `HARDENING` or `REFUTED`, not `CRITICAL`.
