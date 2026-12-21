---
name: game-dialogue-auditor
description: Audit branching game dialogue trees, quest graphs, and interactive narrative files (.json, .yaml) for broken transitions pointing to non-existent node IDs, unreachable orphan nodes, unintentional soft-lock dead ends, duplicate node IDs, undefined quest state flags, missing localization keys, and placeholder lines (TBD, TODO, Lorem, [PLACEHOLDER]). Use when validating narrative data exports, checking quest graph integrity, or gating game content builds. Do not use for auditing Unity/Godot frame-loop C#/GDScript performance, auditing web i18n JSON locale files, auditing n8n webhook workflows, or editing long-form novels.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "gamedev,dialogue,narrative,quest-graph,json,localization,qa"
  status: "VERIFIED"
---

# game-dialogue-auditor

Validate branching game dialogue trees, quest graphs, and interactive narrative exports before they reach playtesting or ship. Produce a deterministic graph-traversal audit covering node uniqueness, transition integrity, reachability, soft-lock detection, quest flags, localization fields, and placeholder content.

## Inputs Expected

- Target dialogue/quest file or directory path (`<target>`), supporting `.json` files (and manual checklist review for `.yaml` exports).
- Optional explicit entry node ID (`--entry <node-id>`) when the graph does not declare `start`, `entry`, or `root`.
- Optional externally provided quest flag allowlist (`--flags <csv>`) for flags initialized outside the audited file.

## Abstract Capability Contract

- `list_workspace`: enumerate dialogue and quest data files without modifying assets.
- `read_target`: inspect graph structure, node definitions, transitions, quest flags, and text/localization fields.
- `search_corpus`: trace cross-file node jumps, external quest flag setters, and localization table references before classifying warnings as defects.
- `run_verifier`: execute `scripts/audit_game_dialogue.py` in `--dry-run` or strict mode to collect deterministic BFS/graph findings.
- `propose_diff`: emit minimal, targeted node patches fixing broken links, dead ends, duplicates, or placeholders; never auto-rewrite narrative voice.
- `verify_state`: confirm raw verifier JSON output and re-run after approved edits.
- `emit_report`: output a prioritized narrative-graph verdict (`CLEAN`, `NEEDS-FIX`, `BLOCKED`) with node-level evidence.

## Execution Protocol

1. Load `references/dialogue-graph-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, supported graph schemas, BFS reachability rules, and safe remediation checklist.
2. Run the deterministic read-only verifier via `run_verifier`:
   - `python scripts/audit_game_dialogue.py <target> --dry-run --format json`
   - Pass `--entry <node-id>` when an export omits an explicit entry field, or `--flags <csv>` for quest flags owned by engine globals.
   - Use `--format text` for quick human-readable triage.
   - To enforce a non-zero exit gate on `CRITICAL` defects in CI or content builds, re-run without `--dry-run`: `python scripts/audit_game_dialogue.py <target> --format json`.
3. Inspect `CRITICAL` graph blockers first:
   - Duplicate node IDs (`DUPLICATE_NODE_ID`) that silently overwrite branches.
   - Dangling `next`, `target`, or `goto` transitions (`DANGLING_TRANSITION`) pointing to missing node IDs.
   - Unintentional soft-lock dead ends (`SOFT_LOCK_DEAD_END`) lacking terminal markers (`end: true`, `terminal: true`, or `type: "end"`) and outgoing links.
   - Placeholder dialogue lines (`PLACEHOLDER_TEXT`) containing `TBD`, `TODO`, `FIXME`, `Lorem`, or `[PLACEHOLDER]`.
4. Review `MODERATE` and `MINOR` findings:
   - Unreachable orphan nodes (`UNREACHABLE_ORPHAN`) disconnected from the entry node.
   - Undefined quest flags (`UNDEFINED_QUEST_FLAG`) referenced in conditions without a matching declaration or setter.
   - Missing `speaker` or dialogue text/key fields (`MISSING_SPEAKER_OR_TEXT`), and inconsistent localization keys (`MISSING_LOC_KEY`).
5. Before marking an orphan node or undefined flag as safe to delete, run `search_corpus` across sibling narrative files and engine trigger scripts to rule out dynamic runtime jumps or external flag initialization.
6. Emit minimal structural fix proposals without altering approved writer copy.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt edits instead of guessing when:

1. **Missing or unparseable input**: No dialogue file, directory, or graph excerpt is supplied, or a file fails JSON parsing.
2. **Ambiguous entry point**: A multi-root or fragmented graph lacks a declared start/entry node and `--entry` is unspecified, making reachability ambiguous.
3. **Cross-file dynamic jumps**: Transitions reference external graphs, expressions, or runtime variable targets outside the audited corpus.
4. **Destructive pruning requested**: User requests deleting unreachable nodes or duplicate branches without checking external script triggers via `search_corpus` and confirming which duplicate is canonical.
5. **Context or multi-file drift**: During multi-file narrative audits or after context compaction, stop before proposing node deletions or renumbering until graph state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable) or `.yaml` narrative export:** Apply `references/dialogue-graph-rules.md` manually against the supplied graph, print `python scripts/audit_game_dialogue.py <target> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large multi-chapter export:** Audit one dialogue file or quest arc per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | NODE: <node-id> | DETAIL: <evidence> | FIX: <minimal action>`
- **Post-compaction re-anchoring:** After compaction or lost session state during a multi-file audit, re-anchor via `read_target` on the active graph files and entry declarations, and re-run `verify_state` on the latest verifier JSON output before proposing further edits.

## Output Contract

```markdown
## Game Dialogue Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `NEEDS-FIX` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files=<n> | nodes=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File / Node | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Plan
1. **Unblock CRITICAL defects**: duplicate IDs, dangling links, soft-lock dead ends, placeholders.
2. **Resolve reachability & flags**: reconnect or confirm removal of orphan nodes; define missing quest flags.
3. **Complete metadata**: fill missing speaker/text or localization keys, then re-run verifier.

### Escalations & Gaps
- Any `[ESCALATE]` items, dynamic runtime jumps, or cross-file dependencies awaiting confirmation.
```

## Gotchas

- Standard `json.loads()` silently keeps the last value when a dict-keyed `nodes` map contains duplicate node IDs; always inspect raw key pairs (as `scripts/audit_game_dialogue.py` does) so duplicate IDs are not masked.
- Treating every node without `next` as a soft-lock causes false positives on intentional endings; confirm `end: true`, `terminal: true`, or `type: "end"` before flagging.
- Nodes reached via cutscenes, combat triggers, or dynamic runtime calls look like orphans to single-file BFS; verify cross-file callers before removing them.
- Never silently rewrite character dialogue lines to fix structural bugs—propose placeholder or link fixes for writer review.
