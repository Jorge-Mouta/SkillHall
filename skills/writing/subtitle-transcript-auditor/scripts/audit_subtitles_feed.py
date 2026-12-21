#!/usr/bin/env python3
"""Deterministic, offline, read-only subtitle (.srt/.vtt) and podcast RSS XML auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes input files.

Checks for .srt / .vtt:
  - Missing/invalid WEBVTT header (CRITICAL)
  - Malformed timestamp syntax or out-of-range MM/SS (CRITICAL)
  - Inverted or zero-duration cues where end <= start (CRITICAL)
  - Overlapping cue time ranges where curr.start < prev.end (CRITICAL)
  - Empty cues with no visible text (MODERATE)
  - Reading speed exceeding --max-cps (default 21.0) (MODERATE)
  - Caption line length exceeding --max-line-chars (default 42) (MODERATE)
  - Line count per cue exceeding --max-lines (default 2) (MODERATE)

Checks for podcast RSS .xml / .rss:
  - Invalid XML or disallowed <!ENTITY declarations (CRITICAL)
  - Missing <rss> root or <channel> element (CRITICAL)
  - <item> missing <enclosure> or url/length/type attrs or non-int length (CRITICAL)
  - <item> missing/empty <guid> (CRITICAL)
  - Missing/empty channel <title> or <description> (MODERATE)
  - <item> missing/empty <pubDate> (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
}

SUPPORTED_SUBTITLE_EXTS = {".srt", ".vtt"}
SUPPORTED_FEED_EXTS = {".xml", ".rss"}
SUPPORTED_EXTS = SUPPORTED_SUBTITLE_EXTS | SUPPORTED_FEED_EXTS

SRT_TIMING_RE = re.compile(
    r"^\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*$"
)
VTT_TIMING_RE = re.compile(
    r"^\s*(?:(\d{2,}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{2,}):)?(\d{2}):(\d{2})\.(\d{3})(?:\s+.*)?$"
)
INLINE_TAG_RE = re.compile(r"<[^>]+>")
ENTITY_DECL_RE = re.compile(r"<!\s*ENTITY\b", re.IGNORECASE)

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    location: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only subtitle (.srt/.vtt) and podcast RSS (.xml/.rss) auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="File (.srt/.vtt/.xml/.rss) or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without exiting non-zero on CRITICAL issues (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--max-cps",
        type=float,
        default=21.0,
        help="Maximum allowed visible characters per second (default: 21.0).",
    )
    parser.add_argument(
        "--max-line-chars",
        type=int,
        default=42,
        help="Maximum visible characters per caption line (default: 42).",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=2,
        help="Maximum non-empty text lines per cue (default: 2).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip when scanning a directory.",
    )
    return parser.parse_args(argv)


def to_ms(hours: int, minutes: int, seconds: int, millis: int) -> Tuple[int | None, str | None]:
    if minutes >= 60 or seconds >= 60 or millis >= 1000:
        return None, f"out-of-range time component ({hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d})"
    return ((hours * 3600 + minutes * 60 + seconds) * 1000) + millis, None


def strip_caption_markup(line: str) -> str:
    return INLINE_TAG_RE.sub("", line).strip()


def format_ms(ms: int) -> str:
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def check_cue_readability(
    rel_path: str,
    cue_label: str,
    start_ms: int,
    end_ms: int,
    text_lines: List[str],
    max_cps: float,
    max_line_chars: int,
    max_lines: int,
    findings: List[Finding],
) -> None:
    visible_lines = [strip_caption_markup(ln) for ln in text_lines]
    non_empty = [ln for ln in visible_lines if ln]

    if not non_empty:
        findings.append(
            Finding(
                severity="MODERATE",
                code="EMPTY_CUE",
                path=rel_path,
                location=cue_label,
                message="Cue contains no visible caption text.",
                suggestion="Remove the blank cue or populate its transcript text.",
            )
        )
        return

    if len(non_empty) > max_lines:
        findings.append(
            Finding(
                severity="MODERATE",
                code="TOO_MANY_LINES",
                path=rel_path,
                location=cue_label,
                message=f"Cue has {len(non_empty)} lines, exceeding max_lines={max_lines}.",
                suggestion="Split the cue into sequential cues with at most 2 lines each.",
            )
        )

    for idx, vline in enumerate(non_empty, start=1):
        if len(vline) > max_line_chars:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="LINE_TOO_LONG",
                    path=rel_path,
                    location=f"{cue_label}:L{idx}",
                    message=f"Line length {len(vline)} exceeds max_line_chars={max_line_chars}.",
                    suggestion="Reflow the line at a natural phrase boundary or split into two cues.",
                )
            )

    duration_ms = end_ms - start_ms
    if duration_ms > 0:
        visible_text = " ".join(non_empty)
        cps = len(visible_text) / (duration_ms / 1000.0)
        if cps > max_cps:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXCESSIVE_CPS",
                    path=rel_path,
                    location=cue_label,
                    message=(
                        f"Reading speed {cps:.1f} chars/sec exceeds max_cps={max_cps:.1f} "
                        f"({len(visible_text)} chars in {duration_ms / 1000.0:.2f}s)."
                    ),
                    suggestion="Extend cue duration into available pause or tighten phrasing.",
                )
            )


def split_blocks(normalized_text: str) -> List[Tuple[int, List[str]]]:
    """Return list of (1-based start_line, lines) separated by blank lines."""
    blocks: List[Tuple[int, List[str]]] = []
    lines = normalized_text.split("\n")
    buf: List[str] = []
    block_start = 1

    for line_no, line in enumerate(lines, start=1):
        if line.strip() == "":
            if buf:
                blocks.append((block_start, buf))
                buf = []
            continue
        if not buf:
            block_start = line_no
        buf.append(line)

    if buf:
        blocks.append((block_start, buf))
    return blocks


def audit_subtitle_file(
    path: Path,
    rel_path: str,
    max_cps: float,
    max_line_chars: int,
    max_lines: int,
    findings: List[Finding],
) -> int:
    ext = path.suffix.lower()
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    blocks = split_blocks(normalized)

    if ext == ".vtt":
        if not blocks:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_VTT_HEADER",
                    path=rel_path,
                    location="line 1",
                    message="Empty WebVTT file; missing required 'WEBVTT' header.",
                    suggestion="Add 'WEBVTT' as the first line followed by a blank line.",
                )
            )
            return 0
        first_line = blocks[0][1][0]
        if first_line != "WEBVTT" and not first_line.startswith(("WEBVTT ", "WEBVTT\t")):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_VTT_HEADER",
                    path=rel_path,
                    location="line 1",
                    message=f"Invalid WebVTT header: '{first_line}'. Expected 'WEBVTT'.",
                    suggestion="Ensure the file starts with 'WEBVTT' (followed by optional space/tab metadata).",
                )
            )
            # Still attempt to inspect remaining blocks after line 1
            cue_blocks = blocks[1:]
        else:
            cue_blocks = blocks[1:]
    else:
        cue_blocks = blocks

    cue_count = 0
    prev_end_ms: int | None = None
    prev_cue_label = ""

    for start_line, lines in cue_blocks:
        first_stripped = lines[0].strip()
        if ext == ".vtt" and (
            first_stripped == "NOTE"
            or first_stripped.startswith(("NOTE ", "NOTE\t"))
            or first_stripped in ("STYLE", "REGION")
        ):
            continue

        cue_count += 1
        cue_label = f"cue {cue_count} (line {start_line})"
        timing_idx = 0
        timing_re = VTT_TIMING_RE if ext == ".vtt" else SRT_TIMING_RE

        if "-->" not in lines[0]:
            if len(lines) >= 2 and "-->" in lines[1]:
                cue_id = lines[0].strip()
                if cue_id:
                    cue_label = f"cue {cue_id} (line {start_line})"
                timing_idx = 1
            else:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="MALFORMED_TIMESTAMP",
                        path=rel_path,
                        location=cue_label,
                        message=f"Missing or malformed timestamp line near '{lines[0].strip()}'.",
                        suggestion="Use valid 'HH:MM:SS,mmm --> HH:MM:SS,mmm' (.srt) or 'HH:MM:SS.mmm --> HH:MM:SS.mmm' (.vtt) timing.",
                    )
                )
                continue

        timing_line = lines[timing_idx]
        match = timing_re.match(timing_line)
        if not match:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MALFORMED_TIMESTAMP",
                    path=rel_path,
                    location=cue_label,
                    message=f"Malformed timestamp line: '{timing_line.strip()}'.",
                    suggestion="Verify delimiter (comma for .srt, dot for .vtt) and 3-digit milliseconds.",
                )
            )
            continue

        groups = match.groups()
        sh = int(groups[0]) if groups[0] is not None else 0
        sm, ss, sms = int(groups[1]), int(groups[2]), int(groups[3])
        eh = int(groups[4]) if groups[4] is not None else 0
        em, es, ems = int(groups[5]), int(groups[6]), int(groups[7])

        start_ms, start_err = to_ms(sh, sm, ss, sms)
        end_ms, end_err = to_ms(eh, em, es, ems)
        if start_err or end_err or start_ms is None or end_ms is None:
            detail = start_err or end_err or "invalid timestamp"
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MALFORMED_TIMESTAMP",
                    path=rel_path,
                    location=cue_label,
                    message=f"Invalid timestamp value: {detail}.",
                    suggestion="Keep minutes and seconds in 00..59 and milliseconds in 000..999.",
                )
            )
            continue

        if end_ms <= start_ms:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVERTED_TIMESTAMP",
                    path=rel_path,
                    location=cue_label,
                    message=(
                        f"Cue end ({format_ms(end_ms)}) is less than or equal to start ({format_ms(start_ms)})."
                    ),
                    suggestion="Adjust end timestamp so end > start with positive duration.",
                )
            )

        if prev_end_ms is not None and start_ms < prev_end_ms:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="OVERLAPPING_CUES",
                    path=rel_path,
                    location=cue_label,
                    message=(
                        f"Cue starts at {format_ms(start_ms)} before previous {prev_cue_label} "
                        f"ends at {format_ms(prev_end_ms)}."
                    ),
                    suggestion="Trim the previous cue end or delay this cue start so cues do not overlap.",
                )
            )

        if prev_end_ms is None or end_ms > prev_end_ms:
            prev_end_ms = end_ms
            prev_cue_label = cue_label

        text_lines = lines[timing_idx + 1 :]
        check_cue_readability(
            rel_path=rel_path,
            cue_label=cue_label,
            start_ms=start_ms,
            end_ms=end_ms,
            text_lines=text_lines,
            max_cps=max_cps,
            max_line_chars=max_line_chars,
            max_lines=max_lines,
            findings=findings,
        )

    return cue_count


def local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def find_direct_child(elem: ET.Element, name: str) -> ET.Element | None:
    target = name.lower()
    for child in elem:
        if local_tag(child.tag) == target:
            return child
    return None


def audit_rss_file(path: Path, rel_path: str, findings: List[Finding]) -> int:
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if ENTITY_DECL_RE.search(raw):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_XML",
                path=rel_path,
                location="document",
                message="Feed contains disallowed DTD <!ENTITY declaration; aborted offline parse.",
                suggestion="Remove DTD entity declarations from the RSS XML before auditing or publishing.",
            )
        )
        return 0

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_XML",
                path=rel_path,
                location="document",
                message=f"XML parsing failed: {exc}",
                suggestion="Fix malformed tags, unescaped ampersands, or unclosed elements in the feed.",
            )
        )
        return 0

    if local_tag(root.tag) != "rss":
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RSS_CHANNEL",
                path=rel_path,
                location=f"root <{root.tag}>",
                message=f"Expected <rss> root element, found <{root.tag}>.",
                suggestion="Wrap podcast feed metadata inside RSS 2.0 <rss version='2.0'><channel>...</channel></rss>.",
            )
        )
        return 0

    channel = find_direct_child(root, "channel")
    if channel is None:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_RSS_CHANNEL",
                path=rel_path,
                location="rss",
                message="RSS feed is missing required <channel> element.",
                suggestion="Add a <channel> element inside <rss> containing title, description, and items.",
            )
        )
        return 0

    title_el = find_direct_child(channel, "title")
    if title_el is None or not (title_el.text or "").strip():
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_CHANNEL_METADATA",
                path=rel_path,
                location="channel",
                message="Channel is missing a non-empty <title> element.",
                suggestion="Provide the canonical show title inside <channel><title>.",
            )
        )

    desc_el = find_direct_child(channel, "description")
    if desc_el is None or not (desc_el.text or "").strip():
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_CHANNEL_METADATA",
                path=rel_path,
                location="channel",
                message="Channel is missing a non-empty <description> element.",
                suggestion="Provide a show summary inside <channel><description>.",
            )
        )

    items = [child for child in channel if local_tag(child.tag) == "item"]
    for idx, item in enumerate(items, start=1):
        item_loc = f"item #{idx}"
        enclosure = find_direct_child(item, "enclosure")
        if enclosure is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_ENCLOSURE",
                    path=rel_path,
                    location=item_loc,
                    message="Episode <item> is missing required <enclosure> element.",
                    suggestion="Add <enclosure url='...' length='...' type='audio/mpeg'/> from verified hosting metadata.",
                )
            )
        else:
            missing_attrs = [
                attr for attr in ("url", "length", "type") if not (enclosure.attrib.get(attr) or "").strip()
            ]
            if missing_attrs:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_ENCLOSURE",
                        path=rel_path,
                        location=item_loc,
                        message=f"Episode <enclosure> is missing required attribute(s): {', '.join(missing_attrs)}.",
                        suggestion="Supply verified url, byte length, and MIME type attributes without fabricating values.",
                    )
                )
            else:
                length_val = enclosure.attrib["length"].strip()
                if not length_val.isdigit():
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="INVALID_ENCLOSURE",
                            path=rel_path,
                            location=item_loc,
                            message=f"Episode <enclosure> length='{length_val}' is not a non-negative integer byte count.",
                            suggestion="Replace length with the exact media file size in bytes.",
                        )
                    )

        guid_el = find_direct_child(item, "guid")
        if guid_el is None or not (guid_el.text or "").strip():
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_ITEM_GUID",
                    path=rel_path,
                    location=item_loc,
                    message="Episode <item> is missing a non-empty <guid> element.",
                    suggestion="Add a stable unique <guid> for this episode.",
                )
            )

        pubdate_el = find_direct_child(item, "pubDate")
        if pubdate_el is None or not (pubdate_el.text or "").strip():
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_ITEM_PUBDATE",
                    path=rel_path,
                    location=item_loc,
                    message="Episode <item> is missing a non-empty <pubDate> element.",
                    suggestion="Add an RFC 2822 <pubDate> timestamp from the verified release date.",
                )
            )

    return len(items)


def collect_target_files(target: Path, extra_ignores: Set[str]) -> Tuple[Path, List[Tuple[Path, str]]]:
    if target.is_file():
        return target.parent, [(target, target.name)]

    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    collected: List[Tuple[Path, str]] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() in SUPPORTED_EXTS:
                collected.append((fpath, fpath.relative_to(target).as_posix()))
    return target, collected


def audit_target(
    target: Path,
    max_cps: float,
    max_line_chars: int,
    max_lines: int,
    extra_ignores: Set[str],
    dry_run: bool,
) -> Dict[str, object]:
    _, files = collect_target_files(target, extra_ignores)
    findings: List[Finding] = []
    total_cues = 0
    total_rss_items = 0

    for fpath, rel_path in files:
        ext = fpath.suffix.lower()
        if ext in SUPPORTED_SUBTITLE_EXTS:
            total_cues += audit_subtitle_file(
                path=fpath,
                rel_path=rel_path,
                max_cps=max_cps,
                max_line_chars=max_line_chars,
                max_lines=max_lines,
                findings=findings,
            )
        elif ext in SUPPORTED_FEED_EXTS:
            total_rss_items += audit_rss_file(path=fpath, rel_path=rel_path, findings=findings)

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 99), f.path, f.code, f.location))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target.as_posix(),
        "thresholds": {
            "max_cps": max_cps,
            "max_line_chars": max_line_chars,
            "max_lines": max_lines,
        },
        "summary": {
            "files_scanned": len(files),
            "cues_scanned": total_cues,
            "rss_items_scanned": total_rss_items,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(f) for f in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Subtitle & Podcast Feed Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Cues: {summary['cues_scanned']} | "
            f"RSS items: {summary['rss_items_scanned']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['path']} [{item['location']}] | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_cps <= 0 or args.max_line_chars <= 0 or args.max_lines <= 0:
        sys.stderr.write("error: --max-cps, --max-line-chars, and --max-lines must be > 0\n")
        return 2

    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTS:
        sys.stderr.write(
            f"error: unsupported file extension '{target.suffix}'; expected .srt, .vtt, .xml, or .rss\n"
        )
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_target(
        target=target,
        max_cps=args.max_cps,
        max_line_chars=args.max_line_chars,
        max_lines=args.max_lines,
        extra_ignores=extra_ignores,
        dry_run=args.dry_run,
    )

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
