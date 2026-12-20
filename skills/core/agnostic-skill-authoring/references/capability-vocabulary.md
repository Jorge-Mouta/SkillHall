# Canonical Capability Vocabulary

Use these abstract capability verbs inside `SKILL.md` instead of harness-specific tool names. Thin build adapters map each verb to the target runtime's native primitives at export time.

## Core Read and Inspection Verbs

| Abstract Verb | Meaning | Degraded-Mode Fallback |
| :--- | :--- | :--- |
| `read_target` | Read the primary input file(s) or text span | Ask user to supply the target excerpt inline in chunks |
| `list_workspace` | Enumerate files within the declared project scope | Operate strictly on explicitly provided file list |
| `search_corpus` | Find matching terms, anchors, or definitions across project files | Run sequential chunk scan and maintain a running index table |
| `check_ref` | Verify that an internal section, heading, or file reference resolves | Emit `[UNVERIFIED-REF]` when target file is inaccessible |

## Mutation and Verification Verbs

| Abstract Verb | Meaning | Degraded-Mode Fallback |
| :--- | :--- | :--- |
| `propose_diff` | Emit a minimal unified diff or exact replacement block | Output explicit `BEFORE` / `AFTER` fenced blocks |
| `write_artifact` | Create or update a declared output file within scope | Emit full file body inside a labeled Markdown fence |
| `run_verifier` | Execute a declared deterministic script from `scripts/` | Print exact local command for the user to run manually |
| `verify_state` | Assert post-condition invariants (encoding, schema, exit codes) | Emit a manual verification checklist with expected outputs |
| `emit_report` | Deliver the structured report matching the skill's Output Contract | Fall back to plain tagged sections if JSON/tables fail |

## Adapter Projection Rules

1. Keep `SKILL.md` and `references/` strictly on the abstract vocabulary above.
2. Generate runner-specific projections (flat local Markdown, runner manifests, or project instruction files) into a build output directory rather than hand-editing canonical source.
3. Never commit vendor-specific tool names back into canonical `SKILL.md`.
