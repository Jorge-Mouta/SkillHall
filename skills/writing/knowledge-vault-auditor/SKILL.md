---
name: knowledge-vault-auditor
description: Audit Obsidian, Logseq, and Markdown personal knowledge management (PKM) vaults for structural graph integrity, broken wikilinks and relative Markdown links, malformed YAML frontmatter, duplicate note titles or aliases, orphan notes, and empty stub notes. Use when checking PKM vault link health, validating note frontmatter, finding unreachable orphan notes, or preparing a safe non-destructive vault repair plan. Do not use for auditing formal book manuscript cross-chapter doctrine registers, auditing Word .docx tracked changes, auditing code repository .gitignore hygiene, or auditing Anki flashcard spaced-repetition decks.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "pkm,obsidian,logseq,markdown,wikilinks,frontmatter,knowledge-graph"
  status: "VERIFIED"
---

# knowledge-vault-auditor

Audit Obsidian, Logseq, and plain Markdown knowledge vaults for graph integrity and note hygiene without mutating any notes. Build a deterministic index of note stems, relative paths, and YAML aliases first, ignore fenced code blocks, and return prioritized findings with a reversible repair plan.

## Inputs Expected

- Target vault directory path (`<vault-dir>`), plus optional excluded directory names (`--ignore`).
- Optional note excerpts, frontmatter blocks, or directory listing when local script execution is unavailable.
- Optional vault conventions (for example, case sensitivity, attachment folders, or daily-note templates).

## Abstract Capability Contract

- `list_workspace`: enumerate Markdown notes and attachment files inside `<vault-dir>` without modifying files.
- `read_target`: inspect YAML frontmatter blocks, aliases, wikilinks, and relative Markdown links while skipping fenced code blocks.
- `search_corpus`: locate inbound references and rename targets before merging duplicate notes or retiring stubs.
- `run_verifier`: execute `scripts/audit_knowledge_vault.py` in read-only or `--dry-run` mode to gather deterministic JSON findings.
- `propose_diff`: draft minimal frontmatter fixes, link target updates, or alias disambiguation steps; never rewrite notes silently.
- `verify_state`: confirm target vault path, raw verifier output, and post-edit link resolution on disk.
- `emit_report`: produce a prioritized verdict (`HEALTHY`, `NEEDS-REPAIR`, `BLOCKED`) with actionable remediation steps.

## Execution Protocol

1. Load `references/knowledge-vault-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` severity taxonomy, wikilink and relative-link resolution rules, frontmatter validation criteria, and safe vault repair workflow.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_knowledge_vault.py <vault-dir> --dry-run --format json`
   - Pass `--ignore <csv>` only when custom cache, export, or template directories must be excluded alongside defaults (`.git`, `.obsidian`, `.trash`, `node_modules`, `__pycache__`, `.venv`, `venv`).
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-publish checks, re-run without `--dry-run`: `python scripts/audit_knowledge_vault.py <vault-dir> --format json`.
3. Validate YAML frontmatter and identity resolution via `read_target`:
   - Flag unclosed or malformed `---` frontmatter blocks (`CRITICAL`) because broken headers hide aliases, tags, and metadata from vault parsers.
   - Index note stems, vault-relative paths, and YAML `aliases:` (both inline arrays and block lists) so links resolve accurately.
4. Review graph integrity and note completeness:
   - Separate broken `[[wikilink]]` targets and broken relative `[text](./path.md)` links (`CRITICAL`) from external URLs, pure `#heading` anchors, and links inside fenced code blocks or inline code spans.
   - Flag duplicate note stems or colliding aliases (`MODERATE`) that make `[[Title]]` resolution ambiguous.
   - Flag empty, frontmatter-only, or heading-only stub notes (`MODERATE`) and orphan notes with zero inbound and zero outbound links (`MINOR`).
5. Before proposing deletions or merges of duplicate or stub notes, run `search_corpus` to inspect every inbound reference across the vault and preserve backlinks.
6. Emit a non-destructive repair plan ordered by severity: frontmatter syntax fixes, broken link retargeting, alias disambiguation, stub triage, and optional orphan linking.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt repair proposals instead of guessing when:

1. **Missing or ambiguous vault path**: No vault directory or note listing is provided, or the target path does not exist.
2. **Unconfirmed destructive edits**: Never delete, merge, overwrite, or bulk-rename user notes automatically. Require a dry-run inventory, inbound-link check, and explicit user confirmation first.
3. **Ambiguous link target**: A broken `[[wikilink]]` or relative link matches multiple candidate notes or aliases with no clear canonical destination.
4. **Encrypted or non-Markdown vault store**: Target vault uses binary/proprietary storage or unreadable encoding that cannot be inspected safely offline.
5. **Multi-step repair drift**: During multi-batch vault repairs or after context compaction, stop before proposing further edits until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/knowledge-vault-rules.md` manually to the supplied notes and file list, print `python scripts/audit_knowledge_vault.py <vault-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large vault:** Audit one top-level folder per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath> | FIX: <minimal safe action>`
- **Post-compaction re-anchoring:** After compaction or interrupted session state during a vault cleanup, re-anchor via `read_target` on the vault tree and saved repair plan, and re-run `verify_state` against the latest verifier JSON output on disk before issuing new proposals.

## Output Contract

```markdown
## Knowledge Vault Audit - <vault>

### Verdict & Summary
- Verdict: `HEALTHY` | `NEEDS-REPAIR` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `notes=<n> | links=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Path | Line | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :--- |

### Non-Destructive Repair Plan
1. **Frontmatter fixes**: repair unclosed or malformed YAML headers first so aliases index cleanly.
2. **Broken link repairs**: retarget `[[wikilinks]]` and relative links with confirmed unique destinations.
3. **Disambiguation & stubs**: resolve duplicate stems/aliases and triage empty stub notes.
4. **Orphan integration**: link or archive isolated notes only after explicit approval.

### Escalations & Gaps
- Any `[ESCALATE]` items, ambiguous targets, or skipped folders.
```

## Gotchas

- Ignoring fenced code blocks produces false-positive broken links from syntax examples like `` `[[Example Note]]` `` or Markdown snippets.
- Failing to decode `%20` in relative links like `[Spec](./Design%20Spec.md)` triggers bogus broken-link alerts for valid spaced filenames.
- Daily notes, meeting templates, and MOC index pages may intentionally share filenames across subfolders unless referenced by bare `[[stem]]` links; verify ambiguity before renaming.
- Repairing malformed YAML frontmatter before re-running link resolution prevents false broken-alias errors on notes whose `aliases:` block failed to parse.
