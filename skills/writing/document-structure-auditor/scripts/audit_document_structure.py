#!/usr/bin/env python3
"""Deterministic, offline, read-only document structure auditor (.docx / .md).

Python 3.10+ stdlib only (zipfile + xml.etree.ElementTree).
Never modifies, creates, or deletes files.

Checks:
  - Unresolved Word tracked changes (w:ins, w:del, w:moveFrom, w:moveTo, w:rPrChange, w:pPrChange) [CRITICAL]
  - Leftover placeholder markers (TBD, TODO, FIXME, XXX, Lorem ipsum, [INSERT...], [PLACEHOLDER...]) [CRITICAL]
  - Unresolved review comments (word/comments.xml or Markdown HTML review comments) [MODERATE]
  - Missing top-level H1/Title heading (unless --allow-missing-h1) [MODERATE]
  - Skipped heading hierarchy levels (e.g., H1 -> H3) [MODERATE]
  - Empty consecutive heading sections (same/higher next heading or trailing empty heading) [MODERATE]

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, unsupported file type, or corrupt archive/XML
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

MAX_XML_ENTRY_BYTES = 20_000_000
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
SUPPORTED_EXTENSIONS = {".docx", ".md"}

TRACKED_CHANGE_TAGS = {
    "ins",
    "del",
    "moveFrom",
    "moveTo",
    "rPrChange",
    "pPrChange",
}

PLACEHOLDER_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:TBD|TODO|FIXME|XXX)\b"), "editorial marker"),
    (re.compile(r"\blorem\s+ipsum\b", re.IGNORECASE), "lorem ipsum filler"),
    (re.compile(r"\[(?:INSERT|PLACEHOLDER|FILL\s+IN|TBD|TODO)\b[^\]]*\]?", re.IGNORECASE), "bracketed placeholder"),
    (re.compile(r"<INSERT\b[^>]*>", re.IGNORECASE), "angle-bracket placeholder"),
)

MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
MD_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
MD_REVIEW_COMMENT_RE = re.compile(r"<!--\s*(?:TODO|TBD|FIXME|REVIEW)\b(.*?)-->", re.IGNORECASE | re.DOTALL)
STYLE_HEADING_NAME_RE = re.compile(r"^heading\s*([1-9])$", re.IGNORECASE)
STYLE_HEADING_ID_RE = re.compile(r"^heading([1-9])$", re.IGNORECASE)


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


def _get_attr(elem: ET.Element, local_attr: str) -> str:
    for key, val in elem.attrib.items():
        if _local_name(key) == local_attr:
            return val
    return ""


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


def _extract_element_text(elem: ET.Element, include_del_text: bool = False) -> str:
    parts: List[str] = []
    for sub in elem.iter():
        lname = _local_name(sub.tag)
        if lname == "t" and sub.text:
            parts.append(sub.text)
        elif include_del_text and lname == "delText" and sub.text:
            parts.append(sub.text)
        elif lname == "tab":
            parts.append("\t")
    return "".join(parts)


def _load_style_heading_levels(zf: zipfile.ZipFile) -> Dict[str, int]:
    """Map Word styleId strings to 1-based heading levels."""
    levels: Dict[str, int] = {
        "Title": 1,
        "title": 1,
    }
    for n in range(1, 10):
        levels[f"Heading{n}"] = n
        levels[f"heading{n}"] = n

    styles_root = _read_zip_xml(zf, "word/styles.xml")
    if styles_root is None:
        return levels

    for style in styles_root.iter():
        if _local_name(style.tag) != "style":
            continue
        style_id = _get_attr(style, "styleId")
        if not style_id:
            continue
        found_level: Optional[int] = None
        for child in style:
            cname = _local_name(child.tag)
            if cname == "name":
                val = _get_attr(child, "val").strip()
                if val.lower() == "title":
                    found_level = 1
                else:
                    m = STYLE_HEADING_NAME_RE.match(val)
                    if m:
                        found_level = int(m.group(1))
            elif cname == "pPr":
                for pchild in child:
                    if _local_name(pchild.tag) == "outlineLvl":
                        raw_lvl = _get_attr(pchild, "val")
                        if raw_lvl.isdigit():
                            lvl = int(raw_lvl) + 1
                            if 1 <= lvl <= 9:
                                found_level = lvl
        if found_level is not None:
            levels[style_id] = found_level
    return levels


def _paragraph_heading_level(para: ET.Element, style_levels: Dict[str, int]) -> Optional[int]:
    ppr = None
    for child in para:
        if _local_name(child.tag) == "pPr":
            ppr = child
            break
    if ppr is None:
        return None
    for child in ppr:
        cname = _local_name(child.tag)
        if cname == "outlineLvl":
            val = _get_attr(child, "val")
            if val.isdigit():
                lvl = int(val) + 1
                if 1 <= lvl <= 9:
                    return lvl
        elif cname == "pStyle":
            sid = _get_attr(child, "val").strip()
            if sid in style_levels:
                return style_levels[sid]
            if sid.lower() == "title":
                return 1
            m = STYLE_HEADING_ID_RE.match(sid)
            if m:
                return int(m.group(1))
    return None


def _paragraph_has_visual_content(para: ET.Element) -> bool:
    for sub in para.iter():
        if _local_name(sub.tag) in ("drawing", "pict", "object", "imagedata"):
            return True
    return False


def _scan_placeholders(
    text: str,
    file_label: str,
    location: str,
    findings: List[Finding],
) -> None:
    if not text or not text.strip():
        return
    seen_spans: Set[Tuple[int, int]] = set()
    for pattern, kind_label in PLACEHOLDER_PATTERNS:
        for match in pattern.finditer(text):
            span = match.span()
            if any(span[0] >= s and span[1] <= e for s, e in seen_spans):
                continue
            seen_spans.add(span)
            snippet = match.group(0).strip()
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PLACEHOLDER_MARKER",
                    file=file_label,
                    location=location,
                    message=f"Leftover {kind_label} found: '{snippet}'.",
                    evidence=text.strip()[:160],
                    suggestion="Replace the placeholder with final verified content or remove it before delivery.",
                )
            )


def _check_heading_sequence_and_empty_sections(
    file_label: str,
    headings: List[Tuple[int, str, str, bool]],
    allow_missing_h1: bool,
    findings: List[Finding],
) -> None:
    """headings items: (level, title, location, has_body_content_before_next_heading)."""
    if not headings:
        if not allow_missing_h1:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_TOP_LEVEL_HEADING",
                    file=file_label,
                    location="document",
                    message="Document has no headings (missing top-level H1/Title).",
                    evidence="headings=0",
                    suggestion="Add a top-level Title/H1 heading or pass --allow-missing-h1 for fragments.",
                )
            )
        return

    first_level, first_title, first_loc, _ = headings[0]
    if first_level > 1 and not allow_missing_h1:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_TOP_LEVEL_HEADING",
                file=file_label,
                location=first_loc,
                message=f"First heading is H{first_level} instead of a top-level H1/Title.",
                evidence=f"H{first_level}: {first_title[:120]}",
                suggestion="Start the document with a Title/H1 heading or pass --allow-missing-h1 for fragments.",
            )
        )

    prev_level = first_level
    for idx, (lvl, title, loc, has_content) in enumerate(headings):
        if idx > 0 and lvl > prev_level + 1:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SKIPPED_HEADING_LEVEL",
                    file=file_label,
                    location=loc,
                    message=f"Heading level jumps from H{prev_level} to H{lvl} (skipped H{prev_level + 1}).",
                    evidence=f"H{prev_level} -> H{lvl}: {title[:120]}",
                    suggestion=f"Adjust heading level to H{prev_level + 1} or insert an intermediate section.",
                )
            )
        prev_level = lvl

        is_last = idx == len(headings) - 1
        next_is_same_or_higher = (not is_last) and (headings[idx + 1][0] <= lvl)
        if not has_content and (is_last or next_is_same_or_higher):
            reason = "trailing heading has no body content" if is_last else (
                f"followed immediately by H{headings[idx + 1][0]} with no body content"
            )
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EMPTY_SECTION",
                    file=file_label,
                    location=loc,
                    message=f"Empty section under H{lvl} '{title[:80]}' ({reason}).",
                    evidence=f"H{lvl}: {title[:120]}",
                    suggestion="Add content to this section or remove the empty heading before delivery.",
                )
            )


def _scan_xml_tracked_changes(
    root: ET.Element,
    file_label: str,
    member: str,
    findings: List[Finding],
) -> None:
    for elem in root.iter():
        lname = _local_name(elem.tag)
        if lname not in TRACKED_CHANGE_TAGS:
            continue
        author = _get_attr(elem, "author") or "unknown"
        date = _get_attr(elem, "date")
        snippet = _extract_element_text(elem, include_del_text=True).strip()[:100]
        meta = f"author={author}" + (f", date={date}" if date else "")
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNRESOLVED_TRACKED_CHANGE",
                file=file_label,
                location=f"{member} <w:{lname}>",
                message=f"Unresolved Word tracked change <w:{lname}> ({meta}).",
                evidence=snippet or f"<w:{lname}>",
                suggestion="Review and explicitly accept or reject this revision in Word before external handoff.",
            )
        )


def _load_resolved_comment_para_ids(zf: zipfile.ZipFile) -> Set[str]:
    ext_root = _read_zip_xml(zf, "word/commentsExtended.xml")
    if ext_root is None:
        return set()
    resolved: Set[str] = set()
    for elem in ext_root.iter():
        if _local_name(elem.tag) != "commentEx":
            continue
        done_val = _get_attr(elem, "done").strip().lower()
        if done_val in ("1", "true"):
            para_id = _get_attr(elem, "paraId")
            if para_id:
                resolved.add(para_id)
    return resolved


def _audit_docx_comments(zf: zipfile.ZipFile, file_label: str, findings: List[Finding]) -> None:
    comments_root = _read_zip_xml(zf, "word/comments.xml")
    if comments_root is None:
        return
    resolved_para_ids = _load_resolved_comment_para_ids(zf)

    for elem in comments_root:
        if _local_name(elem.tag) != "comment":
            continue
        cid = _get_attr(elem, "id") or "?"
        author = _get_attr(elem, "author") or "unknown"
        date = _get_attr(elem, "date")
        # Check whether any paragraph inside this comment is marked resolved in commentsExtended.xml
        is_resolved = False
        if resolved_para_ids:
            for sub in elem.iter():
                if _local_name(sub.tag) == "p":
                    pid = _get_attr(sub, "paraId")
                    if pid and pid in resolved_para_ids:
                        is_resolved = True
                        break
        if is_resolved:
            continue
        body_text = _extract_element_text(elem).strip()[:140]
        meta = f"id={cid}, author={author}" + (f", date={date}" if date else "")
        findings.append(
            Finding(
                severity="MODERATE",
                code="UNRESOLVED_COMMENT",
                file=file_label,
                location=f"word/comments.xml #{cid}",
                message=f"Open Word review comment ({meta}).",
                evidence=body_text or "(empty comment)",
                suggestion="Resolve and delete closed review comments before sharing externally.",
            )
        )


def _audit_docx_file(
    path: Path,
    file_label: str,
    allow_missing_h1: bool,
) -> Tuple[List[Finding], int]:
    """Return (findings, heading_count)."""
    findings: List[Finding] = []
    headings: List[Tuple[int, str, str, bool]] = []

    with zipfile.ZipFile(path, "r") as zf:
        doc_root = _read_zip_xml(zf, "word/document.xml")
        if doc_root is None:
            raise ValueError("Missing required word/document.xml in .docx archive.")
        style_levels = _load_style_heading_levels(zf)

        _scan_xml_tracked_changes(doc_root, file_label, "word/document.xml", findings)
        _audit_docx_comments(zf, file_label, findings)

        body = None
        for elem in doc_root:
            if _local_name(elem.tag) == "body":
                body = elem
                break
        if body is None:
            body = doc_root

        para_idx = 0
        # Walk direct children of w:body in document order
        for child in body:
            cname = _local_name(child.tag)
            if cname == "p":
                para_idx += 1
                visible_text = _extract_element_text(child, include_del_text=False)
                stripped = visible_text.strip()
                lvl = _paragraph_heading_level(child, style_levels)
                loc = f"para {para_idx}"
                if lvl is not None and stripped:
                    headings.append((lvl, stripped, loc, False))
                    _scan_placeholders(stripped, file_label, f"{loc} (H{lvl})", findings)
                else:
                    if stripped or _paragraph_has_visual_content(child):
                        if headings:
                            h_lvl, h_title, h_loc, _ = headings[-1]
                            headings[-1] = (h_lvl, h_title, h_loc, True)
                    if stripped:
                        _scan_placeholders(stripped, file_label, loc, findings)
            elif cname == "tbl":
                tbl_text = _extract_element_text(child, include_del_text=False).strip()
                if tbl_text and headings:
                    h_lvl, h_title, h_loc, _ = headings[-1]
                    headings[-1] = (h_lvl, h_title, h_loc, True)
                for row_idx, row in enumerate(child, start=1):
                    if _local_name(row.tag) != "tr":
                        continue
                    for cell_idx, tc in enumerate(row, start=1):
                        if _local_name(tc.tag) != "tc":
                            continue
                        cell_text = _extract_element_text(tc, include_del_text=False).strip()
                        if cell_text:
                            _scan_placeholders(cell_text, file_label, f"table r{row_idx}c{cell_idx}", findings)

        # Inspect headers and footers for tracked changes and placeholders
        for member in sorted(zf.namelist()):
            low = member.lower()
            if (low.startswith("word/header") or low.startswith("word/footer")) and low.endswith(".xml"):
                hf_root = _read_zip_xml(zf, member)
                if hf_root is None:
                    continue
                _scan_xml_tracked_changes(hf_root, file_label, member, findings)
                hf_text = _extract_element_text(hf_root, include_del_text=False).strip()
                if hf_text:
                    _scan_placeholders(hf_text, file_label, member, findings)

    _check_heading_sequence_and_empty_sections(file_label, headings, allow_missing_h1, findings)
    return findings, len(headings)


def _audit_markdown_file(
    path: Path,
    file_label: str,
    allow_missing_h1: bool,
) -> Tuple[List[Finding], int]:
    """Return (findings, heading_count)."""
    findings: List[Finding] = []
    headings: List[Tuple[int, str, str, bool]] = []
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()

    in_fence = False
    fence_char = ""
    fence_len = 0

    for line_no, line in enumerate(lines, start=1):
        fence_match = MD_FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                if headings:
                    h_lvl, h_title, h_loc, _ = headings[-1]
                    headings[-1] = (h_lvl, h_title, h_loc, True)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue

        if in_fence:
            continue

        heading_match = MD_HEADING_RE.match(line)
        loc = f"line {line_no}"
        if heading_match:
            lvl = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            headings.append((lvl, title, loc, False))
            _scan_placeholders(title, file_label, f"{loc} (H{lvl})", findings)
            continue

        stripped = line.strip()
        if not stripped:
            continue

        if MD_REVIEW_COMMENT_RE.search(line):
            for c_match in MD_REVIEW_COMMENT_RE.finditer(line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="UNRESOLVED_COMMENT",
                        file=file_label,
                        location=loc,
                        message="Unresolved HTML review comment found in Markdown.",
                        evidence=c_match.group(0).strip()[:140],
                        suggestion="Resolve the review note and remove the HTML comment before publishing.",
                    )
                )
            continue

        if headings:
            h_lvl, h_title, h_loc, _ = headings[-1]
            headings[-1] = (h_lvl, h_title, h_loc, True)

        _scan_placeholders(stripped, file_label, loc, findings)

    _check_heading_sequence_and_empty_sections(file_label, headings, allow_missing_h1, findings)
    return findings, len(headings)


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
        description="Offline .docx/.md document structure auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to a .docx file, .md file, or directory containing them.",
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
        "--allow-missing-h1",
        action="store_true",
        help="Allow Markdown fragments or partial documents that omit a top-level H1/Title.",
    )
    return parser.parse_args(argv)


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Document Structure Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Headings: {summary['headings_scanned']}"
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
        sys.stderr.write(f"error: unsupported file extension (expected .docx or .md): {args.target}\n")
        return 2

    files = _collect_targets(target)
    all_findings: List[Finding] = []
    total_headings = 0

    for fpath in files:
        label = fpath.name if target.is_file() else fpath.relative_to(target).as_posix()
        try:
            if fpath.suffix.lower() == ".docx":
                f_list, n_headings = _audit_docx_file(
                    fpath, label, allow_missing_h1=args.allow_missing_h1
                )
            else:
                f_list, n_headings = _audit_markdown_file(
                    fpath, label, allow_missing_h1=args.allow_missing_h1
                )
        except (zipfile.BadZipFile, ET.ParseError, ValueError, OSError, UnicodeDecodeError) as exc:
            sys.stderr.write(f"error: failed to parse {label}: {exc}\n")
            return 2
        all_findings.extend(f_list)
        total_headings += n_headings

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
        "allow_missing_h1": args.allow_missing_h1,
        "summary": {
            "files_scanned": len(files),
            "headings_scanned": total_headings,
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
