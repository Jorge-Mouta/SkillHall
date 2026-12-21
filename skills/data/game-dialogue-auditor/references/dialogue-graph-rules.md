# Dialogue Graph Audit Rules

Reference taxonomy, schema support, traversal logic, and remediation guidance for `game-dialogue-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Supported Dialogue Graph Schemas](#supported-dialogue-graph-schemas)
- [BFS Reachability and Soft-Lock Rules](#bfs-reachability-and-soft-lock-rules)
- [Quest Flags, Speakers, and Localization Hygiene](#quest-flags-speakers-and-localization-hygiene)
- [Safe Remediation Checklist](#safe-remediation-checklist)

## Severity Taxonomy

| Severity | Code | Meaning | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `DUPLICATE_NODE_ID` | Two or more nodes in the same graph share an identical ID (in a list or dict mapping). | Block build; rename duplicate ID and update intended inbound transitions. |
| `CRITICAL` | `DANGLING_TRANSITION` | A `next`, `target`, or `goto` field (on a node or choice/branch) references an ID missing from the graph. | Block build; fix typo or restore the missing destination node. |
| `CRITICAL` | `SOFT_LOCK_DEAD_END` | A non-terminal node (missing `end: true`, `terminal: true`, or `type: "end"`) has zero outgoing transitions. | Block build; add an explicit ending marker or connect to a valid continuation node. |
| `CRITICAL` | `PLACEHOLDER_TEXT` | Dialogue line contains unfinished stub markers (`TBD`, `TODO`, `FIXME`, `Lorem`, `[PLACEHOLDER]`, `PLACEHOLDER`). | Block release; replace with approved writer copy before ship. |
| `MODERATE` | `UNREACHABLE_ORPHAN` | A node cannot be reached via BFS traversal from the declared or inferred entry node. | Inspect cross-file triggers; reconnect or confirm archive/removal. |
| `MODERATE` | `UNDEFINED_QUEST_FLAG` | A condition reads a quest flag that is never declared in `flags`/`quest_flags`, passed via `--flags`, or set by any node. | Verify external engine globals or declare/set the flag explicitly. |
| `MODERATE` | `MISSING_SPEAKER_OR_TEXT` | A non-control dialogue node is missing a non-empty `speaker` or missing dialogue content (`text`, `line`, `body`, or `loc_key`). | Populate missing metadata or mark structural hub nodes explicitly. |
| `MINOR` | `MISSING_LOC_KEY` | A graph uses localization keys (`loc_key`, `string_id`, `text_key`) on some spoken nodes while omitting them on others. | Assign consistent localization keys before string freeze. |

## Supported Dialogue Graph Schemas

The verifier (`scripts/audit_game_dialogue.py`) accepts common JSON graph shapes deterministically:

1. **Object with node list**:
   ```json
   {
     "start": "intro_01",
     "flags": ["met_captain"],
     "nodes": [
       {"id": "intro_01", "speaker": "Captain", "text": "Report in.", "next": "choice_01"},
       {"id": "choice_01", "speaker": "Player", "text": "Respond:", "choices": [{"label": "Ready", "next": "end_01"}]},
       {"id": "end_01", "speaker": "Captain", "text": "Dismissed.", "end": true}
     ]
   }
   ```
2. **Object with ID-keyed node dictionary**:
   - Uses `object_pairs_hook` during parsing to detect duplicate dictionary keys that standard `json.loads()` would silently overwrite.
3. **Alternate container keys**:
   - `dialogue` or `states` lists are supported alongside `nodes`.
   - Entry fields recognized: `start`, `entry`, `root`, `start_node`, `entry_node`.
4. **Top-level JSON array**:
   - Array of node objects `[ { "id": "..." }, ... ]`; the first node serves as entry unless `--entry` is provided.
5. **YAML exports (`.yaml` / `.yml`)**:
   - Apply this rule table manually in degraded mode when YAML parsing is outside the offline stdlib JSON verifier.

## BFS Reachability and Soft-Lock Rules

- **Entry selection order**:
  1. Explicit `--entry <node-id>` CLI override.
  2. Top-level `start`, `entry`, `root`, `start_node`, or `entry_node` field.
  3. First node in array order (or insertion order for dict graphs), noted as inferred.
- **Outgoing edge extraction**:
  - Direct node keys: `next`, `target`, `goto`, `on_success`, `on_fail`, `true_next`, `false_next`.
  - Nested lists: `choices[]`, `options[]`, `branches[]`, `transitions[]` checking `next`, `target`, or `goto` on each entry.
  - String lists under `next`/`targets` are also traversed when present.
- **Terminal detection**:
  - A node is intentionally terminal if `end` is `true`, `terminal` is `true`, `is_end` is `true`, or `type` (case-insensitive) is one of `end`, `exit`, `terminal`, `finish`.
- **Soft-lock rule**:
  - Any node that is **not** terminal and has zero outgoing edges is flagged `SOFT_LOCK_DEAD_END` (`CRITICAL`).
- **Orphan rule**:
  - Run BFS from the selected entry node over valid in-graph edges. Any node ID not visited is flagged `UNREACHABLE_ORPHAN` (`MODERATE`).

## Quest Flags, Speakers, and Localization Hygiene

- **Quest flag declarations and setters**:
  - Declarations collected from top-level `flags`, `defined_flags`, `quest_flags`, plus CLI `--flags`.
  - Setters collected from node/choice fields `set_flag`, `sets_flag`, `set_flags`, and `effects[]` items containing `flag` or `set_flag`.
  - Readers collected from `requires_flag`, `require_flag`, `condition_flag`, `if_flag`, and `conditions[]` items containing `flag`.
  - Any read flag absent from declarations + setters is reported as `UNDEFINED_QUEST_FLAG`.
- **Placeholder detection**:
  - Case-insensitive word-boundary checks for `TBD`, `TODO`, `FIXME`, `lorem ipsum`, standalone `lorem`, `[PLACEHOLDER]`, and `PLACEHOLDER` in `text`, `line`, `body`, or choice `label`/`text`.
- **Speaker and localization checks**:
  - Structural control nodes (`type` in `branch`, `jump`, `redirect`, `condition`, `event`, `end`, `exit`) are exempt from `MISSING_SPEAKER_OR_TEXT` when they intentionally have no spoken line.
  - If at least one spoken node carries `loc_key`, `string_id`, or `text_key`, other spoken nodes lacking those keys emit `MISSING_LOC_KEY` (`MINOR`).

## Safe Remediation Checklist

1. Run `python scripts/audit_game_dialogue.py <target> --dry-run --format json` first and record the baseline counts.
2. Fix `DUPLICATE_NODE_ID` before repairing transitions, because duplicate IDs obscure target resolution.
3. Repair `DANGLING_TRANSITION` links and verify the target node matches writer intent.
4. Resolve `SOFT_LOCK_DEAD_END` nodes by adding either an intentional ending flag or a valid outgoing transition.
5. Replace `PLACEHOLDER_TEXT` only with approved narrative text—flag stubs for writers rather than inventing lore.
6. Confirm `UNREACHABLE_ORPHAN` nodes against external cutscene/script callers before deleting or archiving.
7. Re-run `python scripts/audit_game_dialogue.py <target> --format json` and verify exit code `0` and `critical=0`.
