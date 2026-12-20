---
name: cross-reference-integrity
description: Use this skill to audit internal cross-references across a multi-chapter technical manuscript—verifying Markdown heading anchors, internal chapter/section/figure/table numbers, and forward-dependency ordering after chapters are reorganized. Trigger after reordering chapters, renaming headings, or preparing a multi-file manuscript for assembly. Do not use for external bibliographic citations (use claim-evidence-auditor), term equivocation, or prose style editing.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "manuscript,cross-references,anchors,links,ordering,markdown"
  status: "VERIFIED"
---

# cross-reference-integrity

Keep internal links, heading anchors, chapter/section numbers, and prerequisite dependency direction intact across multi-chapter technical manuscripts—especially after macro reorders.

## Inputs Expected

- Manuscript directory containing chapter/appendix Markdown files (`read_target`).
- Optional ordered chapter manifest (`TOC.md` or `book.json`) (`search_corpus`).

## Abstract Capability Contract

- `read_target`: inspect chapter files and heading structures.
- `check_ref`: resolve internal `[text](target.md#anchor)` links and prose references (`Chapter N`, `Section X.Y`, `Figure N`, `Table N`).
- `run_verifier`: execute `scripts/check_cross_refs.py` for deterministic anchor and numbering verification.
- `verify_state`: assert zero broken internal links/anchors and zero dangling numbers from raw verifier output.
- `emit_report`: output broken references, unintended forward-dependencies, and exact link fixes.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing link targets when:

1. **Ambiguous heading rename**: A broken `#anchor` has multiple plausible candidate headings in the target chapter (`[AMBIGUOUS-ANCHOR]`).
2. **Circular dependency**: Chapter A cites a result "proved earlier" in Chapter B while Chapter B precedes or depends on Chapter A (`[CIRCULAR-DEPENDENCY]`); escalate to author/chapter-architecture pass rather than silently reordering chapters.
3. **External URLs**: Do not mark external `http://`/`https://` links as broken during offline verification; exclude or tag `EXTERNAL-UNCHECKED`.

## Execution Protocol

1. Load `references/cross-ref-rules.md` for GitHub-style slug rules and forward-reference checks.
2. Run `python scripts/check_cross_refs.py <manuscript-dir> --format json` via `run_verifier`.
3. Classify every defect:
   - `BROKEN-FILE-LINK`: relative `.md` link target does not exist.
   - `BROKEN-ANCHOR`: `#heading-slug` does not match any heading in the target file.
   - `DANGLING-REF`: prose cites `Chapter N` or `Section X.Y` that no longer exists after reordering.
   - `BACKWARD-FORWARD-INVERSION`: prose says "as shown earlier in Chapter N" where Chapter N actually appears *later* in chapter order.
4. Emit exact `file:line` replacement links and dependency flags.

## Degraded-Mode Fallbacks

- **No local script execution:** Manually check relative links, `#anchor` slugs, and `Chapter N` numbers against the file tree; print `python scripts/check_cross_refs.py <manuscript-dir> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window / quantized model:** Audit one chapter per pass: `CLASS: <type> | LOC: <file:line> | REF: <broken> | FIX: <target|ESCALATE>`.

## Output Contract

```markdown
## Cross-Reference Integrity Report

### Verification Summary
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Broken links/anchors: <n> | Ordering inversions: <n>

### Findings
| Severity | Class | Location | Broken Reference | Suggested Fix |
| :--- | :--- | :--- | :--- | :--- |

### Escalations
- `[ESCALATE]` or `None`
```

## Gotchas

- Heading anchor slugification strips punctuation and collapses spaces to hyphens; duplicate headings in one file append `-1`, `-2`.
- Leave external bibliographic footnotes (`[^key]`) to `claim-evidence-auditor`.
