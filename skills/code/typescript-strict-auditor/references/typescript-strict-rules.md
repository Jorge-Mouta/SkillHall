# TypeScript Strictness Rules

Reference taxonomy, compiler-option matrix, and safe remediation patterns for `typescript-strict-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [tsconfig.json Strictness Matrix](#tsconfigjson-strictness-matrix)
- [Type-Erosion Patterns and Replacements](#type-erosion-patterns-and-replacements)
- [Non-Null Assertions and Error Swallowing](#non-null-assertions-and-error-swallowing)
- [Floating Unhandled Promises](#floating-unhandled-promises)
- [Incremental Hardening Strategy](#incremental-hardening-strategy)

## Severity Taxonomy

| Severity | Code | Trigger | Impact |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | `TSCONFIG_STRICT_DISABLED` | `"strict": false` explicitly set in `tsconfig*.json` | Disables the entire strict family (`noImplicitAny`, `strictNullChecks`, `strictFunctionTypes`, `strictBindCallApply`, `strictPropertyInitialization`). |
| `CRITICAL` | `TSCONFIG_STRICT_MISSING` | Root `tsconfig*.json` (no `extends`) omits `"strict": true` | Defaults to non-strict checking and allows implicit `any` and nullable dereferences. |
| `CRITICAL` | `TS_NOCHECK` | `// @ts-nocheck` or `/* @ts-nocheck */` | Disables type checking for the entire file. |
| `CRITICAL` | `UNSAFE_DOUBLE_CAST` | `as unknown as T` | Bypasses structural compatibility entirely and conceals runtime mismatches. |
| `CRITICAL` | `AS_ANY_CAST` | `as any` | Turns off type checking on an expression and propagates unsoundness to downstream callers. |
| `MODERATE` | `TS_IGNORE_UNEXPLAINED` | `@ts-ignore` without a meaningful explanation (>= 3 words) | Silences compiler errors without recording why or when the suppression can be removed. |
| `MODERATE` | `EXPLICIT_ANY` | Explicit `: any` annotation | Weakens parameter, return, or variable contracts across module boundaries. |
| `MODERATE` | `NON_NULL_ASSERTION_ABUSE` | More than `--max-non-null` (default `2`) occurrences of `!.`, `![`, or `!(` in one file | Hides possible `null`/`undefined` runtime crashes behind forced assertions. |
| `MODERATE` | `EMPTY_CATCH_BLOCK` | `catch {}` or `catch (err) {}` with no handling body | Swallows failures silently and masks broken assumptions or rejected operations. |
| `MODERATE` | `TSCONFIG_PARSE_ERROR` | Invalid JSON/JSONC in `tsconfig*.json` | Prevents deterministic verification of effective compiler flags. |
| `MINOR` | `TSCONFIG_NO_UNCHECKED_INDEXED_ACCESS` | `"noUncheckedIndexedAccess"` is `false` or omitted on a standalone config | Array and record indexing assumes values exist rather than `T | undefined`. |
| `MINOR` | `TS_IGNORE_PREFER_EXPECT_ERROR` | `@ts-ignore` present with an explanation | Valid temporarily, but `@ts-expect-error` fails loudly once the underlying bug is resolved. |

## tsconfig.json Strictness Matrix

Check both root `tsconfig.json` and specialized overrides (`tsconfig.build.json`, `tsconfig.test.json`, `tsconfig.app.json`):

- **Baseline required:** `"strict": true`.
- **High-value index safety:** `"noUncheckedIndexedAccess": true` (forces undefined checks on `arr[i]` and `record[key]`).
- **Recommended follow-ups (manual review):**
  - `"exactOptionalPropertyTypes": true` — prevents explicitly assigning `undefined` to optional properties that omit `| undefined`.
  - `"noImplicitOverride": true` — guards subclass methods against accidental divergence.
  - `"noFallthroughCasesInSwitch": true` — catches unintended switch fallthroughs.
- **Child configs with `extends`:** Never assume inheritance keeps `strict: true`; verify no child config overrides `"strict": false`. If the parent config lies outside the workspace, emit `[ESCALATE]`.

## Type-Erosion Patterns and Replacements

| Anti-Pattern | Preferred Replacement |
| :--- | :--- |
| `function parse(raw: any)` | `function parse(raw: unknown)` followed by a type guard or schema validator. |
| `value as any` | Narrow with `typeof`, `in`, discriminated unions, or a small predicate (`isUser(value): value is User`). |
| `payload as unknown as Target` | Parse/validate untrusted shapes at the boundary instead of force-casting across unrelated types. |
| `// @ts-nocheck` | Re-enable checking and isolate only the failing lines with typed fixes or scoped `@ts-expect-error` comments. |
| `// @ts-ignore` | Fix the underlying type error; if blocked by an upstream bug, use `// @ts-expect-error -- <ticket/reason>`. |

Avoid trading one escape hatch for another (for example, replacing `as any` with `as unknown as T` or `Record<string, any>`).

## Non-Null Assertions and Error Swallowing

- **Non-null assertions (`!.`, `![`, `!(`):**
  - Acceptable occasionally right after an external invariant the compiler cannot model (and even then, a runtime guard is safer).
  - Default ceiling is `2` per file (`--max-non-null 2`). Exceeding the ceiling signals repeated assumptions about nullable maps, DOM lookups, or optional API fields.
  - Prefer optional chaining (`?.`), nullish coalescing (`??`), early returns (`if (!item) return;`), or a typed assertion helper that throws a contextual error.
- **Empty `catch {}` blocks:**
  - Never discard caught errors silently. Either handle the specific expected error, rethrow unexpected failures, or log/surface a structured failure result.

## Floating Unhandled Promises

Because floating promises depend on return-type resolution across functions and wrappers, verify them manually alongside the static scan:

- Look for calls to async functions, `.then(...)` chains without `.catch(...)`, and fire-and-forget timers/handlers that return a `Promise`.
- Resolve each intentionally:
  - `await doWork()` inside an `async` function with error handling, or
  - `void doWork().catch(handleError)` when intentionally fire-and-forget.
- Pair this skill with a type-aware linter rule (such as floating-promise checks) in CI for full call-graph coverage.

## Incremental Hardening Strategy

1. **Freeze new regressions first:** Gate PRs so no new `@ts-nocheck`, `as any`, `as unknown as`, or `"strict": false` overrides land.
2. **Fix compiler configs:** Enable `"strict": true` on root and leaf configs, confirming each `extends` chain.
3. **Eliminate escape hatches:** Replace double casts and `as any` at external I/O boundaries using `unknown` plus validation.
4. **Tighten hygiene:** Replace unexplained `@ts-ignore` comments, prune `!.` assertions past the ceiling, and handle empty `catch {}` blocks.
5. **Roll out `noUncheckedIndexedAccess`:** Enable per package or directory once core `strict` violations reach zero.
