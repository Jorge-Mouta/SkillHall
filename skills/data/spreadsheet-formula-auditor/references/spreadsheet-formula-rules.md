# Spreadsheet Formula Audit Rules

Reference taxonomy and offline OpenXML/CSV inspection rules for `spreadsheet-formula-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Formula Error Tokens](#formula-error-tokens)
- [Volatile Functions and Recalculation Risk](#volatile-functions-and-recalculation-risk)
- [Hardcoded Constants and Unguarded Division](#hardcoded-constants-and-unguarded-division)
- [Column Formula Consistency](#column-formula-consistency)
- [CSV Formula Injection Rules](#csv-formula-injection-rules)
- [Offline OpenXML Inspection Limits](#offline-openxml-inspection-limits)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Broken spreadsheet outputs, corrupted references, or active formula-injection payloads that corrupt numbers or expose downstream consumers. | `FORMULA_ERROR_VALUE`, `BROKEN_RANGE_REF`, `CSV_FORMULA_INJECTION` | Fail strict audit (exit `1`); block distribution or ingestion until resolved. |
| `MODERATE` | Fragile modeling practices that reduce auditability, performance, or copy-paste safety without immediately emitting an error token. | `VOLATILE_FUNCTION`, `HARDCODED_MAGIC_NUMBER`, `UNGUARDED_DIVISION`, `INCONSISTENT_COLUMN_FORMULA` | Fix before finalizing reusable templates or financial models. |

## Formula Error Tokens

Flag any cell with OpenXML type `t="e"`, any cached value matching an Excel error literal, or any formula/CSV cell containing:

- `#REF!` — deleted or invalid cell/range reference.
- `#DIV/0!` — division by zero or empty numeric denominator.
- `#VALUE!` — incompatible operand type or malformed array argument.
- `#NAME?` — misspelled function name, missing named range, or unquoted text.
- `#N/A` — missing lookup match (confirm whether `IFNA`/`XLOOKUP` fallback is expected).
- `#NUM!`, `#NULL!`, `#SPILL!`, `#CALC!` — domain, intersection, spill-range, or dynamic-array errors.

Also flag malformed range references in formula text such as empty function arguments (`SUM()`), missing start endpoint (`:B10`), or missing end endpoint (`A1:`).

## Volatile Functions and Recalculation Risk

Volatile functions recalculate on every workbook change, slow large models, and obscure dependency tracing:

- `INDIRECT(...)` — dynamic text references break auditing tools and rename refactoring; prefer `INDEX`/`MATCH` or `CHOOSE`.
- `OFFSET(...)` — volatile sliding references degrade recalculation speed; prefer structured table references or `INDEX`.
- `NOW()`, `TODAY()` — non-deterministic timestamps alter outputs on reopen; isolate in a single dated control cell.
- `RAND()`, `RANDBETWEEN(...)` — non-reproducible random draws break reconciliation.
- `VOLATILE`, `INFO(...)`, `CELL(...)` — environment-dependent or custom volatile triggers.

String literals inside double quotes (for example `"INDIRECT COST"`) are ignored to avoid false positives.

## Hardcoded Constants and Unguarded Division

- **Hardcoded magic numbers:** Arithmetic expressions containing numeric literals other than `0`, `1`, or `-1` directly attached to `+`, `-`, `*`, `/`, or `^` (for example `=A2*0.185` or `=B5*1.08`). Extract mutable rates, thresholds, fees, and multipliers into named assumption cells.
- **Function arguments:** Positional parameters such as `ROUND(A2, 2)` are not flagged unless paired with an arithmetic operator.
- **Unguarded division:** Flag `/` operators whose denominator references a cell or expression (for example `=A2/B2` or `=SUM(A1:A5)/COUNT(A1:A5)`) unless the formula includes a guard (`IFERROR`, `IFNA`, or `IF(...=0`, `IF(...<>0`, `IF(...>0`, `IF(...<0`). Division by a non-zero constant literal (for example `=A2/12`) does not trigger an unguarded-division finding.

## Column Formula Consistency

Normalize each formula into a relative R1C1-style signature based on its cell coordinate:

1. Replace absolute/relative cell references with offsets from the current cell (`R[dr]C[dc]` for relative parts, fixed coordinates for `$`-anchored parts).
2. Group formula cells by column within each worksheet.
3. When a column contains at least three formula-band cells and a dominant normalized signature accounts for the majority (at least two cells and 60% of formula rows), flag any other formula cell in the same column whose signature diverges.
4. Also flag numeric hardcoded values sitting between formula rows sharing the dominant signature, because manual overwrites frequently mask broken roll-ups.

Always review flagged outliers manually before overwriting them—an intentional subtotal, override, or first-row opening balance may legitimately differ.

## CSV Formula Injection Rules

Desktop spreadsheet applications evaluate cell text beginning with formula triggers:

- **Always `CRITICAL`:** cells beginning (even after leading spaces, tabs, or CR) with `=CMD`, `=HYPERLINK`, `=DDE`, `=WEBSERVICE`, `=IMPORTXML`, `=IMPORTHTML`, `=IMPORTDATA`, `=IMPORTRANGE`, `=RTD`, or `@SUM(`.
- **Strict mode (`--check-csv-injection`):** flag any cell starting with `=`, `+`, `-`, or `@` that is not a plain signed numeric value (such as `-42.5` or `+10`) or a lone `-` dash placeholder.
- **Remediation:** strip dangerous payloads or prefix untrusted exported text with a leading apostrophe (`'`) or export through a typed format when downstream consumers require literal strings.

## Offline OpenXML Inspection Limits

- Parsed strictly with Python 3.10+ stdlib (`zipfile` + `xml.etree.ElementTree` + `csv`). No third-party spreadsheet library is required.
- Rejects XML archive members exceeding `20,000,000` uncompressed bytes or containing `<!DOCTYPE` / `<!ENTITY` declarations to protect against malformed or oversized payloads.
- External linked workbooks, embedded VBA macros (`.xlsm`), and formula recalculation are out of scope for offline static inspection and must trigger `[ESCALATE]` when required for a final numeric sign-off.
