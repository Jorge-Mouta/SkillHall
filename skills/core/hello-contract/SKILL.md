---
name: hello-contract
description: Demonstrate a minimal portable skill contract. Use when validating catalog builds, CI, or adapter exports. Do not use for production tasks.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "core"
  tags: "demo,contract,validation"
  status: "MOCK-VERIFIED"
---

# hello-contract

A minimal skill used to prove that the library's build, lint, and install pipeline works
end to end.

## Execution Protocol

1. `read_target` the requested input.
2. `verify_state` that the required output sections are present.
3. `emit_report` with the result.

## STOP and Escalation Rules

- `STOP` if the input is missing or unreadable.
- `ESCALATE` if a required output section cannot be produced.
- Never fabricate missing data.

## Output Contract

The report must contain:

- `STATUS`: `PASS` or `FAIL`
- `FINDINGS`: list of observed issues (may be empty)
- `NEXT_STEP`: one concrete action

## Degraded-Mode Fallbacks

- If structured output is unavailable, emit plain tagged lines:
  `STATUS: ... | FINDINGS: ... | NEXT_STEP: ...`
- If the input is too large, process it in chunks and merge the findings.

## Security Notes

- Do not read secrets, environment variables, or credential files.
- Do not execute remote code or use `shell=True`.
