---
name: infra-ci-auditor
description: Use this skill to audit infrastructure-as-code, Dockerfiles, systemd units, nginx configs, and CI/CD workflow files for security misconfigurations, unpinned versions, overly broad permissions, and committed secrets. Trigger when reviewing deployment configs or GitHub Actions workflows before shipping. Do not use for auditing application source code logic, third-party agent skills, or database schema drift.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "infrastructure,ci-cd,docker,github-actions,misconfiguration"
  status: "VERIFIED"
---

# infra-ci-auditor

Audit Dockerfiles, CI/CD pipelines, reverse-proxy configs, and infrastructure manifests read-only for privilege escalation, unpinned supply-chain inputs, exposed admin ports, and secret leaks.

## Inputs Expected

- Infrastructure or CI files (`Dockerfile`, `docker-compose.yml`, `.github/workflows/*.yml`, `nginx.conf`, `*.service`, `*.tf`) via `read_target`.

## Abstract Capability Contract

- `read_target`: read infrastructure and CI configuration files strictly read-only.
- `run_verifier`: execute `scripts/audit_infra_static.py` for deterministic misconfiguration checks.
- `verify_state`: verify exact `file:line` references and verifier exit codes.
- `emit_report`: produce severity-graded findings with exact replacement snippets and runtime-only checks separated.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of mutating infrastructure when:

1. **Strictly read-only**: Never run deployment, container build, provisioning, or state-mutating commands during this audit.
2. **Runtime boundary**: Anything requiring a live host check (open firewall ports, running container UID, live TLS cipher negotiation) goes under `Needs Runtime Check`, never asserted as confirmed.
3. **Redacted secrets**: If a committed secret is discovered, report `file:line` and redact the value—never echo raw credentials into the report.

## Execution Protocol

1. Load `references/infra-ci-antipatterns.md` for severity rules.
2. Run `python scripts/audit_infra_static.py <target-dir> --format json` via `run_verifier`.
3. Inspect each file against core failure classes:
   - `FAILURE`: committed secret, CI workflow with `permissions: write-all` or `pull_request_target` executing untrusted checkout, container running as `root` with exposed network port, database/admin port bound to `0.0.0.0`.
   - `WARNING`: unpinned Docker base image (`:latest`), unpinned third-party CI action (`@main`/`@v4` instead of full 40-char commit SHA), missing health check or restart policy.
   - `INFO`: hygiene gaps with no direct exposure (e.g., missing `.dockerignore` entries for docs).
4. Provide exact minimal replacement lines for every `FAILURE` and `WARNING`.

## Degraded-Mode Fallbacks

- **No local script execution:** Inspect configs manually against `references/infra-ci-antipatterns.md`, print `python scripts/audit_infra_static.py <target-dir> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Audit one config file per pass: `SEV: <FAILURE|WARNING|INFO> | LOC: <file:line> | RULE: <id> | FIX: <replacement>`.

## Output Contract

```markdown
## Infrastructure & CI Audit Report

### Summary
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Failures: <n> | Warnings: <n> | Info: <n>

### Findings
| Severity | Rule | Location | Redacted Evidence | Minimal Replacement |
| :--- | :--- | :--- | :--- | :--- |

### Needs Runtime Check
- ...
```

## Gotchas

- A default password inside an explicitly dev-only compose file (`docker-compose.dev.yml`) is `INFO`, not a production `FAILURE`—check file scope before escalating.
- Do not fabricate live port or cloud IAM states from static files alone.
