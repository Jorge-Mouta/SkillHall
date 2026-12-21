#!/usr/bin/env python3
"""Deterministic, offline, read-only financial model auditor.

Python 3.10+ stdlib only. Supports .csv, .json, and .xlsx (via zipfile + xml).
Never modifies source files, accesses network, or reads environment variables.

Checks:
  - FORMULA_ERROR (CRITICAL): #DIV/0!, #REF!, #VALUE!, #NAME?, #N/A, #NUM!, #NULL!
  - TOTAL_MISMATCH (CRITICAL): reported vs computed gross_profit/operating_income/net_income/total
  - RATE_OUT_OF_BOUNDS (CRITICAL): churn < 0 or > 1, gross/logo retention > 1 or < 0,
    gross_margin > 1 or < -1, negative ltv/cac/ltv_cac
  - SIGN_INCONSISTENCY (MODERATE): negative revenue, positive COGS sign inversion, mixed cost signs
  - MISSING_RUNWAY_OR_BURN (MODERATE): negative net income/EBITDA without cash/burn/runway metric
  - MISSING_SCENARIOS (MINOR): missing base/bear/bull or sensitivity scenario coverage

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing/unsupported file, or parse error
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

FORMULA_ERRORS = ("#DIV/0!", "#REF!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
FORMULA_ERROR_RE = re.compile(r"#(?:DIV/0!|REF!|VALUE!|NAME\?|N/A|NUM!|NULL!)", re.IGNORECASE)
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
MAX_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024

REVENUE_KEYS = {"revenue", "total_revenue", "arr", "mrr", "sales", "bookings", "gross_revenue", "net_revenue"}
COGS_KEYS = {"cogs", "cost_of_revenue", "cost_of_goods_sold", "cost_of_sales", "direct_costs"}
OPEX_KEYS = {"opex", "operating_expenses", "total_opex", "operating_expense", "sga", "rd", "sm"}
GROSS_PROFIT_KEYS = {"gross_profit", "gp"}
OPERATING_INCOME_KEYS = {"operating_income", "ebit", "operating_profit"}
EBITDA_KEYS = {"ebitda"}
NET_INCOME_KEYS = {"net_income", "net_profit", "bottom_line"}
TAX_KEYS = {"taxes", "tax", "income_tax"}
INTEREST_KEYS = {"interest", "interest_expense"}
TOTAL_KEYS = {"total", "reported_total", "subtotal", "reported_subtotal"}

CHURN_KEYS = {"churn", "churn_rate", "monthly_churn", "annual_churn", "logo_churn", "revenue_churn"}
RETENTION_KEYS = {"retention", "retention_rate", "gross_retention", "grr", "logo_retention", "customer_retention"}
GROSS_MARGIN_KEYS = {"gross_margin", "gm"}
LTV_KEYS = {"ltv", "customer_ltv"}
CAC_KEYS = {"cac"}
LTV_CAC_KEYS = {"ltv_cac", "ltv_to_cac", "ltv_cac_ratio"}

RUNWAY_OR_BURN_TOKENS = ("runway", "burn", "cash_balance", "ending_cash", "cash_on_hand", "cash")
SCENARIO_TOKENS = ("base", "bear", "bull", "upside", "downside", "sensitivity", "scenario")


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def norm_key(raw: str) -> str:
    text = raw.strip().lower()
    text = re.sub(r"\([^)]*\)", "", text)
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return text


def is_pct_label(raw: str) -> bool:
    low = raw.lower()
    return "%" in low or low.endswith("_pct") or low.endswith("_percent") or low.endswith(" pct") or "percent" in low


def parse_number(value: Any, pct_hint: bool = False) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if math.isnan(value) or math.isinf(value):
            return None
        num = float(value)
        return num / 100.0 if pct_hint else num
    if not isinstance(value, str):
        return None

    s = value.strip()
    if not s or FORMULA_ERROR_RE.search(s):
        return None

    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()

    has_pct = s.endswith("%")
    if has_pct:
        s = s[:-1].strip()

    s = s.replace("$", "").replace(",", "").replace(" ", "")
    if s.startswith("+"):
        s = s[1:]
    try:
        num = float(s)
    except ValueError:
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    if neg:
        num = -num
    if has_pct or pct_hint:
        num /= 100.0
    return num


def contains_formula_error(value: Any) -> Optional[str]:
    if isinstance(value, str):
        match = FORMULA_ERROR_RE.search(value)
        if match:
            return match.group(0).upper()
    return None


def scan_json_errors(obj: Any, path: str, findings: List[Finding]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            scan_json_errors(v, f"{path}.{k}" if path else str(k), findings)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            scan_json_errors(item, f"{path}[{idx}]", findings)
    else:
        err = contains_formula_error(obj)
        if err:
            findings.append(
                Finding(
                    "CRITICAL",
                    "FORMULA_ERROR",
                    path or "root",
                    f"Hardcoded or cached spreadsheet error {err} found.",
                    "Resolve the broken formula or divide-by-zero input before sharing the model.",
                )
            )


def collect_tokens(obj: Any, out: List[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k).lower())
            if isinstance(v, str) and len(v) < 64:
                out.append(v.lower())
            else:
                collect_tokens(v, out)
    elif isinstance(obj, list):
        for item in obj:
            collect_tokens(item, out)
    elif isinstance(obj, str) and len(obj) < 64:
        out.append(obj.lower())


def match_key(key_raw: str, candidates: set[str]) -> bool:
    nk = norm_key(key_raw)
    base = re.sub(r"_(pct|percent)$", "", nk)
    return nk in candidates or base in candidates


def get_first_numeric(record: Dict[str, Any], candidates: set[str]) -> Tuple[Optional[str], Optional[float]]:
    for k, v in record.items():
        if match_key(k, candidates):
            num = parse_number(v, pct_hint=is_pct_label(k))
            if num is not None:
                return k, num
    return None, None


def audit_record(
    record: Dict[str, Any],
    location: str,
    tolerance: float,
    findings: List[Finding],
    state: Dict[str, Any],
) -> None:
    state["records_checked"] += 1

    # Detect runway/burn and scenario keywords
    for k, v in record.items():
        nk = norm_key(k)
        if any(tok in nk for tok in RUNWAY_OR_BURN_TOKENS):
            val = parse_number(v)
            if val is not None or (isinstance(v, str) and v.strip()):
                state["has_runway_or_burn"] = True
        if any(tok in nk for tok in SCENARIO_TOKENS):
            state["has_scenarios"] = True
        if isinstance(v, str) and any(tok in v.lower() for tok in ("base", "bear", "bull", "upside", "downside", "sensitivity")):
            state["has_scenarios"] = True

    # 1. Rate and unit-economics bounds
    for k, v in record.items():
        nk = norm_key(k)
        base = re.sub(r"_(pct|percent)$", "", nk)
        pct_hint = is_pct_label(k)
        num = parse_number(v, pct_hint=pct_hint)
        if num is None:
            continue

        if base in CHURN_KEYS:
            if num < 0.0 or num > 1.0:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "RATE_OUT_OF_BOUNDS",
                        f"{location}.{k}",
                        f"Churn rate {num:.4g} is outside valid bounds [0, 1] (0%-100%).",
                        "Verify churn formula and unit scale; negative churn belongs in net dollar retention.",
                    )
                )
        elif base in RETENTION_KEYS:
            if num < 0.0 or num > 1.0:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "RATE_OUT_OF_BOUNDS",
                        f"{location}.{k}",
                        f"Gross/logo retention {num:.4g} is outside valid bounds [0, 1] (0%-100%).",
                        "Cap gross/logo retention at 100%, or rename to NDR/NRR if expansion revenue is included.",
                    )
                )
        elif base in GROSS_MARGIN_KEYS:
            if num > 1.0 or num < -1.0:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "RATE_OUT_OF_BOUNDS",
                        f"{location}.{k}",
                        f"Gross margin {num:.4g} is outside valid bounds [-1, 1] (-100% to 100%).",
                        "Check for negative COGS, flipped numerator/denominator, or missing % scaling.",
                    )
                )
        elif base in LTV_KEYS or base in CAC_KEYS or base in LTV_CAC_KEYS:
            if num < 0.0:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "RATE_OUT_OF_BOUNDS",
                        f"{location}.{k}",
                        f"Unit-economics metric {k}={num:.4g} cannot be negative.",
                        "Verify sign and underlying contribution margin / acquisition cost inputs.",
                    )
                )

    # 2. Extract P&L lines for sign and total reconciliation
    rev_k, rev = get_first_numeric(record, REVENUE_KEYS)
    cogs_k, cogs = get_first_numeric(record, COGS_KEYS)
    gp_k, gp = get_first_numeric(record, GROSS_PROFIT_KEYS)
    opex_k, opex = get_first_numeric(record, OPEX_KEYS)
    oi_k, oi = get_first_numeric(record, OPERATING_INCOME_KEYS)
    ebitda_k, ebitda = get_first_numeric(record, EBITDA_KEYS)
    tax_k, tax = get_first_numeric(record, TAX_KEYS)
    int_k, interest = get_first_numeric(record, INTEREST_KEYS)
    ni_k, ni = get_first_numeric(record, NET_INCOME_KEYS)

    # Track signs across periods
    if rev is not None:
        if rev < 0.0:
            findings.append(
                Finding(
                    "MODERATE",
                    "SIGN_INCONSISTENCY",
                    f"{location}.{rev_k}",
                    f"Negative revenue value ({rev:.2f}) detected.",
                    "Confirm whether entry is contra-revenue/refunds or a sign inversion.",
                )
            )
    if cogs is not None and cogs != 0.0:
        state["cogs_signs"].add(1 if cogs > 0 else -1)
    if opex is not None and opex != 0.0:
        state["opex_signs"].add(1 if opex > 0 else -1)

    if cogs is not None and cogs > 0.0 and opex is not None and opex < 0.0:
        findings.append(
            Finding(
                "MODERATE",
                "SIGN_INCONSISTENCY",
                f"{location}.{cogs_k}",
                f"Positive COGS ({cogs:.2f}) conflicts with negative {opex_k} ({opex:.2f}) convention.",
                "Standardize all expense rows to a single sign convention (all negative or all positive).",
            )
        )

    # Reconcile Gross Profit
    if rev is not None and cogs is not None and gp is not None:
        expected_pos_cost = rev - cogs
        expected_neg_cost = rev + cogs
        if cogs > 0.0 and abs(gp - expected_neg_cost) <= tolerance and abs(gp - expected_pos_cost) > tolerance:
            findings.append(
                Finding(
                    "MODERATE",
                    "SIGN_INCONSISTENCY",
                    f"{location}.{gp_k}",
                    f"Positive {cogs_k} ({cogs:.2f}) appears added to {rev_k} ({rev:.2f}) giving {gp_k}={gp:.2f}.",
                    "Subtract positive COGS (revenue - cogs) or negate COGS entries.",
                )
            )
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{gp_k}",
                    f"Reported {gp_k}={gp:.2f} does not match expected revenue - cogs ({expected_pos_cost:.2f}).",
                    "Fix the gross profit formula so COGS reduces revenue.",
                )
            )
        elif abs(gp - expected_pos_cost) > tolerance and abs(gp - expected_neg_cost) > tolerance:
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{gp_k}",
                    f"Reported {gp_k}={gp:.2f} mismatches {rev_k} ({rev:.2f}) +/- {cogs_k} ({cogs:.2f}); delta={gp - expected_pos_cost:.2f}.",
                    "Reconcile gross profit line items and formula references.",
                )
            )

    # Reconcile Operating Income
    if gp is not None and opex is not None and oi is not None:
        exp_sub = gp - opex
        exp_add = gp + opex
        if abs(oi - exp_sub) > tolerance and abs(oi - exp_add) > tolerance:
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{oi_k}",
                    f"Reported {oi_k}={oi:.2f} mismatches {gp_k} ({gp:.2f}) +/- {opex_k} ({opex:.2f}).",
                    "Reconcile operating income against gross profit and operating expenses.",
                )
            )

    # Reconcile Net Income
    if ni is not None and oi is not None and (tax is not None or interest is not None):
        t_val = tax if tax is not None else 0.0
        i_val = interest if interest is not None else 0.0
        exp_sub = oi - t_val - i_val
        exp_add = oi + t_val + i_val
        if abs(ni - exp_sub) > tolerance and abs(ni - exp_add) > tolerance:
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{ni_k}",
                    f"Reported {ni_k}={ni:.2f} mismatches {oi_k} ({oi:.2f}) adjusted for interest/taxes.",
                    "Reconcile net income formula against operating income, interest, and taxes.",
                )
            )
    elif ni is not None and gp is not None and opex is not None and oi is None and tax is None and interest is None:
        exp_sub = gp - opex
        exp_add = gp + opex
        if abs(ni - exp_sub) > tolerance and abs(ni - exp_add) > tolerance:
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{ni_k}",
                    f"Reported {ni_k}={ni:.2f} mismatches {gp_k} ({gp:.2f}) +/- {opex_k} ({opex:.2f}).",
                    "Reconcile net income against gross profit and operating expenses.",
                )
            )

    # Reconcile explicit line_items vs reported total
    line_items = record.get("line_items")
    reported_total_k, reported_total = get_first_numeric(record, TOTAL_KEYS)
    if line_items is not None and reported_total is not None:
        computed: Optional[float] = None
        if isinstance(line_items, dict):
            vals = [parse_number(v) for v in line_items.values()]
            if vals and all(x is not None for x in vals):
                computed = sum(x for x in vals if x is not None)
        elif isinstance(line_items, list):
            vals = []
            for item in line_items:
                if isinstance(item, dict):
                    amt = parse_number(item.get("amount", item.get("value")))
                    vals.append(amt)
                else:
                    vals.append(parse_number(item))
            if vals and all(x is not None for x in vals):
                computed = sum(x for x in vals if x is not None)
        if computed is not None and abs(computed - reported_total) > tolerance:
            findings.append(
                Finding(
                    "CRITICAL",
                    "TOTAL_MISMATCH",
                    f"{location}.{reported_total_k}",
                    f"Reported total {reported_total:.2f} != sum(line_items) {computed:.2f} (delta={reported_total - computed:.2f}).",
                    "Audit missing or duplicated line items and fix the summary formula.",
                )
            )

    # Track negative net income / EBITDA for runway check
    if ni is not None and ni < 0.0:
        state["has_negative_profit"] = True
        state["negative_profit_locations"].append(f"{location}.{ni_k}")
    elif ni is None and ebitda is not None and ebitda < 0.0:
        state["has_negative_profit"] = True
        state["negative_profit_locations"].append(f"{location}.{ebitda_k}")


def audit_table_rows(
    rows: List[List[str]],
    sheet_name: str,
    tolerance: float,
    findings: List[Finding],
    state: Dict[str, Any],
) -> None:
    if not rows:
        return

    # 1. Scan every cell for formula errors and keywords
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, cell in enumerate(row, start=1):
            err = contains_formula_error(cell)
            if err:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "FORMULA_ERROR",
                        f"{sheet_name}!R{r_idx}C{c_idx}",
                        f"Cached spreadsheet error {err} detected in cell.",
                        "Fix the broken formula or divide-by-zero reference.",
                    )
                )
            low = cell.lower()
            if any(tok in low for tok in ("base", "bear", "bull", "upside", "downside", "sensitivity")):
                state["has_scenarios"] = True
            if any(tok in low for tok in RUNWAY_OR_BURN_TOKENS):
                state["has_runway_or_burn"] = True

    # Determine whether table is column-oriented (headers are metrics) or row-oriented (col 0 is metric label)
    header = [c.strip() for c in rows[0]]
    header_metric_hits = sum(
        1
        for h in header
        if match_key(h, REVENUE_KEYS | COGS_KEYS | OPEX_KEYS | GROSS_PROFIT_KEYS | NET_INCOME_KEYS | CHURN_KEYS | RETENTION_KEYS | GROSS_MARGIN_KEYS | LTV_KEYS | CAC_KEYS)
    )

    if header_metric_hits >= 2:
        for r_idx, row in enumerate(rows[1:], start=2):
            if not any(cell.strip() for cell in row):
                continue
            rec: Dict[str, Any] = {}
            for col_idx, col_name in enumerate(header):
                if col_name and col_idx < len(row):
                    rec[col_name] = row[col_idx]
            audit_record(rec, f"{sheet_name}!R{r_idx}", tolerance, findings, state)
        return

    # Row-oriented financial statement: col 0 = line item label, cols 1..N = periods
    max_cols = max((len(r) for r in rows), default=0)
    if max_cols < 2:
        return

    # Transpose each period column into a record dict
    for c_idx in range(1, max_cols):
        period_label = rows[0][c_idx].strip() if c_idx < len(rows[0]) and rows[0][c_idx].strip() else f"C{c_idx + 1}"
        rec = {}
        for r_idx, row in enumerate(rows[1:], start=2):
            if not row or not row[0].strip():
                continue
            label = row[0].strip()
            val = row[c_idx].strip() if c_idx < len(row) else ""
            if val != "":
                rec[label] = val
        if rec:
            audit_record(rec, f"{sheet_name}!{period_label}", tolerance, findings, state)

    # Also check vertical Total / Subtotal rows against contiguous numeric rows above
    for c_idx in range(1, max_cols):
        period_label = rows[0][c_idx].strip() if c_idx < len(rows[0]) and rows[0][c_idx].strip() else f"C{c_idx + 1}"
        bucket: List[float] = []
        for r_idx, row in enumerate(rows[1:], start=2):
            label = row[0].strip() if row else ""
            val = parse_number(row[c_idx]) if c_idx < len(row) else None
            nk = norm_key(label)
            if not label:
                bucket = []
                continue
            if nk in ("total", "subtotal", "reported_total", "grand_total") or nk.startswith("total_") or nk.startswith("subtotal_"):
                if val is not None and len(bucket) >= 2:
                    computed = sum(bucket)
                    if abs(val - computed) > tolerance:
                        findings.append(
                            Finding(
                                "CRITICAL",
                                "TOTAL_MISMATCH",
                                f"{sheet_name}!R{r_idx}C{c_idx + 1} ({label}/{period_label})",
                                f"Reported {label}={val:.2f} != sum of preceding rows {computed:.2f} (delta={val - computed:.2f}).",
                                "Verify line items included in the total/subtotal formula.",
                            )
                        )
                bucket = []
            elif val is not None and not is_pct_label(label) and norm_key(label) not in (CHURN_KEYS | RETENTION_KEYS | GROSS_MARGIN_KEYS):
                bucket.append(val)


def load_csv_rows(path: Path) -> List[List[str]]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8", errors="replace")
    return [row for row in csv.reader(text.splitlines()) if any(c.strip() for c in row)]


def _col_letters_to_index(col: str) -> int:
    idx = 0
    for ch in col.upper():
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def load_xlsx_sheets(path: Path) -> List[Tuple[str, List[List[str]]]]:
    sheets: List[Tuple[str, List[List[str]]]] = []
    with zipfile.ZipFile(path, "r") as zf:
        total_uncompressed = sum(info.file_size for info in zf.infolist())
        if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
            raise ValueError(f"XLSX uncompressed size exceeds safety ceiling ({total_uncompressed} bytes).")

        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root:
                if _strip_ns(si.tag) == "si":
                    parts = [elem.text or "" for elem in si.iter() if _strip_ns(elem.tag) == "t"]
                    shared_strings.append("".join(parts))

        sheet_names: Dict[str, str] = {}
        if "xl/workbook.xml" in zf.namelist():
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            idx = 1
            for elem in wb_root.iter():
                if _strip_ns(elem.tag) == "sheet":
                    name = elem.attrib.get("name", f"Sheet{idx}")
                    sheet_names[f"xl/worksheets/sheet{idx}.xml"] = name
                    idx += 1

        worksheet_files = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        for ws_path in worksheet_files:
            ws_root = ET.fromstring(zf.read(ws_path))
            row_map: Dict[int, Dict[int, str]] = {}
            max_col = 0
            for elem in ws_root.iter():
                if _strip_ns(elem.tag) != "row":
                    continue
                r_num = int(elem.attrib.get("r", len(row_map) + 1))
                cells: Dict[int, str] = {}
                for cell in elem:
                    if _strip_ns(cell.tag) != "c":
                        continue
                    ref = cell.attrib.get("r", "")
                    m = re.match(r"([A-Za-z]+)", ref)
                    c_idx = _col_letters_to_index(m.group(1)) if m else len(cells)
                    c_type = cell.attrib.get("t", "")
                    val_text = ""
                    if c_type == "inlineStr":
                        parts = [t.text or "" for t in cell.iter() if _strip_ns(t.tag) == "t"]
                        val_text = "".join(parts)
                    else:
                        v_elem = next((ch for ch in cell if _strip_ns(ch.tag) == "v"), None)
                        raw_v = v_elem.text if v_elem is not None and v_elem.text is not None else ""
                        if c_type == "s":
                            try:
                                val_text = shared_strings[int(raw_v)]
                            except (ValueError, IndexError):
                                val_text = raw_v
                        else:
                            val_text = raw_v
                    cells[c_idx] = val_text
                    if c_idx > max_col:
                        max_col = c_idx
                if cells:
                    row_map[r_num] = cells

            rows: List[List[str]] = []
            for r_num in sorted(row_map):
                row_dict = row_map[r_num]
                rows.append([row_dict.get(i, "") for i in range(max_col + 1)])
            sheets.append((sheet_names.get(ws_path, Path(ws_path).stem), rows))
    return sheets


def audit_json_file(path: Path, tolerance: float, findings: List[Finding], state: Dict[str, Any]) -> None:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    data = json.loads(raw.decode("utf-8"))

    scan_json_errors(data, "root", findings)
    tokens: List[str] = []
    collect_tokens(data, tokens)
    if any(tok in ("base", "bear", "bull", "upside", "downside", "sensitivity", "scenarios") or "scenario" in tok for tok in tokens):
        state["has_scenarios"] = True
    if any(any(rt in tok for rt in RUNWAY_OR_BURN_TOKENS) for tok in tokens):
        state["has_runway_or_burn"] = True

    if isinstance(data, list):
        for idx, item in enumerate(data):
            if isinstance(item, dict):
                audit_record(item, f"root[{idx}]", tolerance, findings, state)
    elif isinstance(data, dict):
        handled_nested = False
        for key in ("periods", "rows", "records", "projections", "months", "quarters"):
            val = data.get(key)
            if isinstance(val, list) and all(isinstance(x, dict) for x in val):
                handled_nested = True
                for idx, item in enumerate(val):
                    audit_record(item, f"{key}[{idx}]", tolerance, findings, state)
        scenarios = data.get("scenarios")
        if isinstance(scenarios, dict):
            state["has_scenarios"] = True
            handled_nested = True
            for s_name, s_val in scenarios.items():
                if isinstance(s_val, dict):
                    audit_record(s_val, f"scenarios.{s_name}", tolerance, findings, state)
                elif isinstance(s_val, list):
                    for idx, item in enumerate(s_val):
                        if isinstance(item, dict):
                            audit_record(item, f"scenarios.{s_name}[{idx}]", tolerance, findings, state)
        if not handled_nested:
            audit_record(data, "root", tolerance, findings, state)


def finalize_cross_record_findings(findings: List[Finding], state: Dict[str, Any]) -> None:
    if len(state["cogs_signs"]) > 1:
        findings.append(
            Finding(
                "MODERATE",
                "SIGN_INCONSISTENCY",
                "model.cogs",
                "COGS switches between positive and negative signs across periods.",
                "Standardize COGS sign convention consistently across all periods.",
            )
        )
    if state["has_negative_profit"] and not state["has_runway_or_burn"]:
        loc = state["negative_profit_locations"][0] if state["negative_profit_locations"] else "model"
        findings.append(
            Finding(
                "MODERATE",
                "MISSING_RUNWAY_OR_BURN",
                loc,
                "Negative net income or EBITDA detected without any cash balance, burn rate, or runway metric.",
                "Add ending cash, monthly burn, and runway months to quantify liquidity risk.",
            )
        )
    if not state["has_scenarios"]:
        findings.append(
            Finding(
                "MINOR",
                "MISSING_SCENARIOS",
                "model",
                "No base/bear/bull or sensitivity scenario definitions detected.",
                "Add downside and upside scenarios (or a sensitivity table) before leadership review.",
            )
        )


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only financial model auditor for .csv, .json, and .xlsx files (Python 3.10+ stdlib)."
    )
    parser.add_argument("target", help="Path to a .csv, .json, or .xlsx financial model file.")
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.01,
        help="Absolute tolerance for subtotal/total reconciliation (default: 0.01).",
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


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.is_file():
        err = {"error": f"File not found: {target}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: File not found: {target}", file=sys.stderr)
        return 2

    suffix = target.suffix.lower()
    if suffix not in (".csv", ".json", ".xlsx"):
        err = {"error": f"Unsupported file type {suffix!r}; expected .csv, .json, or .xlsx"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    if args.tolerance < 0:
        err = {"error": "--tolerance must be non-negative"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    findings: List[Finding] = []
    state: Dict[str, Any] = {
        "records_checked": 0,
        "has_scenarios": False,
        "has_runway_or_burn": False,
        "has_negative_profit": False,
        "negative_profit_locations": [],
        "cogs_signs": set(),
        "opex_signs": set(),
    }

    try:
        if suffix == ".csv":
            rows = load_csv_rows(target)
            audit_table_rows(rows, target.stem, args.tolerance, findings, state)
        elif suffix == ".json":
            audit_json_file(target, args.tolerance, findings, state)
        elif suffix == ".xlsx":
            for sheet_name, rows in load_xlsx_sheets(target):
                audit_table_rows(rows, sheet_name, args.tolerance, findings, state)
    except Exception as exc:
        err = {"error": f"Failed to parse {target}: {exc}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    finalize_cross_record_findings(findings, state)
    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.code, f.location))

    critical = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in findings if f.severity == "MODERATE")
    minor = sum(1 for f in findings if f.severity == "MINOR")
    verdict = "BLOCKED" if critical > 0 else ("NEEDS-REVISION" if moderate > 0 or minor > 0 else "PASS")

    payload = {
        "target": str(target),
        "file_type": suffix.lstrip("."),
        "dry_run": args.dry_run,
        "verdict": verdict,
        "summary": {
            "records_checked": state["records_checked"],
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
            "has_scenarios": state["has_scenarios"],
            "has_runway_or_burn": state["has_runway_or_burn"],
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"VERDICT: {verdict} "
            f"(records={state['records_checked']}, critical={critical}, moderate={moderate}, minor={minor})"
        )
        for f in findings:
            print(f"  [{f.severity}] {f.code} @ {f.location}: {f.message}")

    if args.dry_run:
        return 0
    return 1 if critical > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
