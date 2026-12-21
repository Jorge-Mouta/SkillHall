---
name: invoice-reconciliation-auditor
description: Audit CSV and JSON invoice, receipt, and accounts-payable ledger batches (optionally matched against a purchase-order batch) for duplicate invoice numbers, subtotal plus tax versus total arithmetic mismatches using exact Decimal math, mixed or missing ISO-4217 currency codes, invalid or future-skewed dates, negative amounts without credit-note type, and orphan or exceeded PO references. Use when reconciling AP batches, validating vendor invoices before payment runs, or gating ledger imports. Do not use for auditing SaaS 5-year financial models, auditing Stripe webhook HMAC signatures, filing tax returns or giving certified accounting advice, or profiling generic ML datasets.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "invoice,reconciliation,accounts-payable,ledger,decimal,purchase-order,audit"
  status: "VERIFIED"
---

# invoice-reconciliation-auditor

Audit accounts-payable invoice, receipt, and ledger batches deterministically before payment approval or ERP import. Use exact `decimal.Decimal` arithmetic (never binary floats), enforce ISO-4217 currency hygiene, and cross-check purchase-order references when a PO batch is available.

## Inputs Expected

- Primary invoice or ledger batch file (`.csv` or `.json`), or inline sample records when script execution is unavailable.
- Optional purchase-order batch file (`--po-file <path>`) in `.csv` or `.json` format for three-way/two-way reference and cap checks.
- Optional tolerance (`--tolerance`, default `0.01`), reference date (`--reference-date YYYY-MM-DD`), and future-date skew limit (`--max-future-days`, default `7`).

## Abstract Capability Contract

- `list_workspace`: locate invoice, receipt, and purchase-order batch files without modifying source ledgers.
- `read_target`: inspect column headers, document types, currency fields, and batch record samples.
- `search_corpus`: check remittance notes, credit-memo mappings, or PO amendments referenced by discrepancies.
- `run_verifier`: execute `scripts/audit_invoice_batch.py` in `--dry-run` or strict mode to produce deterministic `Decimal`-exact findings.
- `propose_diff`: emit minimal correction schedules or hold lists without silently mutating ledger figures.
- `verify_state`: confirm raw verifier JSON counts, totals, PO coverage, and exception statuses directly from disk.
- `emit_report`: output a prioritized reconciliation verdict (`RECONCILED`, `DISCREPANCIES-FOUND`, `BLOCKED`) with actionable holds.

## Execution Protocol

1. Load `references/invoice-reconciliation-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` taxonomy, exact `Decimal` tolerance rules, ISO-4217 checks, credit-note handling, and PO matching workflow.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_invoice_batch.py <invoices-file> --dry-run --format json`
   - Include `--po-file <po-file>` whenever a purchase-order batch is supplied.
   - Pass `--tolerance <decimal>` or `--reference-date YYYY-MM-DD` only when contract terms or historical backfills require explicit bounds.
   - To enforce a non-zero exit gate on `CRITICAL` findings in CI or pre-payment pipelines, re-run without `--dry-run`: `python scripts/audit_invoice_batch.py <invoices-file> --format json`.
3. Inspect core ledger integrity findings:
   - Duplicate `invoice_id` entries (`CRITICAL`) — separate true double-billing from legitimate split-line records sharing a parent ID.
   - `subtotal + tax != total` exceeding tolerance (`CRITICAL`) — verify rounding policy and unstated discounts/fees using exact `Decimal` math.
   - Missing required vendor or date fields (`CRITICAL`), unparseable dates (`CRITICAL`), and future-skewed invoice dates (`MODERATE`).
   - Negative totals or negative line amounts on non-credit-note documents (`CRITICAL`).
4. Review currency hygiene:
   - Flag missing currency fields (`MODERATE`), non-ISO-4217 codes (`MODERATE`), and mixed currencies within a single batch (`MODERATE`).
5. Verify purchase-order alignment when `--po-file` is provided:
   - Flag orphan `po_id` references absent from the PO batch (`CRITICAL`).
   - Flag single or cumulative invoice totals exceeding the authorized PO amount beyond tolerance (`CRITICAL`).
   - Flag invoice-versus-PO currency mismatches (`MODERATE`).
6. Emit a hold-and-resolve plan separating payment blockers (`CRITICAL`), vendor clarifications (`MODERATE`), and informational hygiene notes (`MINOR`). Never auto-adjust totals or delete duplicate rows without accounting sign-off.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt payment-readiness sign-off instead of guessing when:

1. **Missing or unreadable batch**: No invoice file or inline dataset is supplied, the path does not exist, or the file format is unsupported.
2. **Unresolved arithmetic or duplicate blocker**: Any `CRITICAL` duplicate `invoice_id`, `subtotal + tax != total` mismatch, or negative non-credit-note total remains unexplained.
3. **Orphan or exceeded purchase order**: An invoice references an unknown `po_id` or cumulative invoices exceed the PO ceiling without a documented amendment.
4. **Silent ledger mutation request**: A caller asks to overwrite invoice amounts, strip duplicates, or waive PO caps automatically without documented approval.
5. **Post-compaction or multi-batch drift**: During multi-batch reconciliation or after context compaction, stop issuing approvals until totals and verifier JSON are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/invoice-reconciliation-rules.md` manually line by line using exact decimal arithmetic (never rounded mental floats), print `python scripts/audit_invoice_batch.py <invoices-file> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window or large ledger:** Process one vendor or currency slice per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | INVOICE: <id> | ACTION: <minimal hold or clarification>`
- **Post-compaction re-anchoring:** After compaction or lost session state on a multi-batch run, re-anchor via `read_target` on the source invoice/PO files and re-run `verify_state` on the latest verifier JSON output on disk before summarizing counts or approving release.

## Output Contract

```markdown
## Invoice Reconciliation Audit - <batch>

### Verdict & Summary
- Verdict: `RECONCILED` | `DISCREPANCIES-FOUND` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `invoices=<n> | pos=<n> | critical=<n> | moderate=<n> | minor=<n>`
- Currencies observed: `<ISO codes>`

### Findings
| Severity | Code | Invoice ID | Evidence | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |

### Hold & Resolution Plan
1. **Immediate payment holds (`CRITICAL`)**: invoices blocked from release pending vendor/AP verification.
2. **Clarifications (`MODERATE`)**: missing/mixed currencies, future-skewed dates, or PO currency mismatches.
3. **Informational follow-ups (`MINOR`)**: formatting consistency or optional metadata improvements.

### Escalations & Gaps
- Any `[ESCALATE]` items, absent PO files, or unverified rounding policies.
```

## Gotchas

- Never use IEEE-754 floating-point arithmetic (`float`) for invoice totals: `0.1 + 0.2 != 0.3` produces false mismatches and masks real penny drift.
- Mixed-currency batches cannot be summed directly into a single batch total without verified FX rates and explicit reporting currency rules.
- Credit notes legitimately carry negative totals or amounts; check `doc_type`/`type` explicitly before classifying a negative value as an error.
- Cumulative PO spend must be aggregated across all invoices sharing a `po_id`, not checked solely row by row.
- This skill audits ledger data integrity only; it does not provide tax filing guidance or certified public accounting opinions.
