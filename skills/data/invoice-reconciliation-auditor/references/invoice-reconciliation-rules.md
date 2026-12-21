# Invoice Reconciliation Rules

Reference taxonomy, exact arithmetic rules, ISO-4217 checks, and purchase-order matching criteria for `invoice-reconciliation-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Exact Decimal Arithmetic & Tolerance](#exact-decimal-arithmetic--tolerance)
- [Currency & ISO-4217 Hygiene](#currency--iso-4217-hygiene)
- [Dates, Required Fields, and Credit Notes](#dates-required-fields-and-credit-notes)
- [Purchase-Order Matching Rules](#purchase-order-matching-rules)
- [Reconciliation Decision Tree](#reconciliation-decision-tree)

## Severity Taxonomy

| Severity | Definition | Finding Codes | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Integrity defects that risk double payment, ledger imbalance, unauthorized spend, or invalid posting. | `DUPLICATE_INVOICE_ID`, `ARITHMETIC_MISMATCH`, `INVALID_AMOUNT`, `NEGATIVE_NON_CREDIT_NOTE`, `MISSING_REQUIRED_FIELD`, `INVALID_INVOICE_DATE`, `ORPHAN_PO_REFERENCE`, `PO_AMOUNT_EXCEEDED` | Place invoice on immediate payment hold and emit `[ESCALATE]` if unresolved. |
| `MODERATE` | Ambiguities or policy deviations requiring vendor/AP confirmation before release. | `MISSING_CURRENCY`, `INVALID_CURRENCY_CODE`, `MIXED_CURRENCY_BATCH`, `FUTURE_SKEWED_DATE`, `PO_CURRENCY_MISMATCH` | Clarify with vendor or treasury; document approved FX/exception handling. |
| `MINOR` | Low-risk hygiene anomalies that do not block arithmetic accuracy or payment authorization. | `MINOR_ROUNDING_DIFF`, `OPTIONAL_METADATA_MISSING` | Track for batch-cleanup or vendor onboarding follow-up. |

Never downgrade an unexplained duplicate `invoice_id`, arithmetic mismatch, or PO ceiling breach into `MINOR` to force a batch through payment approval.

## Exact Decimal Arithmetic & Tolerance

- Parse all monetary amounts (`subtotal`, `tax`, `total`, `po_amount`, line item amounts) as `decimal.Decimal` directly from raw strings (strip commas and leading currency whitespace without converting through `float`).
- Core identity check per invoice:
  - `expected_total = subtotal + tax`
  - `diff = abs(expected_total - total)`
- Default rounding tolerance is `0.01` (`$0.01` / 1 minor unit).
  - If `diff > tolerance`: emit `CRITICAL` (`ARITHMETIC_MISMATCH`).
  - If `0 < diff <= tolerance`: record an informational note if needed, but do not fail the arithmetic gate.
- Reject non-numeric, `NaN`, `Infinity`, or empty amount fields on required columns as `CRITICAL` (`INVALID_AMOUNT`).
- Never sum totals across different currencies without an explicitly approved FX rate table.

## Currency & ISO-4217 Hygiene

- Every invoice record should declare an explicit 3-letter uppercase ISO-4217 currency code (e.g., `USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY`, `CHF`, `MXN`, `BRL`, `SGD`, `INR`, `SEK`, `NOK`, `DKK`, `NZD`, `PLN`, `ZAR`, `HKD`, `KRW`, `CNY`).
- Missing or blank currency field -> `MODERATE` (`MISSING_CURRENCY`).
- Non-standard code (symbols like `$`, names like `dollars`, wrong length, or unknown 3-letter code) -> `MODERATE` (`INVALID_CURRENCY_CODE`).
- More than one valid ISO currency inside the same invoice batch -> `MODERATE` (`MIXED_CURRENCY_BATCH`). Require separate per-currency subtotals or a documented FX conversion ledger.

## Dates, Required Fields, and Credit Notes

- **Required identifiers & metadata:**
  - `invoice_id` (or `invoice_number` / `id`) must be present and unique within the batch. Duplicate values -> `CRITICAL` (`DUPLICATE_INVOICE_ID`).
  - `vendor` (or `vendor_name` / `supplier`) must be non-empty -> `CRITICAL` (`MISSING_REQUIRED_FIELD`).
  - `date` (or `invoice_date` / `issue_date`) must be non-empty -> `CRITICAL` (`MISSING_REQUIRED_FIELD`).
- **Date validation:**
  - Accept ISO-8601 date strings (`YYYY-MM-DD`, or `YYYY-MM-DDTHH:MM:SS...` date prefix). Unparseable dates -> `CRITICAL` (`INVALID_INVOICE_DATE`).
  - Flag invoice dates more than `--max-future-days` (default `7`) ahead of `--reference-date` (default today) -> `MODERATE` (`FUTURE_SKEWED_DATE`).
- **Credit notes vs. negative invoices:**
  - Recognized credit-note markers in `type`/`doc_type`/`document_type`: `credit_note`, `credit-note`, `credit`, `credit_memo`, `credit-memo`, `refund`.
  - Negative `total`, `subtotal`, `tax`, or line-item amounts on a document **not** marked as a credit note -> `CRITICAL` (`NEGATIVE_NON_CREDIT_NOTE`).
  - On valid credit notes, ensure sign conventions are consistent when computing net cumulative PO spend.

## Purchase-Order Matching Rules

When `--po-file` is provided:

1. Build a lookup table of purchase orders keyed by `po_id` (or `po_number` / `id`), storing authorized `amount` (`Decimal`) and optional `currency`.
2. For each invoice carrying a non-empty `po_id`:
   - If `po_id` is not present in the PO table -> `CRITICAL` (`ORPHAN_PO_REFERENCE`).
   - If both invoice and PO specify currencies and they differ -> `MODERATE` (`PO_CURRENCY_MISMATCH`).
3. Aggregate **cumulative** invoice `total` per `po_id` across the entire batch (respecting credit notes as negative offsets when signed negatively):
   - If `cumulative_total - po_amount > tolerance` -> `CRITICAL` (`PO_AMOUNT_EXCEEDED`).
   - Include both single-invoice overrun and multi-invoice cumulative overrun in the evidence string.

## Reconciliation Decision Tree

1. **Ingest & validate inputs (read-only):** Run `python scripts/audit_invoice_batch.py <invoices-file> [--po-file <po-file>] --dry-run --format json`.
2. **Check structural blockers:** If the file is missing, malformed, or lacks required columns, emit `[ESCALATE]` and stop with verdict `BLOCKED`.
3. **Evaluate `CRITICAL` exceptions:** Any duplicate invoice ID, arithmetic mismatch, invalid amount, invalid date, missing vendor/date, negative non-credit-note, orphan PO, or exceeded PO sets verdict to `DISCREPANCIES-FOUND` (exit `1` in strict mode).
4. **Evaluate `MODERATE` exceptions:** Missing/invalid/mixed currencies, future-skewed dates, or PO currency mismatches also require disposition before finalizing release.
5. **Confirm resolution & re-verify:** Only after corrected vendor documents or formal AP waivers are applied to disk should the auditor re-run `scripts/audit_invoice_batch.py` without `--dry-run` to confirm `RECONCILED` (exit `0`).
