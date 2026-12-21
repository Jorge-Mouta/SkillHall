---
name: typescript-strict-auditor
description: "Audit TypeScript codebases and tsconfig.json configs for type-safety erosion: explicit any leaks, unsafe double casts (as unknown as or as any), @ts-ignore and @ts-nocheck suppressions, non-null assertion abuse (!.), disabled strict or noUncheckedIndexedAccess compiler flags, empty catch blocks, and floating unhandled promises. Use when reviewing TypeScript strictness, gating PRs against type erosion, or hardening tsconfig.json compiler options. Do not use for auditing React render lifecycle hooks or \"use client\" boundaries, optimizing CSS layout craft, scanning for hardcoded API keys, or auditing Python type hints."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "typescript,tsconfig,strictness,type-safety,audit,static-analysis"
  status: "VERIFIED"
---

# typescript-strict-auditor

Audit TypeScript source files and `tsconfig*.json` configs for silent type-safety erosion before defects escape into runtime. Establish a deterministic baseline with the offline verifier first, then prioritize compiler-flag fixes, assertion removals, and narrow typed replacements.

## Inputs Expected

- Target repository or source directory (`<target-dir>`), plus optional `--ignore` directory names and `--max-non-null` per-file ceiling.
- Optional `tsconfig.json` / `tsconfig.*.json` contents and `.ts`/`.tsx` excerpts when local verifier execution is unavailable.
- Optional baseline strictness targets (for example, whether an incremental migration permits legacy modules temporarily).

## Abstract Capability Contract

- `list_workspace`: enumerate `.ts`, `.tsx`, and `tsconfig*.json` files while skipping generated or vendored directories.
- `read_target`: inspect `tsconfig*.json` inheritance, suppression comments, unsafe casts, assertion density, and async call sites.
- `search_corpus`: trace shared types, upstream API boundaries, and callers before replacing `any` or removing assertions.
- `run_verifier`: execute `scripts/audit_typescript_strictness.py` in read-only or `--dry-run` mode for deterministic findings.
- `propose_diff`: emit minimal, type-preserving remediations (`unknown` narrowing, `@ts-expect-error`, compiler flags, `void`/awaited promises).
- `verify_state`: confirm target paths, verifier JSON counts, and clean post-change results on disk.
- `emit_report`: output a prioritized strictness verdict (`STRICT-PASS`, `NEEDS-HARDENING`, `BLOCKED`) with actionable fixes.

## Execution Protocol

1. Load `references/typescript-strict-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, compiler-option matrix, and safe replacement patterns.
2. Run the deterministic read-only verifier first via `run_verifier`:
   - `python scripts/audit_typescript_strictness.py <target-dir> --dry-run --format json`
   - Pass `--max-non-null <int>` (default `2`) or `--ignore <csv>` only when project conventions require custom limits or skipped folders.
   - To enforce a non-zero exit gate on `CRITICAL` findings, re-run without `--dry-run`: `python scripts/audit_typescript_strictness.py <target-dir> --format json`.
3. Inspect `tsconfig*.json` configurations via `read_target`:
   - Verify `strict: true` is enabled and not explicitly overridden to `false` in child configs.
   - Check `noUncheckedIndexedAccess` and related narrowing flags when auditing array/record access safety.
4. Review source-level type-safety erosion:
   - Separate unsafe escape hatches (`as any`, `as unknown as`, `@ts-nocheck`) from narrower annotations (`: any`, unexplained `@ts-ignore`).
   - Flag files exceeding `--max-non-null` occurrences of non-null assertions (`!.`, `![`, `!(`).
   - Inspect empty `catch {}` blocks and check manually for floating unhandled promises where async calls discard rejections.
5. Before proposing edits, use `search_corpus` to locate call sites and external boundary types so fixes narrow properly instead of shifting casts elsewhere.
6. Deliver a phased remediation plan ordering `CRITICAL` compiler/escape-hatch fixes first, then `MODERATE` hygiene, then `MINOR` tightening.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt remediation diffs instead of guessing when:

1. **Missing or ambiguous target**: No directory path, `tsconfig.json`, or TypeScript source excerpt is provided, or the target path does not exist.
2. **Broken inheritance chain**: A child `tsconfig*.json` relies on an `extends` target outside the workspace or unparseable JSONC prevents verifying effective `strict` status.
3. **Unscoped public contract changes**: Tightening `any` or `noUncheckedIndexedAccess` alters exported library signatures with unknown external consumers.
4. **Suppression override request**: A request asks to add `@ts-nocheck`, disable `strict`, or silence errors with `as unknown as` just to make a build green without fixing or documenting the root defect.
5. **Post-compaction drift**: During multi-file migrations or after context compaction, pause before issuing new type edits until state is re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/typescript-strict-rules.md` manually against the supplied `tsconfig*.json` and source files, print `python scripts/audit_typescript_strictness.py <target-dir> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or table drift:** Audit one module directory per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | PATH: <relpath:line> | ACTION: <minimal safe fix>`
- **Post-compaction re-anchoring:** After compaction or interrupted migration state, re-anchor via `read_target` on the active `tsconfig*.json` files and latest saved audit JSON output, then re-run `verify_state` before proposing further type edits.

## Output Contract

```markdown
## TypeScript Strictness Audit - <target>

### Verdict & Summary
- Verdict: `STRICT-PASS` | `NEEDS-HARDENING` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `configs=<n> | source_files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |

### Phased Remediation Plan
1. **Compiler & escape hatches (`CRITICAL`)**: enable `strict: true`, remove `@ts-nocheck`, replace `as any` and `as unknown as`.
2. **Erosion & silence (`MODERATE`)**: type `: any` boundaries with `unknown`/guards, explain or switch `@ts-ignore` to `@ts-expect-error`, reduce `!.` assertions, handle empty `catch {}`.
3. **Incremental hardening (`MINOR`)**: enable `noUncheckedIndexedAccess`, migrate explained `@ts-ignore` to `@ts-expect-error`, await or handle floating promises.

### Escalations & Gaps
- Any `[ESCALATE]` items, unresolved `extends` configs, or manual floating-promise checks.
```

## Gotchas

- Enabling `strict: false` in a test or build override silently disables `strictNullChecks`, `noImplicitAny`, and `strictFunctionTypes` even if the root config sets `strict: true`.
- Replacing `as any` with `as unknown as T` hides the exact same unsound cast while passing naive `any` grep checks.
- `@ts-ignore` stays silently dead after the underlying bug is fixed; prefer `@ts-expect-error` with a short justification so the compiler flags stale suppressions.
- Non-null assertions (`!.`) only silence compile-time checks and still throw `TypeError` at runtime on missing data.
- Static regex scans cannot prove every floating promise across custom wrappers; confirm async handlers manually or via type-aware lint rules.
