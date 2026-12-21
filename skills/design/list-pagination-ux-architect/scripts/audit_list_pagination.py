#!/usr/bin/env python3
"""Offline stdlib auditor for list pagination and Show More / Load More UX."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SCAN_EXTENSIONS = {".html", ".htm", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".css"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}

LOAD_MORE_RE = re.compile(r"\b(load\s+more|show\s+more|view\s+more)\b", re.IGNORECASE)
QUANTIFIED_COUNT_RE = re.compile(
    r"(showing\s+\$\{|showing\s+\d+\s+of\s+\d+|of\s+\$\{|\d+\s+more|\$\{[^}]+\}\s+more|remaining)",
    re.IGNORECASE,
)
LIVE_REGION_RE = re.compile(r'(role\s*=\s*["\']status["\']|aria-live\s*=\s*["\']polite["\'])', re.IGNORECASE)
FOCUS_HANDOFF_RE = re.compile(r'(tabindex\s*=\s*["\']-1["\']|tabIndex\s*=\s*-1|\.setAttribute\(\s*["\']tabindex["\']\s*,\s*["\']-1["\'])')
FOCUS_CALL_RE = re.compile(r"\.focus\s*\(")
INFINITE_SCROLL_RE = re.compile(r"IntersectionObserver", re.IGNORECASE)
NOSCRIPT_OR_SITEMAP_RE = re.compile(r"(<noscript|sitemap\.xml|rel\s*=\s*[\"']next[\"']|\?page=)", re.IGNORECASE)
PAGE_LIMIT_RE = re.compile(r"(visibleCount|pageSize|PAGE_SIZE|BATCH_SIZE|showMore|loadMore|slice\s*\(\s*0\s*,)", re.IGNORECASE)


def collect_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SCAN_EXTENSIONS else []
    files: List[Path] = []
    for path in sorted(target.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SCAN_EXTENSIONS:
            files.append(path)
    return files


def audit_directory(target: Path, max_batch_desktop: int = 48) -> Dict[str, Any]:
    files = collect_files(target)
    findings: List[Dict[str, str]] = []

    if not files:
        findings.append(
            {
                "severity": "CRITICAL",
                "check": "no-scannable-files",
                "location": str(target),
                "evidence": "No HTML/JS/CSS source files found in target path.",
                "fix": "Point the auditor at a directory or file containing list templates/scripts.",
            }
        )
        return {"status": "FAIL", "files_scanned": 0, "findings": findings}

    combined_html_js = ""
    has_load_more = False
    has_quantified_count = False
    has_live_region = False
    has_focus_handoff = False
    has_focus_call = False
    has_infinite_scroll = False
    has_seo_fallback = False
    has_pagination_slice = False

    load_more_loc = ""
    infinite_loc = ""

    for fpath in files:
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(fpath.relative_to(target)) if target.is_dir() else fpath.name
        ext = fpath.suffix.lower()
        if ext in {".html", ".htm", ".js", ".mjs", ".ts", ".tsx", ".jsx"}:
            combined_html_js += "\n" + text
            if LOAD_MORE_RE.search(text):
                has_load_more = True
                if not load_more_loc:
                    load_more_loc = rel
            if QUANTIFIED_COUNT_RE.search(text):
                has_quantified_count = True
            if LIVE_REGION_RE.search(text):
                has_live_region = True
            if FOCUS_HANDOFF_RE.search(text):
                has_focus_handoff = True
            if FOCUS_CALL_RE.search(text):
                has_focus_call = True
            if INFINITE_SCROLL_RE.search(text):
                has_infinite_scroll = True
                if not infinite_loc:
                    infinite_loc = rel
            if NOSCRIPT_OR_SITEMAP_RE.search(text):
                has_seo_fallback = True
            if PAGE_LIMIT_RE.search(text):
                has_pagination_slice = True

            # Check for oversized hardcoded desktop batch size > max_batch_desktop
            for m in re.finditer(r"\b(?:BATCH_SIZE|PAGE_SIZE|DESKTOP_BATCH_SIZE|INITIAL_VISIBLE)\s*=\s*(\d+)", text):
                val = int(m.group(1))
                if val > max_batch_desktop:
                    findings.append(
                        {
                            "severity": "MODERATE",
                            "check": "oversized-initial-batch",
                            "location": rel,
                            "evidence": f"{m.group(0)} exceeds recommended desktop ceiling ({max_batch_desktop}).",
                            "fix": f"Lower initial batch size to 18-36 (e.g. 24) aligned to grid columns.",
                        }
                    )

    if has_infinite_scroll and not has_load_more:
        findings.append(
            {
                "severity": "CRITICAL",
                "check": "unguarded-infinite-scroll",
                "location": infinite_loc,
                "evidence": "IntersectionObserver detected without an explicit Show More / Load More user control.",
                "fix": "Replace automatic infinite scroll with a quantified Show More button so footers stay reachable.",
            }
        )

    if has_load_more:
        if not has_quantified_count:
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "unquantified-load-more",
                    "location": load_more_loc,
                    "evidence": "Show More / Load More control found without 'Showing X of Y' or remaining count copy.",
                    "fix": "Display 'Showing X of Y' progress copy and quantify the button (e.g. 'Show 24 more').",
                }
            )
        if not has_live_region:
            findings.append(
                {
                    "severity": "CRITICAL",
                    "check": "missing-aria-live-status",
                    "location": load_more_loc,
                    "evidence": "Show More / Load More control lacks a pre-mounted role='status' or aria-live='polite' announcer.",
                    "fix": "Add a persistent role='status' aria-live='polite' element and announce newly loaded counts.",
                }
            )
        if not (has_focus_handoff and has_focus_call):
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "missing-focus-handoff",
                    "location": load_more_loc,
                    "evidence": "Show More control lacks tabindex='-1' + .focus() handoff to the first newly revealed item.",
                    "fix": "Set tabindex='-1' on the first newly revealed item and call .focus({ preventScroll: true }).",
                }
            )
        if not has_seo_fallback:
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "missing-seo-crawl-fallback",
                    "location": load_more_loc,
                    "evidence": "Client-side Show More has no <noscript> links, rel='next', ?page= links, or sitemap reference.",
                    "fix": "Provide crawlable <noscript> links, static item routes, or <a href='?page=2'> pagination.",
                }
            )
    elif not has_pagination_slice:
        findings.append(
            {
                "severity": "INFO",
                "check": "unbounded-list-check",
                "location": str(target),
                "evidence": "No pagination slice or Show More / Load More control detected.",
                "fix": "If the catalog exceeds 30 items, add responsive bounded batching (24 desktop / 12 mobile) with a quantified Show More button.",
            }
        )

    critical_count = sum(1 for f in findings if f["severity"] == "CRITICAL")
    moderate_count = sum(1 for f in findings if f["severity"] == "MODERATE")
    return {
        "status": "FAIL" if critical_count > 0 else "PASS",
        "files_scanned": len(files),
        "has_load_more": has_load_more,
        "has_quantified_count": has_quantified_count,
        "has_live_region": has_live_region,
        "has_focus_handoff": has_focus_handoff and has_focus_call,
        "has_seo_fallback": has_seo_fallback,
        "critical_count": critical_count,
        "moderate_count": moderate_count,
        "findings": findings,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit web catalog list pagination and Show More UX patterns offline."
    )
    parser.add_argument("target", help="Target directory or HTML/JS file to audit")
    parser.add_argument(
        "--max-batch-desktop",
        type=int,
        default=48,
        help="Maximum recommended initial desktop batch size (default: 48)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate target path and list files without failing on findings",
    )
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        msg = {"status": "ERROR", "error": f"Target path does not exist: {target}"}
        if args.format == "json":
            print(json.dumps(msg, indent=2))
        else:
            print(f"ERROR: Target path does not exist: {target}", file=sys.stderr)
        return 1

    if args.dry_run:
        files = collect_files(target)
        payload = {
            "mode": "dry-run",
            "status": "PASS",
            "target": str(target),
            "files_matched": len(files),
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(f"DRY-RUN PASS: {len(files)} file(s) matched under {target}")
        return 0

    report = audit_directory(target, max_batch_desktop=args.max_batch_desktop)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"STATUS: {report['status']} "
            f"(files={report['files_scanned']}, critical={report['critical_count']}, moderate={report['moderate_count']})"
        )
        for item in report["findings"]:
            print(
                f"[{item['severity']}] {item['check']} ({item['location']}): "
                f"{item['evidence']} -> {item['fix']}"
            )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
