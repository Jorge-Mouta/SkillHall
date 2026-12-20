# Pre-Publication Release Gate Criteria

## Hard Blockers (`HOLD-RELEASE`)
1. `BLOCKER-DRAFT-LEAK`: Any surviving `[AUTHOR-FLAG]`, `[OPEN-GAP]`, `[UNVALIDATED-DRAFT]`, `[ESCALATE]`, `TODO`, `TBD`, `FIXME`, or `___`.
2. `BLOCKER-MANIFEST-PARITY`: Manifest entry missing on disk, or chapter `.md` file on disk missing from manifest.
3. `BLOCKER-ENCODING`: UTF-8 BOM (`0xEF 0xBB 0xBF`) present.
4. `BLOCKER-STRUCTURE`: Missing `# ` H1 title or skipped heading level (`h1 -> h3`, `h2 -> h4`).
