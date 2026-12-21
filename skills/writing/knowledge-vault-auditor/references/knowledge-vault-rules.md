# Knowledge Vault Integrity Rules

Reference taxonomy, resolution semantics, and safe repair workflow for `knowledge-vault-auditor`. All checks operate offline and read-only across Obsidian, Logseq, and plain Markdown PKM vaults.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Link Resolution Rules](#link-resolution-rules)
- [YAML Frontmatter Validation](#yaml-frontmatter-validation)
- [Duplicates, Stubs, and Orphan Graph Rules](#duplicates-stubs-and-orphan-graph-rules)
- [Safe Repair Workflow](#safe-repair-workflow)

## Severity Taxonomy

| Severity | Code | Condition | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `MALFORMED_FRONTMATTER` | Frontmatter starts with `---` on line 1 but is unclosed or contains invalid YAML syntax (for example, unclosed quotes/brackets or non-mapping lines). | Repair header before trusting alias/tag indexing. |
| `CRITICAL` | `BROKEN_WIKILINK` | `[[target]]` or `![[target]]` references a note stem, vault-relative path, alias, or attachment that does not exist. | Retarget to canonical note, create missing note only with user approval, or fix typo. |
| `CRITICAL` | `BROKEN_RELATIVE_LINK` | Relative Markdown link `[label](./note.md)` or `[label](../dir/note.md)` points to a nonexistent path. | Fix relative path, percent-encoding, or `.md` filename. |
| `MODERATE` | `DUPLICATE_NOTE_TITLE` | Two or more Markdown notes in different paths share the same case-insensitive stem. | Rename or disambiguate with vault-relative links and clear aliases. |
| `MODERATE` | `DUPLICATE_ALIAS` | An alias collides with another note's alias or stem, causing ambiguous bare `[[wikilink]]` resolution. | Make alias unique per concept or namespace with parent context. |
| `MODERATE` | `EMPTY_STUB_NOTE` | Note is zero-byte, whitespace-only, frontmatter-only, or contains only headings/comments with no content body. | Flesh out, merge with user confirmation, or archive. |
| `MINOR` | `ORPHAN_NOTE` | Note has zero inbound links and zero outbound links to other notes in the vault graph. | Connect from a Map of Content (MOC), tag index, or leave intentionally standalone. |

Do not escalate intentional standalone reference sheets (`ORPHAN_NOTE`) into `CRITICAL` errors. Reserve `CRITICAL` for broken syntax and dead graph edges.

## Link Resolution Rules

### Excluded Regions

Ignore links appearing inside:
- Fenced code blocks (` ``` ` or `~~~`, matching opening delimiter character and length).
- Inline code spans delimited by backticks (`` `[[example]]` ``).
- External URI schemes (`http://`, `https://`, `mailto:`, `ftp://`, `tel:`, `data:`, `obsidian://`, `file://`).
- Pure same-note heading anchors (`#section` or `[[#Section]]`).

### Wikilinks (`[[...]]` and `![[...]]`)

1. Strip optional display alias after `|` (`[[Note|Display]]` -> `Note`).
2. Strip optional heading or block reference after `#` (`[[Note#Heading]]` -> `Note`, `[[Note#^block]]` -> `Note`).
3. Trim surrounding whitespace and normalize path separators to POSIX `/`.
4. Match case-insensitively against:
   - Exact vault-relative file paths (with or without `.md` extension).
   - Indexed `.md` note stems (filename without `.md`).
   - Indexed non-Markdown attachment filenames/paths for embeds (`![[diagram.png]]`).
   - Indexed YAML `aliases:` values across all valid note headers.
5. Treat trailing `.md` inside wikilinks (`[[folder/note.md]]`) identically to `[[folder/note]]`.

### Relative Markdown Links (`[label](target)`)

1. Ignore links wrapped in angle brackets only after unwrapping `<...>`.
2. Ignore external schemes and pure `#anchor` fragments.
3. Strip `#fragment` and `?query` suffixes, then percent-decode `%XX` sequences (such as `%20` for spaces).
4. Resolve relative to the current note's parent directory (or vault root for leading `/`).
5. Accept targets matching either the exact path (file or directory) or `<target>.md`.

## YAML Frontmatter Validation

A Markdown note has YAML frontmatter only when line 1 (after stripping optional UTF-8 BOM) is `---`.

Validate the block deterministically:
- **Closure:** A closing `---` or `...` delimiter line must appear before EOF. Missing closure is `CRITICAL` (`MALFORMED_FRONTMATTER`).
- **Key/value mapping:** Non-empty, non-comment top-level lines must either declare `key: value`, start a block sequence item (`- item`) under a preceding key, or continue an indented multiline mapping/block scalar.
- **Balanced delimiters:** Quotes (`'...'`, `"..."`) and inline flow brackets (`[...]`, `{...}`) on a single-line value must balance cleanly.
- **Indentation:** Reject tab indentation inside YAML headers.
- **Aliases extraction:**
  - Inline flow list: `aliases: [PKM, "Second Brain"]`
  - Single string: `aliases: Second Brain` or `alias: Second Brain`
  - Block sequence:
    ```yaml
    aliases:
      - PKM
      - Second Brain
    ```
  - Reject unclosed inline list brackets or malformed entries as `MALFORMED_FRONTMATTER`.

## Duplicates, Stubs, and Orphan Graph Rules

- **Duplicate stems (`DUPLICATE_NOTE_TITLE`):** Flag when two distinct notes normalize to the same lowercase stem (for example, `ideas/search.md` and `projects/search.md`).
- **Duplicate aliases (`DUPLICATE_ALIAS`):** Flag when an alias owned by note A matches an alias owned by note B, or matches the stem of a different note B. Do not flag a note listing its own stem as an alias.
- **Empty stub notes (`EMPTY_STUB_NOTE`):** Strip YAML frontmatter and HTML comments (`<!-- ... -->`). Flag the note if zero non-whitespace lines remain, or if every remaining line is only a Markdown ATX heading (`# ...`) with no prose, list items, links, or callouts underneath.
- **Orphan notes (`ORPHAN_NOTE`):** Build a directed graph of resolved note-to-note edges (excluding self-links). Flag any note where `inbound_count == 0` AND `outbound_count == 0`. Notes with broken outbound links already report `CRITICAL` and are counted separately from pure disconnected orphans.

## Safe Repair Workflow

1. **Baseline inventory:** Run `scripts/audit_knowledge_vault.py <vault-dir> --dry-run --format json` and store or inspect the JSON report.
2. **Fix frontmatter first:** Repair `MALFORMED_FRONTMATTER` entries so all aliases and tags index reliably on the second pass.
3. **Repair unambiguous dead links:** Retarget `BROKEN_WIKILINK` and `BROKEN_RELATIVE_LINK` entries only when a single canonical target exists. Emit `[ESCALATE]` when multiple candidates compete.
4. **Disambiguate duplicates:** Choose canonical names or folder-qualified links (`[[projects/search]]`) after checking inbound backlinks via `search_corpus`.
5. **Triage stubs and orphans:** Present candidate deletions, merges, or MOC additions for explicit human confirmation before mutating any notes.
6. **Re-verify:** Re-run `scripts/audit_knowledge_vault.py <vault-dir> --format json` and confirm `critical=0`.
