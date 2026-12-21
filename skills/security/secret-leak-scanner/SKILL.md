---
name: secret-leak-scanner
description: Scan source diffs, configs, docs, fixtures, and static build outputs for leaked API keys, cloud tokens, private PEM keys, JWT signing secrets, service-role keys exposed in client bundles, dotenv credential commits, and high-entropy secrets before pushing or publishing. Use when auditing a repository, pull request diff, or build output for exposed credentials and secret sprawl. Do not use for reviewing RBAC/IDOR authorization logic, auditing SQL injection or XSS taint paths, rotating cloud IAM keys directly, or auditing third-party package licenses.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "secrets,credentials,entropy,keys,redaction,security"
  status: "VERIFIED"
---

# secret-leak-scanner

Detect exposed credentials, private keys, client-bundled service-role secrets, committed dotenv files, and high-entropy literal tokens before code is pushed, merged, or published. Always redact matched values in reports and require incident rotation rather than silent deletion alone.

## Inputs Expected

- Target file, directory, diff, or build output path (`<target-path>`).
- Optional entropy threshold (`--entropy-threshold`, default `4.5`) and ignore list (`--ignore`).
- Optional git status or commit range context when assessing whether a leaked secret reached remote history.

## Abstract Capability Contract

- `list_workspace`: enumerate target source, config, doc, fixture, and build files without mutating them.
- `read_target`: inspect flagged lines, assignment context, client-bundle prefixes, and ignore boundaries.
- `search_corpus`: check whether a matched secret or filename is duplicated across configs, logs, docs, or build outputs.
- `run_verifier`: execute `scripts/scan_secret_leaks.py` in `--dry-run` or gating mode to collect deterministic redacted findings.
- `propose_diff`: recommend minimal remediation (environment injection, placeholder replacement, ignore-rule updates); never print raw secrets.
- `verify_state`: re-run the scanner after remediation and confirm zero remaining `CRITICAL` leaks on disk.
- `emit_report`: output a redacted leak verdict (`CLEAN`, `LEAK-DETECTED`, `BLOCKED`) with rotation and containment steps.

## Execution Protocol

1. Load `references/secret-leak-patterns.md` for provider prefix families, client-bundle service-key traps, Shannon entropy thresholds, redaction rules, and false-positive allowlisting criteria.
2. Run the deterministic read-only scanner first via `run_verifier`:
   - `python scripts/scan_secret_leaks.py <target-path> --dry-run --format json`
   - Adjust `--entropy-threshold <float>` (default `4.5`), `--max-file-size-kb <int>` (default `1024`), or `--ignore <csv>` only when project conventions justify it.
   - To enforce a non-zero exit gate on `CRITICAL` leaks in CI or pre-push checks, re-run without `--dry-run`: `python scripts/scan_secret_leaks.py <target-path> --format json`.
3. Confirm redaction discipline on every finding:
   - Report only the redacted preview (`first4...last2`, or asterisks for short strings) and never echo full raw secret values.
   - Treat synthetic placeholders (`<REDACTED>`, `EXAMPLE`, `YOUR_KEY`) as non-leaks only after confirming they do not match real credential formats.
4. Classify each finding by blast radius:
   - `CRITICAL`: real-format provider API keys, PEM private keys, hardcoded JWT/signing secrets, service-role keys exposed via client-public prefixes, and committed dotenv/private-key files.
   - `MODERATE`: high-entropy literal strings without a known provider prefix, hardcoded non-placeholder passwords in test/config files, or unverified JWT tokens in source.
   - `MINOR`: template credential files carrying suspicious non-placeholder values or noisy entropy hits requiring allowlist documentation.
5. Check duplicate spread via `search_corpus` (without printing raw values) to see whether the credential leaked into static build outputs, docs, fixtures, or CI logs.
6. Emit a containment and remediation plan separating immediate rotation/revocation, code replacement, ignore-rule hardening, and history cleanup.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt publishing/pushing instead of guessing when:

1. **Missing or unreadable target**: No file path, directory, diff, or source snippet is provided, or the target path does not exist.
2. **Confirmed live or production secret**: A `CRITICAL` provider key, private PEM key, signing secret, or client-exposed service-role key appears committed or bundled. Halt merge/publish and require out-of-band key rotation—removing the line alone does not invalidate a leaked credential.
3. **Request to print raw secrets or bypass redaction**: Never output unredacted secret values, disable redaction, or suppress `CRITICAL` findings merely to pass CI.
4. **History rewrite or rotation authority needed**: Do not attempt direct cloud IAM key rotation or destructive git history rewrites without explicit human authorization.
5. **Multi-step remediation drift**: After context compaction or multi-file remediation, stop before declaring the repo clean until state is re-anchored from disk and the scanner is re-run.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <redacted refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/secret-leak-patterns.md` manually against the supplied files or diff, print `python scripts/scan_secret_leaks.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large monorepo:** Scan one directory or build artifact at a time and emit plain redacted lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | RULE: <id> | PATH: <relpath:line> | PREVIEW: <first4...last2> | ACTION: <remediation>`
- **Post-compaction re-anchoring:** After compaction or interrupted remediation, re-anchor via `read_target` on the modified files and ignore rules, then run `verify_state` with `scripts/scan_secret_leaks.py <target-path> --dry-run --format json` before issuing a `CLEAN` verdict.

## Output Contract

```markdown
## Secret Leak Scan - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `LEAK-DETECTED` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_scanned=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings (Redacted Only)
| Severity | Rule | Location | Redacted Preview | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Containment & Remediation Plan
1. **Immediate rotation**: revoke and rotate any confirmed `CRITICAL` secret out-of-band.
2. **Code & bundle cleanup**: replace hardcoded literals with runtime secret injection and strip privileged keys from client-public prefixes.
3. **Ignore & gate hardening**: block dotenv/private-key files in ignore rules and run the scanner without `--dry-run` before publishing.
4. **History verification**: confirm whether leaked values reached commits or build caches before reopening release gates.

### Escalations & Gaps
- Any `[ESCALATE]` items, unverified git history, or skipped binary/oversized files.
```

## Gotchas

- Redacting in the current commit does not revoke a leaked key; assume compromise if the value ever reached a remote repository, public bundle, or shared log.
- Client-public prefixes (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`, `PUBLIC_`) inline values straight into browser JavaScript bundles—never attach service-role or signing secrets to them.
- High-entropy checks can flag SHA-256 checksums, lockfile integrity hashes, UUIDs, and SVG path data; verify assignment context before silencing or escalating.
- Hardcoding sample real-looking tokens in docs or unit tests trains teams to ignore scanner failures; always use clearly synthetic redacted placeholders like `sk_live_<REDACTED>`.
