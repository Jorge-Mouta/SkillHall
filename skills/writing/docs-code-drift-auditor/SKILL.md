---
name: docs-code-drift-auditor
description: Use this skill to audit technical documentation, READMEs, runbooks, and API/CLI references against actual repository source files to detect ghost CLI flags, broken relative links, stale file paths, and undocumented breaking behavior. Trigger when verifying documentation accuracy before a release or cleaning up doc rot. Do not use for philosophical term-equivocation audits, historical citation verification, or prose style polishing.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "documentation,doc-drift,cli-flags,link-check,runbooks"
  status: "VERIFIED"
---

# docs-code-drift-auditor

Audit technical documentation against ground-truth repository code to eliminate ghost CLI flags, dead internal links, missing referenced paths, and stale examples before users hit broken instructions.

## Inputs Expected

- Target documentation file(s) (`README.md`, `docs/*.md`) and the corresponding repository root (`read_target`, `search_corpus`).

## Abstract Capability Contract

- `read_target`: read documentation files and referenced source entrypoints.
- `search_corpus`: cross-check documented commands, flags, endpoints, and paths against repository source code.
- `check_ref`: verify every local Markdown link and code-path reference resolves to a real file.
- `run_verifier`: execute `scripts/check_docs_drift.py` for deterministic broken-link and CLI-flag parity checks.
- `verify_state`: verify exact file paths and verifier exit codes before reporting.
- `emit_report`: output a prioritized drift report with exact line fixes.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **Missing code ground truth**: Documentation references a service, CLI binary, or repository not present in the workspace (`[MISSING-GROUND-TRUTH]`).
2. **Code vs. doc conflict ambiguity**: When docs and code disagree on intended behavior (e.g., an undocumented breaking flag change), report both sides and ask whether to fix the doc or restore the code rather than silently overwriting intent.
3. **Post-compaction re-anchoring**: Re-read exact line numbers from disk and verifier JSON before citing a broken link or ghost flag.

## Execution Protocol

1. Load `references/doc-drift-taxonomy.md` for drift classes.
2. Run `python scripts/check_docs_drift.py <repo-root> --format json` via `run_verifier`.
3. Cross-check every technical claim in the target docs against ground truth:
   - `BROKEN-LINK`: relative Markdown link `[text](path)` points to a nonexistent file.
   - `STALE-PATH`: backticked repo path (`tools/deprecated_runner.py`) does not exist.
   - `GHOST-FLAG`: documented `--flag` does not exist in the referenced CLI parser.
   - `UNDOCUMENTED-BEHAVIOR`: required argument or changed default in code omitted from quickstart.
4. Propose minimal, copy-paste-ready doc patches verified against actual repository paths.

## Degraded-Mode Fallbacks

- **No local script execution:** Check links, file paths, and CLI flags manually, print `python scripts/check_docs_drift.py <repo-root> --format json`, and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Audit one doc file per pass: `CLASS: <type> | LOC: <doc:line> | DOC_CLAIM: <text> | CODE_TRUTH: <actual> | FIX: <patch>`.

## Output Contract

```markdown
## Docs-vs-Code Drift Audit

### Scope & Verification
- Docs audited: ...
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`

### Drift Findings
| Severity | Class | Doc Location | Documented Claim | Ground Truth in Code | Minimal Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Ignore external `http://`/`https://` links during offline verification (mark them `UNVERIFIED-EXTERNAL` rather than `BROKEN-LINK`).
- Do not flag intentional placeholder paths inside clearly fenced template examples (`<repo>/<file>`) as broken links.
