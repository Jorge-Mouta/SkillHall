#!/usr/bin/env python3
"""Offline stdlib auditor for header navigation bars and W3C APG disclosure menus."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
UNICODE_CARET_RE = re.compile(r'content\s*:\s*["\'][^"\']*[\u25be\u25bc\u25b8\u25b6][^"\']*["\']')


class HeaderNavParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_header = False
        self.header_depth = 0
        self.all_ids: Set[str] = set()
        self.header_has_nav = False
        self.primary_nav_depth = 0
        self.primary_nav_items = 0
        self.disclosure_buttons: List[Dict[str, str]] = []
        self.role_menu_in_header: List[str] = []
        self.details_nav_in_header: int = 0
        self.boxed_items_in_popover: List[str] = []
        self.in_popover_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "").strip()
        if el_id:
            self.all_ids.add(el_id)

        cls = attr_map.get("class", "")
        cls_tokens = set(cls.split())

        if tag == "header":
            self.in_header = True
            self.header_depth += 1
            return

        if not self.in_header:
            return

        if tag == "nav":
            self.header_has_nav = True
            if "nav-links" in cls_tokens:
                self.primary_nav_depth += 1

        if self.primary_nav_depth > 0:
            if tag in ("a", "button") and ("nav-link" in cls_tokens or "nav-disclosure-trigger" in cls_tokens):
                self.primary_nav_items += 1

        if attr_map.get("role", "").lower() in ("menu", "menuitem"):
            self.role_menu_in_header.append(f"<{tag} role='{attr_map.get('role')}'>")

        if tag == "details" and ("nav-contribute" in cls_tokens):
            self.details_nav_in_header += 1

        if "nav-popover" in cls_tokens or "nav-contribute-panel" in cls_tokens:
            self.in_popover_depth += 1

        if self.in_popover_depth > 0 and tag in ("a", "button"):
            if "nav-btn" in cls_tokens and "nav-menu-item" not in cls_tokens:
                self.boxed_items_in_popover.append(el_id or cls)

        if tag == "button" and ("aria-expanded" in attr_map or "aria-controls" in attr_map):
            self.disclosure_buttons.append(
                {
                    "id": el_id or "(unnamed)",
                    "aria-expanded": attr_map.get("aria-expanded", ""),
                    "aria-controls": attr_map.get("aria-controls", ""),
                }
            )

    def handle_endtag(self, tag: str) -> None:
        if tag == "header" and self.in_header:
            self.header_depth -= 1
            if self.header_depth <= 0:
                self.in_header = False
                self.header_depth = 0
                self.primary_nav_depth = 0
                self.in_popover_depth = 0
            return
        if not self.in_header:
            return
        if tag == "nav" and self.primary_nav_depth > 0:
            self.primary_nav_depth -= 1
        if tag in ("div", "ul") and self.in_popover_depth > 0:
            self.in_popover_depth -= 1


def collect_files(target: Path) -> Tuple[List[Path], List[Path]]:
    if target.is_file():
        if target.suffix.lower() in {".html", ".htm"}:
            return [target], []
        if target.suffix.lower() == ".css":
            return [], [target]
        return [], []
    html_files: List[Path] = []
    css_files: List[Path] = []
    for p in sorted(target.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        suf = p.suffix.lower()
        if suf in {".html", ".htm"}:
            html_files.append(p)
        elif suf == ".css":
            css_files.append(p)
    return html_files, css_files


def audit_target(target: Path, max_nav_items: int = 7) -> Dict[str, Any]:
    html_files, css_files = collect_files(target)
    findings: List[Dict[str, str]] = []

    if not html_files and not css_files:
        findings.append(
            {
                "severity": "CRITICAL",
                "check": "no-scannable-files",
                "location": str(target),
                "evidence": "No HTML or CSS files found in target.",
                "fix": "Pass a directory or file containing header navigation markup.",
            }
        )
        return {"status": "FAIL", "html_scanned": 0, "css_scanned": 0, "critical_count": 1, "moderate_count": 0, "findings": findings}

    for hp in html_files:
        rel = str(hp.relative_to(target)) if target.is_dir() else hp.name
        text = hp.read_text(encoding="utf-8", errors="replace")
        parser = HeaderNavParser()
        parser.feed(text)

        if parser.primary_nav_items > max_nav_items:
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "nav-item-budget-exceeded",
                    "location": rel,
                    "evidence": f"Primary nav has {parser.primary_nav_items} items (ceiling: {max_nav_items}).",
                    "fix": f"Group secondary routes into a disclosure menu to stay within 3-{max_nav_items} top-level items.",
                }
            )

        for hit in parser.role_menu_in_header:
            findings.append(
                {
                    "severity": "CRITICAL",
                    "check": "aria-menu-antipattern",
                    "location": rel,
                    "evidence": f"[ARIA-MENU-ANTIPATTERN] Found {hit} inside <header>.",
                    "fix": "Use W3C APG disclosure buttons (aria-expanded + aria-controls) with standard links/buttons instead of role='menu'.",
                }
            )

        if parser.details_nav_in_header > 0:
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "details-nav-contribute",
                    "location": rel,
                    "evidence": "Contribute menu uses <details> instead of a W3C APG disclosure <button aria-expanded aria-controls>.",
                    "fix": "Replace <details class='nav-contribute'> with a native <button aria-expanded='false' aria-controls='...'> + SVG chevron.",
                }
            )

        for boxed in parser.boxed_items_in_popover:
            findings.append(
                {
                    "severity": "MODERATE",
                    "check": "double-boxed-popover-item",
                    "location": rel,
                    "evidence": f"Menu item '{boxed}' reuses bordered .nav-btn inside a bordered popover.",
                    "fix": "Use borderless .nav-menu-item rows (border: 1px solid transparent) with subtle hover tint and icon tiles.",
                }
            )

        for btn in parser.disclosure_buttons:
            ctrl = btn["aria-controls"]
            exp = btn["aria-expanded"]
            if ctrl and ctrl not in parser.all_ids:
                findings.append(
                    {
                        "severity": "CRITICAL",
                        "check": "broken-disclosure-wiring",
                        "location": rel,
                        "evidence": f"[BROKEN-DISCLOSURE-WIRING] Button '{btn['id']}' aria-controls='{ctrl}' has no matching id.",
                        "fix": f"Ensure the controlled panel element has id='{ctrl}'.",
                    }
                )
            if ctrl and exp not in ("true", "false"):
                findings.append(
                    {
                        "severity": "CRITICAL",
                        "check": "missing-aria-expanded",
                        "location": rel,
                        "evidence": f"[BROKEN-DISCLOSURE-WIRING] Button '{btn['id']}' controls '{ctrl}' without aria-expanded='true|false'.",
                        "fix": "Add aria-expanded='false' on initial render and toggle it on open/close.",
                    }
                )

    for cp in css_files:
        rel = str(cp.relative_to(target)) if target.is_dir() else cp.name
        text = cp.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), start=1):
            if UNICODE_CARET_RE.search(line):
                findings.append(
                    {
                        "severity": "INFO",
                        "check": "unicode-caret-glyph",
                        "location": f"{rel}:{lineno}",
                        "evidence": "CSS pseudo-element uses a raw Unicode caret glyph.",
                        "fix": "Prefer an inline 12-14px SVG chevron with smooth 180deg rotation on [aria-expanded='true'].",
                    }
                )

    critical = sum(1 for f in findings if f["severity"] == "CRITICAL")
    moderate = sum(1 for f in findings if f["severity"] == "MODERATE")
    return {
        "status": "FAIL" if critical > 0 else "PASS",
        "html_scanned": len(html_files),
        "css_scanned": len(css_files),
        "critical_count": critical,
        "moderate_count": moderate,
        "findings": findings,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit header navigation bars and W3C APG disclosure dropdown menus offline."
    )
    parser.add_argument("target", help="Target directory or HTML/CSS file to audit")
    parser.add_argument("--max-nav-items", type=int, default=7, help="Max primary top-level nav items (default: 7)")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true", help="List matched files without failing on findings")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        msg = {"status": "ERROR", "error": f"Target not found: {target}"}
        print(json.dumps(msg, indent=2) if args.format == "json" else f"ERROR: Target not found: {target}")
        return 1

    html_files, css_files = collect_files(target)
    if args.dry_run:
        res = {"mode": "dry-run", "status": "PASS", "target": str(target), "html_matched": len(html_files), "css_matched": len(css_files)}
        print(json.dumps(res, indent=2) if args.format == "json" else f"DRY-RUN PASS: html={len(html_files)}, css={len(css_files)}")
        return 0

    report = audit_target(target, max_nav_items=args.max_nav_items)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} (html={report['html_scanned']}, css={report['css_scanned']}, critical={report['critical_count']}, moderate={report['moderate_count']})")
        for item in report["findings"]:
            print(f"[{item['severity']}] {item['check']} ({item['location']}): {item['evidence']} -> {item['fix']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
