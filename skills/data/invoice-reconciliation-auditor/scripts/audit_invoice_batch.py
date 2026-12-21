#!/usr/bin/env python3
"""Deterministic, offline, read-only invoice reconciliation auditor.

Python 3.10+ stdlib only. Uses exact decimal.Decimal arithmetic (never float).
Never modifies, creates, or deletes input ledger files.

Checks:
  - Duplicate invoice_id (CRITICAL)
  - Missing vendor or date fields (CRITICAL)
  - Invalid invoice date format (CRITICAL)
  - Future-skewed invoice date beyond --max-future-days (MODERATE)
  - Invalid/non-finite numeric amounts (CRITICAL)
  - subtotal + tax != total exceeding --tolerance (CRITICAL)
  - Missing or non-ISO-4217 currency code (MODERATE)
  - Mixed ISO-4217 currency codes within a batch (MODERATE)
  - Negative total/subtotal/tax or negative line item on non-credit-note (CRITICAL)
  - With --po-file: orphan po_id reference (CRITICAL), exceeded PO amount (CRITICAL),
    and PO currency mismatch (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing file, or unsupported/malformed input
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

ISO_4217_CODES: Set[str] = {
    "AED", "ARS", "AUD", "BDT", "BGN", "BHD", "BRL", "CAD", "CHF", "CLP",
    "CNY", "COP", "CZK", "DKK", "EGP", "EUR", "GBP", "HKD", "HUF", "IDR",
    "ILS", "INR", "ISK", "JPY", "KES", "KRW", "KWD", "MAD", "MXN", "MYR",
    "NGN", "NOK", "NZD", "PEN", "PHP", "PKR", "PLN", "QAR", "RON", "RUB",
    "SAR", "SEK", "SGD", "THB", "TRY", "TWD", "TZS", "UAH", "USD", "UYU",
    "VND", "ZAR",
}

CREDIT_NOTE_TYPES: Set[str] = {
    "credit_note",
    "credit-note",
    "credit",
    "credit_memo",
    "credit-memo",
    "refund",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
SUPPORTED_EXTENSIONS = {".csv", ".json"}


@dataclass
class Finding:
    severity: str
    code: str
    invoice_id: str
    row: int
    message: str
    suggestion: str
    evidence: Dict[str, Any] = field(default_factory=dict)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only invoice & AP ledger reconciliation auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_file",
        help="Path to invoice batch file (.csv or .json).",
    )
    parser.add_argument(
        "--po-file",
        default=None,
        help="Optional path to purchase-order batch file (.csv or .json).",
    )
    parser.add_argument(
        "--tolerance",
        default="0.01",
        help="Allowed absolute rounding tolerance as decimal string (default: 0.01).",
    )
    parser.add_argument(
        "--reference-date",
        default=None,
        help="Reference date YYYY-MM-DD for future-date checks (default: today).",
    )
    parser.add_argument(
        "--max-future-days",
        type=int,
        default=7,
        help="Max days in the future allowed for invoice dates (default: 7).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def _normalize_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {str(k).strip().lower(): v for k, v in raw.items()}


def _pick(rec: Dict[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        if key in rec:
            return rec[key]
    return None


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    text = str(value).strip()
    if not text:
        return None
    cleaned = text.replace(",", "").replace(" ", "")
    if cleaned.startswith("$"):
        cleaned = cleaned[1:]
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    return dec


def _parse_iso_date(value: str) -> Optional[date]:
    text = value.strip()
    if not text:
        return None
    date_part = text[:10]
    try:
        return date.fromisoformat(date_part)
    except ValueError:
        return None


def load_records(path: Path, container_keys: Sequence[str]) -> List[Dict[str, Any]]:
    if not path.exists() or not path.is_file():
        raise ValueError(f"File does not exist or is not a file: {path}")
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension '{ext}' for {path} (expected .csv or .json)")

    if ext == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError(f"CSV file has no header row: {path}")
            return [_normalize_record(row) for row in reader]

    raw_text = path.read_text(encoding="utf-8-sig")
    try:
        payload = json.loads(raw_text, parse_float=Decimal, parse_int=Decimal)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in {path}: {exc}") from exc

    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = None
        for key in container_keys:
            if key in payload and isinstance(payload[key], list):
                items = payload[key]
                break
        if items is None:
            raise ValueError(
                f"JSON object in {path} must contain a list under one of: {', '.join(container_keys)}"
            )
    else:
        raise ValueError(f"JSON root in {path} must be a list or object containing records")

    records: List[Dict[str, Any]] = []
    for idx, entry in enumerate(items, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"Record #{idx} in {path} is not a JSON object")
        records.append(_normalize_record(entry))
    return records


def load_purchase_orders(path: Path) -> Tuple[Dict[str, Dict[str, Any]], int]:
    po_records = load_records(path, ("purchase_orders", "orders", "pos", "records", "items"))
    po_map: Dict[str, Dict[str, Any]] = {}
    for idx, rec in enumerate(po_records, start=1):
        po_id = _clean_str(_pick(rec, ("po_id", "po_number", "order_id", "id")))
        if not po_id:
            raise ValueError(f"Purchase order row #{idx} in {path} is missing po_id")
        raw_amount = _pick(rec, ("amount", "total", "authorized_amount", "po_amount", "limit"))
        amount = _parse_decimal(raw_amount)
        if amount is None:
            raise ValueError(f"Purchase order '{po_id}' in {path} has invalid amount: {raw_amount!r}")
        currency = _clean_str(_pick(rec, ("currency", "currency_code"))).upper()
        po_map[po_id] = {"amount": amount, "currency": currency}
    return po_map, len(po_records)


def audit_invoices(
    invoices: List[Dict[str, Any]],
    po_map: Optional[Dict[str, Dict[str, Any]]],
    tolerance: Decimal,
    ref_date: date,
    max_future_days: int,
) -> Tuple[List[Finding], List[str]]:
    findings: List[Finding] = []
    seen_ids: Dict[str, int] = {}
    observed_currencies: Set[str] = set()
    po_spend: Dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    po_invoice_refs: Dict[str, List[str]] = defaultdict(list)
    max_allowed_date = ref_date + timedelta(days=max_future_days)

    for row_num, rec in enumerate(invoices, start=1):
        inv_id = _clean_str(_pick(rec, ("invoice_id", "invoice_number", "id")))
        display_id = inv_id or f"<row-{row_num}>"

        if not inv_id:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_REQUIRED_FIELD",
                    invoice_id=display_id,
                    row=row_num,
                    message="Missing invoice_id field.",
                    suggestion="Populate a unique invoice_id before payment approval.",
                    evidence={"field": "invoice_id"},
                )
            )
        elif inv_id in seen_ids:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DUPLICATE_INVOICE_ID",
                    invoice_id=inv_id,
                    row=row_num,
                    message=f"Duplicate invoice_id '{inv_id}' also seen on row {seen_ids[inv_id]}.",
                    suggestion="Hold payment and verify whether this is double-billing or a split line.",
                    evidence={"first_row": seen_ids[inv_id], "duplicate_row": row_num},
                )
            )
        else:
            seen_ids[inv_id] = row_num

        vendor = _clean_str(_pick(rec, ("vendor", "vendor_name", "supplier", "payee")))
        if not vendor:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_REQUIRED_FIELD",
                    invoice_id=display_id,
                    row=row_num,
                    message="Missing vendor/supplier field.",
                    suggestion="Add the legal vendor name before posting.",
                    evidence={"field": "vendor"},
                )
            )

        raw_date = _clean_str(_pick(rec, ("date", "invoice_date", "issue_date")))
        if not raw_date:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_REQUIRED_FIELD",
                    invoice_id=display_id,
                    row=row_num,
                    message="Missing invoice date field.",
                    suggestion="Provide an ISO-8601 date (YYYY-MM-DD).",
                    evidence={"field": "date"},
                )
            )
        else:
            parsed_date = _parse_iso_date(raw_date)
            if parsed_date is None:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_INVOICE_DATE",
                        invoice_id=display_id,
                        row=row_num,
                        message=f"Invalid invoice date '{raw_date}'.",
                        suggestion="Normalize invoice date to ISO-8601 format (YYYY-MM-DD).",
                        evidence={"raw_date": raw_date},
                    )
                )
            elif parsed_date > max_allowed_date:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="FUTURE_SKEWED_DATE",
                        invoice_id=display_id,
                        row=row_num,
                        message=(
                            f"Invoice date {parsed_date.isoformat()} exceeds reference date "
                            f"{ref_date.isoformat()} by more than {max_future_days} days."
                        ),
                        suggestion="Confirm invoice issue date with vendor before posting.",
                        evidence={
                            "invoice_date": parsed_date.isoformat(),
                            "reference_date": ref_date.isoformat(),
                            "max_future_days": max_future_days,
                        },
                    )
                )

        doc_type = _clean_str(_pick(rec, ("doc_type", "document_type", "type"))).lower()
        is_credit_note = doc_type in CREDIT_NOTE_TYPES

        raw_currency = _clean_str(_pick(rec, ("currency", "currency_code"))).upper()
        if not raw_currency:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_CURRENCY",
                    invoice_id=display_id,
                    row=row_num,
                    message="Missing currency code.",
                    suggestion="Specify an explicit 3-letter ISO-4217 currency code (e.g., USD, EUR).",
                )
            )
        elif raw_currency not in ISO_4217_CODES:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="INVALID_CURRENCY_CODE",
                    invoice_id=display_id,
                    row=row_num,
                    message=f"Non-ISO-4217 currency code '{raw_currency}'.",
                    suggestion="Replace with a valid 3-letter uppercase ISO-4217 currency code.",
                    evidence={"currency": raw_currency},
                )
            )
        else:
            observed_currencies.add(raw_currency)

        raw_subtotal = _pick(rec, ("subtotal", "sub_total", "net_amount"))
        raw_tax = _pick(rec, ("tax", "tax_amount", "vat"))
        raw_total = _pick(rec, ("total", "total_amount", "gross_amount", "amount"))

        subtotal = _parse_decimal(raw_subtotal)
        tax = _parse_decimal(raw_tax) if raw_tax not in (None, "") else Decimal("0")
        total = _parse_decimal(raw_total)

        if subtotal is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_AMOUNT",
                    invoice_id=display_id,
                    row=row_num,
                    message=f"Missing or invalid subtotal amount: {raw_subtotal!r}.",
                    suggestion="Provide a valid decimal numeric subtotal.",
                    evidence={"field": "subtotal", "raw": str(raw_subtotal)},
                )
            )
        if tax is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_AMOUNT",
                    invoice_id=display_id,
                    row=row_num,
                    message=f"Invalid tax amount: {raw_tax!r}.",
                    suggestion="Provide a valid decimal numeric tax value (0 if tax-exempt).",
                    evidence={"field": "tax", "raw": str(raw_tax)},
                )
            )
        if total is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_AMOUNT",
                    invoice_id=display_id,
                    row=row_num,
                    message=f"Missing or invalid total amount: {raw_total!r}.",
                    suggestion="Provide a valid decimal numeric total.",
                    evidence={"field": "total", "raw": str(raw_total)},
                )
            )

        if subtotal is not None and tax is not None and total is not None:
            expected_total = subtotal + tax
            diff = abs(expected_total - total)
            if diff > tolerance:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ARITHMETIC_MISMATCH",
                        invoice_id=display_id,
                        row=row_num,
                        message=(
                            f"subtotal ({subtotal}) + tax ({tax}) = {expected_total}, "
                            f"which differs from total ({total}) by {diff} (tolerance {tolerance})."
                        ),
                        suggestion="Hold invoice and reconcile rounding, discounts, or missing tax lines.",
                        evidence={
                            "subtotal": str(subtotal),
                            "tax": str(tax),
                            "expected_total": str(expected_total),
                            "reported_total": str(total),
                            "difference": str(diff),
                            "tolerance": str(tolerance),
                        },
                    )
                )

        if not is_credit_note:
            neg_fields: List[str] = []
            if subtotal is not None and subtotal < Decimal("0"):
                neg_fields.append(f"subtotal={subtotal}")
            if tax is not None and tax < Decimal("0"):
                neg_fields.append(f"tax={tax}")
            if total is not None and total < Decimal("0"):
                neg_fields.append(f"total={total}")
            raw_lines = _pick(rec, ("lines", "line_items", "items"))
            if isinstance(raw_lines, list):
                for l_idx, line in enumerate(raw_lines, start=1):
                    if isinstance(line, dict):
                        norm_line = _normalize_record(line)
                        line_amt = _parse_decimal(_pick(norm_line, ("amount", "total", "line_total")))
                        if line_amt is not None and line_amt < Decimal("0"):
                            neg_fields.append(f"line[{l_idx}]={line_amt}")
            if neg_fields:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="NEGATIVE_NON_CREDIT_NOTE",
                        invoice_id=display_id,
                        row=row_num,
                        message=(
                            f"Negative amount(s) ({', '.join(neg_fields)}) on non-credit-note "
                            f"document type '{doc_type or 'invoice'}'."
                        ),
                        suggestion="Reclassify as credit_note or correct the sign after vendor confirmation.",
                        evidence={"negative_fields": neg_fields, "doc_type": doc_type or "invoice"},
                    )
                )

        if po_map is not None:
            po_id = _clean_str(_pick(rec, ("po_id", "po_number", "purchase_order")))
            if po_id:
                if po_id not in po_map:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="ORPHAN_PO_REFERENCE",
                            invoice_id=display_id,
                            row=row_num,
                            message=f"Invoice references unknown purchase order '{po_id}'.",
                            suggestion="Verify PO number or supply the missing approved PO record.",
                            evidence={"po_id": po_id},
                        )
                    )
                else:
                    po_info = po_map[po_id]
                    po_curr = po_info["currency"]
                    if raw_currency and po_curr and raw_currency in ISO_4217_CODES and raw_currency != po_curr:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="PO_CURRENCY_MISMATCH",
                                invoice_id=display_id,
                                row=row_num,
                                message=f"Invoice currency '{raw_currency}' differs from PO '{po_id}' currency '{po_curr}'.",
                                suggestion="Verify FX conversion rules against the purchase order.",
                                evidence={"po_id": po_id, "invoice_currency": raw_currency, "po_currency": po_curr},
                            )
                        )
                    if total is not None:
                        po_spend[po_id] += total
                        po_invoice_refs[po_id].append(display_id)

    if len(observed_currencies) > 1:
        sorted_currencies = sorted(observed_currencies)
        findings.append(
            Finding(
                severity="MODERATE",
                code="MIXED_CURRENCY_BATCH",
                invoice_id="<batch>",
                row=0,
                message=f"Batch mixes multiple ISO-4217 currencies: {', '.join(sorted_currencies)}.",
                suggestion="Split payment runs by currency or attach an approved FX conversion table.",
                evidence={"currencies": sorted_currencies},
            )
        )

    if po_map is not None:
        for po_id, cumulative in sorted(po_spend.items()):
            po_amount = po_map[po_id]["amount"]
            overrun = cumulative - po_amount
            if overrun > tolerance:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PO_AMOUNT_EXCEEDED",
                        invoice_id=",".join(po_invoice_refs[po_id]),
                        row=0,
                        message=(
                            f"Cumulative invoices for PO '{po_id}' total {cumulative}, "
                            f"exceeding authorized PO amount {po_amount} by {overrun}."
                        ),
                        suggestion="Hold over-billed invoices until an approved PO amendment is issued.",
                        evidence={
                            "po_id": po_id,
                            "po_amount": str(po_amount),
                            "cumulative_invoiced": str(cumulative),
                            "overrun": str(overrun),
                            "invoices": po_invoice_refs[po_id],
                        },
                    )
                )

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.row, f.code, f.invoice_id))
    return findings, sorted(observed_currencies)


def render_text(report: Dict[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        f"Verdict: {report['verdict']} (dry_run={report['dry_run']})",
        (
            f"Counts: invoices={counts['invoices']} | pos={counts['pos']} | "
            f"critical={counts['critical']} | moderate={counts['moderate']} | minor={counts['minor']}"
        ),
        f"Currencies: {', '.join(report['currencies']) or 'none'}",
    ]
    if not report["findings"]:
        lines.append("Findings: none")
        return "\n".join(lines)
    lines.append("Findings:")
    for f in report["findings"]:
        lines.append(
            f"  [{f['severity']}] {f['code']} invoice={f['invoice_id']} row={f['row']}: {f['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    tolerance = _parse_decimal(args.tolerance)
    if tolerance is None or tolerance < Decimal("0"):
        print(f"ERROR: invalid --tolerance value: {args.tolerance!r}", file=sys.stderr)
        return 2

    if args.reference_date is not None:
        ref_date = _parse_iso_date(args.reference_date)
        if ref_date is None:
            print(f"ERROR: invalid --reference-date value (expected YYYY-MM-DD): {args.reference_date!r}", file=sys.stderr)
            return 2
    else:
        ref_date = date.today()

    if args.max_future_days < 0:
        print(f"ERROR: --max-future-days must be >= 0, got {args.max_future_days}", file=sys.stderr)
        return 2

    target_path = Path(args.target_file)
    try:
        invoices = load_records(target_path, ("invoices", "records", "items", "receipts"))
        po_map: Optional[Dict[str, Dict[str, Any]]] = None
        po_count = 0
        if args.po_file:
            po_map, po_count = load_purchase_orders(Path(args.po_file))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    findings, currencies = audit_invoices(
        invoices=invoices,
        po_map=po_map,
        tolerance=tolerance,
        ref_date=ref_date,
        max_future_days=args.max_future_days,
    )

    critical = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in findings if f.severity == "MODERATE")
    minor = sum(1 for f in findings if f.severity == "MINOR")
    verdict = "DISCREPANCIES-FOUND" if (critical > 0 or moderate > 0) else "RECONCILED"

    report: Dict[str, Any] = {
        "target": str(target_path),
        "po_file": args.po_file,
        "dry_run": args.dry_run,
        "reference_date": ref_date.isoformat(),
        "tolerance": str(tolerance),
        "verdict": verdict,
        "currencies": currencies,
        "counts": {
            "invoices": len(invoices),
            "pos": po_count,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run or critical == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
