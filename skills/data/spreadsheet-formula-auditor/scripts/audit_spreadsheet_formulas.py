#!/usr/bin/env python3
"""Deterministic, offline, read-only spreadsheet formula auditor (.xlsx / .csv).

Python 3.10+ stdlib only (zipfile + xml.etree.ElementTree + csv).
Never modifies, creates, or deletes files.

Checks:
  - Formula error values (#REF!, #DIV/0!, #VALUE!, #NAME?, #N/A, #NUM!, #NULL!, #SPILL!, #CALC!) [CRITICAL]
  - Broken/empty range references in formulas [CRITICAL]
  - CSV formula injection (=CMD, =HYPERLINK, =DDE, etc.; all =,+,-,@ prefixes with --check-csv-injection) [CRITICAL]
  - Volatile functions (INDIRECT, OFFSET, NOW, TODAY, RAND, RANDBETWEEN, VOLATILE, INFO, CELL) [MODERATE]
  - Hardcoded numeric constants inside arithmetic formulas (e.g., =A2*0.185) [MODERATE]
  - Unguarded division by cell/expression without IFERROR/IFNA/IF(...=0) [MODERATE]
  - Inconsistent column formulas within a worksheet [MODERATE]

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, unsupported file type, or corrupt archive/XML
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

MAX_XML_ENTRY_BYTES = 20_000_000
MAX_SHEETS = 200
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
SUPPORTED_EXTENSIONS = {".xlsx", ".csv"}

ERROR_TOKENS = (
    "#REF!",
    "#DIV/0!",
    "#VALUE!",
    "#NAME?",
    "#N/A",
    "#NUM!",
    "#NULL!",
    "#SPILL!",
    "#CALC!",
)
ERROR_TOKEN_SET = set(ERROR_TOKENS)

VOLATILE_FUNC_RE = re.compile(
    r"\b(INDIRECT|OFFSET|NOW|TODAY|RAND|RANDBETWEEN|VOLATILE|INFO|CELL)\s*\(",
    re.IGNORECASE,
)
STRING_LITERAL_RE = re.compile(r'"(?:""|[^"])*"')
CELL_REF_RE = re.compile(
    r"(?:(?:'[^']+'|[A-Za-z0-9_.\-]+)!)?(\$?)([A-Z]{1,3})(\$?)([0-9]+)"
)
FULL_CELL_REF_SIMPLE_RE = re.compile(r"^\$?[A-Z]{1,3}\$?[0-9]+$")
RANGE_COLON_BROKEN_RE = re.compile(
    r"(?:^|[\s(,;=+\-*/^]):(?:\$?[A-Z]{1,3}\$?[0-9]+)|(?:\$?[A-Z]{1,3}\$?[0-9]+):(?:$|[\s),;=+\-*/^])"
)
EMPTY_AGG_FUNC_RE = re.compile(
    r"\b(SUM|AVERAGE|COUNT|COUNTA|MIN|MAX|PRODUCT|VLOOKUP|HLOOKUP|XLOOKUP|INDEX|MATCH|IF)\s*\(\s*\)",
    re.IGNORECASE,
)
GUARD_FUNC_RE = re.compile(r"\b(IFERROR|IFNA)\s*\(", re.IGNORECASE)
IF_ZERO_GUARD_RE = re.compile(
    r"\bIF\s*\([^,]*(?:=|<>|!=|>|<|>=|<=)\s*0(?:\.0+)?\b|\bIF\s*\([^,]*\bIS(?:NUMBER|BLANK|ERROR|NA)\s*\(",
    re.IGNORECASE,
)
# Match numeric literals adjacent to arithmetic operators after stripping strings and cell refs
ARITH_NUMBER_RE = re.compile(
    r"(?:(?<=[+\-*/^])\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?=[+\-*/^]))"
)
DANGEROUS_CSV_FORMULA_RE = re.compile(
    r"^[\s\t\r]*(?:=(?:cmd|powershell|hyperlink|dde|webservice|importxml|importhtml|importdata|importrange|rtd)\b|@sum\s*\(|[+\-]=|[+\-]@)",
    re.IGNORECASE,
)
PLAIN_SIGNED_NUMBER_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$")
DIV_OPERATOR_RE = re.compile(r"/\s*([^\s),;+\-*/^]+)")
SHEET_NUMBER_RE = re.compile(r"sheet(\d+)\.xml$", re.IGNORECASE)


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    location: str
    message: str
    evidence: str
    suggestion: str


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _col_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx


def _index_to_col_letters(idx: int) -> str:
    result: List[str] = []
    n = idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result.append(chr(ord("A") + rem))
    return "".join(reversed(result)) or "A"


def _split_cell_ref(ref: str) -> Optional[Tuple[str, int]]:
    m = re.match(r"^\$?([A-Z]{1,3})\$?([0-9]+)$", ref.upper())
    if not m:
        return None
    return m.group(1), int(m.group(2))


def _strip_string_literals(formula: str) -> str:
    return STRING_LITERAL_RE.sub('""', formula)


def _safe_parse_xml(raw: bytes, entry_name: str) -> ET.Element:
    if len(raw) > MAX_XML_ENTRY_BYTES:
        raise ValueError(f"XML entry exceeds safe byte cap ({MAX_XML_ENTRY_BYTES}): {entry_name}")
    head = raw[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        raise ValueError(f"Disallowed XML declaration (DOCTYPE/ENTITY) in: {entry_name}")
    return ET.fromstring(raw)


def _read_zip_xml(zf: zipfile.ZipFile, member: str) -> Optional[ET.Element]:
    try:
        info = zf.getinfo(member)
    except KeyError:
        return None
    if info.file_size > MAX_XML_ENTRY_BYTES:
        raise ValueError(f"XML entry exceeds safe byte cap ({MAX_XML_ENTRY_BYTES}): {member}")
    with zf.open(info, "r") as fh:
        raw = fh.read(MAX_XML_ENTRY_BYTES + 1)
    return _safe_parse_xml(raw, member)


def _load_shared_strings(zf: zipfile.ZipFile) -> List[str]:
    root = _read_zip_xml(zf, "xl/sharedStrings.xml")
    if root is None:
        return []
    strings: List[str] = []
    for elem in root:
        if _local_name(elem.tag) != "si":
            continue
        parts: List[str] = []
        for sub in elem.iter():
            if _local_name(sub.tag) == "t" and sub.text:
                parts.append(sub.text)
        strings.append("".join(parts))
    return strings


def _load_sheet_name_map(zf: zipfile.ZipFile) -> Dict[str, str]:
    """Map archive paths like 'xl/worksheets/sheet1.xml' to workbook sheet names."""
    mapping: Dict[str, str] = {}
    wb_root = _read_zip_xml(zf, "xl/workbook.xml")
    if wb_root is None:
        return mapping

    rels_by_id: Dict[str, str] = {}
    rels_root = _read_zip_xml(zf, "xl/_rels/workbook.xml.rels")
    if rels_root is not None:
        for elem in rels_root:
            if _local_name(elem.tag) != "Relationship":
                continue
            rid = elem.attrib.get("Id", "")
            target = elem.attrib.get("Target", "").replace("\\", "/")
            if not target:
                continue
            if target.startswith("/"):
                norm = target.lstrip("/")
            elif target.startswith("xl/"):
                norm = target
            else:
                norm = f"xl/{target}"
            rels_by_id[rid] = norm

    seq = 1
    for elem in wb_root.iter():
        if _local_name(elem.tag) != "sheet":
            continue
        name = elem.attrib.get("name", f"Sheet{seq}")
        rid = ""
        for attr_k, attr_v in elem.attrib.items():
            if _local_name(attr_k) == "id":
                rid = attr_v
                break
        if rid and rid in rels_by_id:
            mapping[rels_by_id[rid]] = name
        else:
            mapping[f"xl/worksheets/sheet{seq}.xml"] = name
        seq += 1
    return mapping


def _normalize_formula_r1c1(formula: str, cell_col: int, cell_row: int) -> str:
    cleaned = _strip_string_literals(formula.lstrip("=").strip())

    def _repl(match: re.Match[str]) -> str:
        abs_col, col_str, abs_row, row_str = match.group(1), match.group(2), match.group(3), match.group(4)
        c_idx = _col_letters_to_index(col_str)
        r_idx = int(row_str)
        prefix = ""
        full = match.group(0)
        if "!" in full:
            prefix = full.rsplit("!", 1)[0] + "!"
        c_part = f"C{c_idx}" if abs_col else f"C[{c_idx - cell_col}]"
        r_part = f"R{r_idx}" if abs_row else f"R[{r_idx - cell_row}]"
        return f"{prefix}{r_part}{c_part}"

    return CELL_REF_RE.sub(_repl, cleaned).upper()


def _extract_hardcoded_numbers(formula_no_strings: str) -> List[str]:
    expr = formula_no_strings.lstrip("=").strip()
    # Remove cell references (and optional sheet prefix) so row/column numbers are not treated as literals
    expr_no_refs = CELL_REF_RE.sub("REF", expr)
    # Remove function names with trailing digits if any (e.g., LOG10)
    expr_no_refs = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*\b", "ID", expr_no_refs)
    found: List[str] = []
    for match in ARITH_NUMBER_RE.finditer(expr_no_refs):
        raw_num = match.group(1) or match.group(2)
        if not raw_num:
            continue
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if val in (0.0, 1.0):
            continue
        if raw_num not in found:
            found.append(raw_num)
    return found


def _has_unguarded_division(formula_no_strings: str) -> bool:
    expr = formula_no_strings.lstrip("=").strip()
    if "/" not in expr:
        return False
    if GUARD_FUNC_RE.search(expr) or IF_ZERO_GUARD_RE.search(expr):
        return False
    for match in DIV_OPERATOR_RE.finditer(expr):
        denom = match.group(1).strip()
        if not denom:
            continue
        # Skip plain non-zero constant denominators such as /12 or /100
        if PLAIN_SIGNED_NUMBER_RE.match(denom):
            try:
                if float(denom) != 0.0:
                    continue
            except ValueError:
                pass
        return True
    return False


def _audit_formula_text(
    file_label: str,
    location: str,
    formula_raw: str,
    findings: List[Finding],
    include_error_check: bool = True,
) -> None:
    formula = formula_raw.strip()
    if not formula:
        return
    formula_display = formula if formula.startswith("=") else f"={formula}"
    no_strings = _strip_string_literals(formula)

    if include_error_check:
        for tok in ERROR_TOKENS:
            if tok in no_strings.upper():
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="FORMULA_ERROR_VALUE",
                        file=file_label,
                        location=location,
                        message=f"Formula contains error token {tok}.",
                        evidence=formula_display[:160],
                        suggestion="Restore the broken reference or fix the failing calculation.",
                    )
                )
                break

    if RANGE_COLON_BROKEN_RE.search(no_strings) or EMPTY_AGG_FUNC_RE.search(no_strings):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="BROKEN_RANGE_REF",
                file=file_label,
                location=location,
                message="Formula contains an empty function argument or incomplete range reference.",
                evidence=formula_display[:160],
                suggestion="Verify both range endpoints and required function arguments.",
            )
        )

    volatile_hits = sorted({m.group(1).upper() for m in VOLATILE_FUNC_RE.finditer(no_strings)})
    if volatile_hits:
        findings.append(
            Finding(
                severity="MODERATE",
                code="VOLATILE_FUNCTION",
                file=file_label,
                location=location,
                message=f"Formula uses volatile function(s): {', '.join(volatile_hits)}.",
                evidence=formula_display[:160],
                suggestion="Replace dynamic volatile calls with non-volatile INDEX/MATCH or an isolated control cell.",
            )
        )

    magic_nums = _extract_hardcoded_numbers(no_strings)
    if magic_nums:
        findings.append(
            Finding(
                severity="MODERATE",
                code="HARDCODED_MAGIC_NUMBER",
                file=file_label,
                location=location,
                message=f"Formula embeds hardcoded numeric constant(s): {', '.join(magic_nums)}.",
                evidence=formula_display[:160],
                suggestion="Move mutable assumptions/rates into dedicated labeled input cells and reference them.",
            )
        )

    if _has_unguarded_division(no_strings):
        findings.append(
            Finding(
                severity="MODERATE",
                code="UNGUARDED_DIVISION",
                file=file_label,
                location=location,
                message="Formula divides by a cell or expression without an IFERROR/IFNA/zero-check guard.",
                evidence=formula_display[:160],
                suggestion="Wrap the division in IFERROR(..., 0) or an explicit IF(denominator=0, ..., ...) guard.",
            )
        )


def _check_value_error_token(value: str) -> Optional[str]:
    stripped = value.strip().upper()
    if stripped in ERROR_TOKEN_SET:
        return stripped
    return None


def _audit_xlsx_file(path: Path, file_label: str) -> Tuple[List[Finding], int, int]:
    """Return (findings, sheets_scanned, formulas_scanned)."""
    findings: List[Finding] = []
    sheets_scanned = 0
    formulas_scanned = 0

    with zipfile.ZipFile(path, "r") as zf:
        shared_strings = _load_shared_strings(zf)
        name_map = _load_sheet_name_map(zf)

        sheet_members = [
            name
            for name in zf.namelist()
            if name.startswith("xl/worksheets/") and name.lower().endswith(".xml")
        ]

        def _sheet_sort_key(member: str) -> Tuple[int, str]:
            m = SHEET_NUMBER_RE.search(member)
            return (int(m.group(1)) if m else 999999, member)

        sheet_members.sort(key=_sheet_sort_key)
        if len(sheet_members) > MAX_SHEETS:
            raise ValueError(f"Workbook exceeds MAX_SHEETS ({MAX_SHEETS}): {path}")

        for member in sheet_members:
            sheets_scanned += 1
            sheet_name = name_map.get(member, Path(member).stem)
            root = _read_zip_xml(zf, member)
            if root is None:
                continue

            # Track formulas and numeric literal cells per column for consistency audit
            col_formulas: Dict[str, List[Tuple[int, str, str]]] = defaultdict(list)
            col_numeric_values: Dict[str, List[Tuple[int, str]]] = defaultdict(list)
            shared_formula_templates: Dict[str, Tuple[int, int, str]] = {}

            for cell in root.iter():
                if _local_name(cell.tag) != "c":
                    continue
                ref = cell.attrib.get("r", "")
                cell_type = cell.attrib.get("t", "")
                formula_text = ""
                formula_type = ""
                formula_si = ""
                value_text = ""
                inline_parts: List[str] = []

                for child in cell:
                    cname = _local_name(child.tag)
                    if cname == "f":
                        formula_type = child.attrib.get("t", "")
                        formula_si = child.attrib.get("si", "")
                        if child.text:
                            formula_text = child.text
                    elif cname == "v" and child.text is not None:
                        value_text = child.text
                    elif cname == "is":
                        for sub in child.iter():
                            if _local_name(sub.tag) == "t" and sub.text:
                                inline_parts.append(sub.text)

                loc = f"{sheet_name}!{ref}" if ref else sheet_name
                resolved_value = value_text
                if cell_type == "s" and value_text.isdigit():
                    s_idx = int(value_text)
                    if 0 <= s_idx < len(shared_strings):
                        resolved_value = shared_strings[s_idx]
                elif cell_type == "inlineStr" and inline_parts:
                    resolved_value = "".join(inline_parts)

                # Check cached or literal error values
                err_tok = _check_value_error_token(resolved_value)
                if cell_type == "e" or err_tok is not None:
                    shown_err = err_tok or resolved_value or "ERROR"
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="FORMULA_ERROR_VALUE",
                            file=file_label,
                            location=loc,
                            message=f"Cell evaluates to spreadsheet error {shown_err}.",
                            evidence=f"value={shown_err}" + (f" formula={formula_text}" if formula_text else ""),
                            suggestion="Trace precedents and resolve the error before sharing this workbook.",
                        )
                    )

                parsed_ref = _split_cell_ref(ref) if ref else None
                if formula_text:
                    formulas_scanned += 1
                    if formula_type == "shared" and formula_si and parsed_ref:
                        shared_formula_templates[formula_si] = (
                            _col_letters_to_index(parsed_ref[0]),
                            parsed_ref[1],
                            formula_text,
                        )
                    _audit_formula_text(
                        file_label=file_label,
                        location=loc,
                        formula_raw=formula_text,
                        findings=findings,
                        include_error_check=(cell_type != "e" and err_tok is None),
                    )
                    if parsed_ref:
                        col_let, row_num = parsed_ref
                        col_idx = _col_letters_to_index(col_let)
                        sig = _normalize_formula_r1c1(formula_text, col_idx, row_num)
                        col_formulas[col_let].append((row_num, sig, formula_text))
                elif formula_type == "shared" and formula_si in shared_formula_templates and parsed_ref:
                    formulas_scanned += 1
                    src_col, src_row, src_formula = shared_formula_templates[formula_si]
                    col_let, row_num = parsed_ref
                    sig = _normalize_formula_r1c1(src_formula, src_col, src_row)
                    col_formulas[col_let].append((row_num, sig, src_formula))
                elif parsed_ref and value_text and cell_type in ("", "n"):
                    col_let, row_num = parsed_ref
                    col_numeric_values[col_let].append((row_num, value_text))

            # Inconsistent column formula detection
            for col_let, entries in sorted(col_formulas.items()):
                if len(entries) < 3:
                    continue
                sig_counts = Counter(sig for _, sig, _ in entries)
                dom_sig, dom_count = sig_counts.most_common(1)[0]
                if dom_count < 2 or (dom_count / len(entries)) < 0.6:
                    continue
                dom_rows = [row_num for row_num, sig, _ in entries if sig == dom_sig]
                min_dom_row, max_dom_row = min(dom_rows), max(dom_rows)
                for row_num, sig, raw_f in entries:
                    if sig != dom_sig:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="INCONSISTENT_COLUMN_FORMULA",
                                file=file_label,
                                location=f"{sheet_name}!{col_let}{row_num}",
                                message=(
                                    f"Column {col_let} formula differs from dominant pattern "
                                    f"({dom_count}/{len(entries)} formula rows match)."
                                ),
                                evidence=f"={raw_f.lstrip('=')}"[:160],
                                suggestion="Confirm whether this row is an intentional override/subtotal or copy-paste drift.",
                            )
                        )
                for row_num, val in col_numeric_values.get(col_let, []):
                    if min_dom_row < row_num < max_dom_row:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="INCONSISTENT_COLUMN_FORMULA",
                                file=file_label,
                                location=f"{sheet_name}!{col_let}{row_num}",
                                message=(
                                    f"Hardcoded numeric value sits inside formula band "
                                    f"{col_let}{min_dom_row}:{col_let}{max_dom_row}."
                                ),
                                evidence=f"value={val}",
                                suggestion="Verify this constant did not accidentally overwrite a column formula.",
                            )
                        )

    return findings, sheets_scanned, formulas_scanned


def _is_csv_injection(cell: str, strict_prefix: bool) -> bool:
    if not cell:
        return False
    if DANGEROUS_CSV_FORMULA_RE.match(cell):
        return True
    if not strict_prefix:
        return False
    stripped = cell.lstrip(" \t\r")
    if not stripped:
        return False
    if stripped[0] not in ("=", "+", "-", "@"):
        return False
    if stripped == "-":
        return False
    if stripped[0] in ("+", "-") and PLAIN_SIGNED_NUMBER_RE.match(stripped):
        return False
    return True


def _audit_csv_file(
    path: Path,
    file_label: str,
    check_csv_injection: bool,
) -> Tuple[List[Finding], int, int]:
    """Return (findings, sheets_scanned=1, formulas_scanned)."""
    findings: List[Finding] = []
    formulas_scanned = 0

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        for row_idx, row in enumerate(reader, start=1):
            for col_idx, cell in enumerate(row, start=1):
                col_let = _index_to_col_letters(col_idx)
                loc = f"R{row_idx}C{col_idx} ({col_let}{row_idx})"
                err_tok = _check_value_error_token(cell)
                if err_tok is not None:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="FORMULA_ERROR_VALUE",
                            file=file_label,
                            location=loc,
                            message=f"CSV cell contains spreadsheet error token {err_tok}.",
                            evidence=cell[:160],
                            suggestion="Fix the upstream calculation before regenerating this CSV export.",
                        )
                    )
                    continue

                dangerous = DANGEROUS_CSV_FORMULA_RE.match(cell) is not None
                if _is_csv_injection(cell, check_csv_injection):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="CSV_FORMULA_INJECTION",
                            file=file_label,
                            location=loc,
                            message=(
                                "CSV cell uses a dangerous formula/DDE prefix."
                                if dangerous
                                else "CSV cell starts with an untrusted formula trigger prefix (=, +, -, @)."
                            ),
                            evidence=cell[:160],
                            suggestion="Sanitize untrusted text or prefix with a leading apostrophe before spreadsheet import.",
                        )
                    )

                stripped = cell.strip()
                if stripped.startswith("=") and not dangerous:
                    formulas_scanned += 1
                    _audit_formula_text(
                        file_label=file_label,
                        location=loc,
                        formula_raw=stripped,
                        findings=findings,
                        include_error_check=True,
                    )

    return findings, 1, formulas_scanned


def _collect_targets(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    collected: List[Path] = []
    for item in sorted(target.rglob("*")):
        if item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS:
            collected.append(item)
    return collected


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline .xlsx/.csv spreadsheet formula auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to an .xlsx workbook, .csv file, or directory containing them.",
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
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--check-csv-injection",
        action="store_true",
        help="Flag any untrusted CSV cell beginning with =, +, -, or @ (excluding plain numbers).",
    )
    return parser.parse_args(argv)


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Spreadsheet Formula Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Sheets: {summary['sheets_scanned']} | "
            f"Formulas: {summary['formulas_scanned']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | {item['file']} :: {item['location']} | {item['message']}"
        )
        if item.get("evidence"):
            lines.append(f"  evidence: {item['evidence']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target does not exist: {args.target}\n")
        return 2
    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        sys.stderr.write(f"error: unsupported file extension (expected .xlsx or .csv): {args.target}\n")
        return 2

    files = _collect_targets(target)
    all_findings: List[Finding] = []
    total_sheets = 0
    total_formulas = 0

    for fpath in files:
        label = fpath.name if target.is_file() else fpath.relative_to(target).as_posix()
        try:
            if fpath.suffix.lower() == ".xlsx":
                f_list, n_sheets, n_formulas = _audit_xlsx_file(fpath, label)
            else:
                f_list, n_sheets, n_formulas = _audit_csv_file(
                    fpath, label, check_csv_injection=args.check_csv_injection
                )
        except (zipfile.BadZipFile, ET.ParseError, ValueError, OSError, UnicodeDecodeError) as exc:
            sys.stderr.write(f"error: failed to parse {label}: {exc}\n")
            return 2
        all_findings.extend(f_list)
        total_sheets += n_sheets
        total_formulas += n_formulas

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.file, item.location, item.code))
    counts = {"CRITICAL": 0, "MODERATE": 0}
    for item in all_findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif all_findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (args.dry_run or counts["CRITICAL"] == 0) else 1
    report: Dict[str, object] = {
        "status": status,
        "dry_run": args.dry_run,
        "target": target.as_posix(),
        "check_csv_injection": args.check_csv_injection,
        "summary": {
            "files_scanned": len(files),
            "sheets_scanned": total_sheets,
            "formulas_scanned": total_formulas,
            "total_findings": len(all_findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
        },
        "findings": [asdict(item) for item in all_findings],
        "exit_code": exit_code,
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
