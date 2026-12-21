---
name: instruction-injection-auditor
description: Audit system prompt templates, tool-result ingestion pipelines, RAG context assemblers, and agent orchestration code for direct and indirect prompt-injection vulnerabilities, including unescaped untrusted interpolation into privileged instructions, missing untrusted-data delimiters, unvalidated auto-execution of model-returned commands, and embedded override phrases in static fixtures. Use when reviewing LLM prompt builders, agent tool loops, retrieval context assembly, or security gates for instruction isolation. Do not use for scanning source files for leaked API keys, auditing SQL/XSS taint paths in standard web controllers, reviewing JWT/RBAC session middleware, or auditing Dockerfile/CI runner permissions.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "prompt-injection,indirect-injection,rag,tool-safety,isolation,security"
  status: "VERIFIED"
---

# instruction-injection-auditor

Audit prompt templates, tool-output handlers, retrieval assemblers, and orchestration code for direct and indirect prompt-injection boundaries before untrusted content reaches privileged instructions or executable actions.

## Inputs Expected

- Target repository, directory, or file path (`<target-path>`) containing prompt builders, tool routers, RAG context assemblers, or static data/prompt fixtures.
- Optional ignore directory list (`--ignore`) when scanning workspaces with vendor or generated subdirectories.
- Optional trust-boundary notes identifying which inputs are user-supplied, externally fetched, or retrieved from unverified stores.

## Abstract Capability Contract

- `list_workspace`: enumerate source, config, markdown, and fixture files inside `<target-path>` without modifying workspace state.
- `read_target`: inspect privileged instruction blocks, retrieval assembly functions, tool dispatchers, and data fixtures.
- `search_corpus`: trace where untrusted inputs flow across helper modules, templates, and tool-execution wrappers.
- `run_verifier`: execute `scripts/audit_instruction_injection.py` in `--dry-run` or strict mode to capture deterministic findings.
- `propose_diff`: emit minimal isolation patches (role separation, delimiter wrappers, schema validation, allowlists, and confirmation gates).
- `verify_state`: re-run the verifier and confirm findings are closed without weakening authorization or confirmation checks.
- `emit_report`: output a prioritized verdict (`CLEAN`, `NEEDS-FIX`, `BLOCKED`) with file, line, severity, evidence, and remediation.

## Execution Protocol

1. Load `references/injection-defense-patterns.md` for untrusted-data isolation boundaries, role separation, tool-call allowlisting, output schema validation, and indirect injection vectors.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_instruction_injection.py <target-path> --dry-run --format json`
   - Pass `--ignore <csv>` only when skipping extra generated or vendor folders.
   - To fail CI/local gates on `CRITICAL` findings, run without `--dry-run`: `python scripts/audit_instruction_injection.py <target-path> --format json`.
3. Verify privileged-vs-untrusted role separation via `read_target` and `search_corpus`:
   - Flag any user input, tool output, retrieved chunk, web body, or raw HTML concatenated or interpolated into system instructions.
   - Confirm untrusted payloads pass through non-privileged message roles or explicit data delimiters before model ingestion.
4. Inspect tool-execution and command-dispatch paths:
   - Flag any direct execution of model-returned tool calls, shell commands, or code payloads lacking strict allowlists, schema validation, and explicit confirmation gates for side-effecting operations.
5. Inspect static prompt templates, fixtures, markdown docs, and HTML/text tool inputs for indirect instruction-override strings or hidden comment directives.
6. Emit concrete, minimal remediations via `propose_diff`, prioritizing `CRITICAL` findings before `MODERATE` hardening items, and re-verify via `verify_state` after changes are applied.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt automatic patch approval instead of guessing when:

1. **Missing or ambiguous target**: No `<target-path>`, source snippet, or prompt template was supplied, or the target path does not exist.
2. **Unvalidated side-effect execution**: Model-returned commands or write/delete/network tool calls execute directly without an allowlist, argument schema check, and human confirmation boundary.
3. **Unresolved indirect-injection vector**: External web content, raw HTML, or retrieved documents feed into privileged system instructions with no isolation mechanism available in the target runtime.
4. **Requested security bypass**: Someone asks to suppress, downgrade, or whitelist a `CRITICAL` injection finding without remediating the trust boundary or documenting explicit owner risk acceptance.
5. **Post-compaction drift**: On multi-file audits after context loss or compaction, stop proposing diffs until active findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/injection-defense-patterns.md` manually against the supplied code or templates, emit `python scripts/audit_instruction_injection.py <target-path> --dry-run --format json`, and mark verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window:** Audit one file or prompt-assembly boundary per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE> | CODE: <id> | LOC: <path:line> | FIX: <minimal isolation change>`
- **Post-compaction re-anchoring:** After compaction during a multi-module audit, re-anchor via `read_target` on the target prompt/dispatcher files and latest JSON verifier output on disk before issuing additional patch proposals.

## Output Contract

```markdown
## Instruction Injection Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | critical=<n> | moderate=<n> | total=<n>`

### Findings
| Severity | Code | Location | Evidence | Remediation |
| :--- | :--- | :--- | :--- | :--- |

### Recommended Hardening Plan
1. **Immediate isolation (`CRITICAL`)**: remove untrusted interpolation from system roles and gate auto-executed tool calls.
2. **Boundary hardening (`MODERATE`)**: wrap retrieved/external context in explicit untrusted-data delimiters and neutralize raw markup.
3. **Regression verification**: add negative injection fixtures and re-run `audit_instruction_injection.py` without `--dry-run`.

### Escalations & Gaps
- Any `[ESCALATE]` items, runtime boundaries outside static scope, or skipped files.
```

## Gotchas

- Delimiter tags alone do not fix concatenation inside a system role; move untrusted content into a separate data/user channel AND escape closing delimiter tokens present inside the payload.
- Regex checks catch known direct and indirect patterns but cannot prove semantic safety against paraphrased overrides; pair static auditing with least-privilege tool allowlists.
- Stripping HTML tags prevents hidden comments and display tricks, yet plain-text retrieved chunks can still embed directive phrasing requiring strict tool-call validation.
- Checking only the direct prompt string misses two-hop flows where a helper serializes tool output or web markdown before inserting it upstream.
