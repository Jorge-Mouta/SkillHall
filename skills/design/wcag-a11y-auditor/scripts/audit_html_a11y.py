#!/usr/bin/env python3
"""Offline static WCAG 2.2 A/AA auditor for HTML and CSS files.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


class A11yHTMLParser(HTMLParser):
    def __init__(self, rel: str) -> None:
        super().__init__()
        self.rel = rel
        self.findings: List[Dict[str, str]] = []
        self.has_html = False
        self.has_lang = False
        self.has_main = False
        self.labels_for: set[str] = set()
        self.inputs: List[Tuple[int, Dict[str, Optional[str]]]] = []
        self.headings: List[Tuple[int, int]] = []
        self._in_button = False
        self._button_line = 0
        self._button_attrs: Dict[str, Optional[str]] = {}
        self._button_text = ""

    def handle_starttag(self, tag: str, attrs_list: List[Tuple[str, Optional[str]]]) -> None:
        line = self.getpos()[0]
        attrs = {k.lower(): v for k, v in attrs_list}
        t = tag.lower()

        if t == "html":
            self.has_html = True
            if attrs.get("lang"):
                self.has_lang = True
        elif t == "main":
            self.has_main = True
        elif t == "img":
            if "alt" not in attrs:
                self.findings.append({
                    "severity": "CRITICAL",
                    "wcag": "1.1.1",
                    "location": f"{self.rel}:{line}",
                    "defect": "<img> missing alt attribute",
                })
        elif t == "label" and attrs.get("for"):
            self.labels_for.add(str(attrs["for"]))
        elif t in {"input", "select", "textarea"}:
            if attrs.get("type", "").lower() not in {"hidden", "submit", "button", "reset"}:
                self.inputs.append((line, attrs))
        elif t in {"div", "span"} and "onclick" in attrs and "role" not in attrs:
            self.findings.append({
                "severity": "CRITICAL",
                "wcag": "2.1.1",
                "location": f"{self.rel}:{line}",
                "defect": f"Clickable <{t} onclick=...> lacks keyboard-accessible semantic button/role",
            })
        elif t == "button":
            self._in_button = True
            self._button_line = line
            self._button_attrs = attrs
            self._button_text = ""
        elif re.fullmatch(r"h[1-6]", t):
            self.headings.append((line, int(t[1])))

    def handle_data(self, data: str) -> None:
        if self._in_button:
            self._button_text += data.strip()

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "button" and self._in_button:
            has_name = bool(self._button_text or self._button_attrs.get("aria-label") or self._button_attrs.get("aria-labelledby") or self._button_attrs.get("title"))
            if not has_name:
                self.findings.append({
                    "severity": "CRITICAL",
                    "wcag": "4.1.2",
                    "location": f"{self.rel}:{self._button_line}",
                    "defect": "<button> has no visible text or aria-label",
                })
            self._in_button = False

    def finalize(self) -> List[Dict[str, str]]:
        if self.has_html and not self.has_lang:
            self.findings.append({
                "severity": "MODERATE",
                "wcag": "3.1.1",
                "location": f"{self.rel}:1",
                "defect": "<html> element missing lang attribute",
            })
        if self.has_html and not self.has_main:
            self.findings.append({
                "severity": "MODERATE",
                "wcag": "1.3.1",
                "location": f"{self.rel}:1",
                "defect": "Document missing <main> landmark",
            })
        for line, attrs in self.inputs:
            fid = attrs.get("id")
            if not (attrs.get("aria-label") or attrs.get("aria-labelledby") or (fid and fid in self.labels_for)):
                self.findings.append({
                    "severity": "CRITICAL",
                    "wcag": "1.3.1",
                    "location": f"{self.rel}:{line}",
                    "defect": "Form control lacks associated <label for> or aria-label",
                })
        prev_level = 0
        for line, level in self.headings:
            if prev_level and level > prev_level + 1:
                self.findings.append({
                    "severity": "MODERATE",
                    "wcag": "1.3.1",
                    "location": f"{self.rel}:{line}",
                    "defect": f"Skipped heading level h{prev_level} -> h{level}",
                })
            prev_level = level
        return self.findings


def audit_a11y(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
    findings: List[Dict[str, str]] = []
    scanned = 0

    for fp in files:
        ext = fp.suffix.lower()
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        if ext in {".html", ".htm"}:
            scanned += 1
            parser = A11yHTMLParser(rel)
            parser.feed(fp.read_text(encoding="utf-8", errors="replace"))
            findings.extend(parser.finalize())
        elif ext == ".css":
            scanned += 1
            text = fp.read_text(encoding="utf-8", errors="replace")
            has_focus_visible = ":focus-visible" in text
            for idx, line in enumerate(text.splitlines(), start=1):
                if re.search(r"outline\s*:\s*(none|0)\b", line) and not has_focus_visible:
                    findings.append({
                        "severity": "CRITICAL",
                        "wcag": "2.4.7",
                        "location": f"{rel}:{idx}",
                        "defect": "Removes focus outline without :focus-visible replacement",
                    })

    critical = sum(1 for f in findings if f["severity"] == "CRITICAL")
    moderate = sum(1 for f in findings if f["severity"] == "MODERATE")
    return {
        "files_scanned": scanned,
        "status": "PASS" if critical == 0 else "FAIL",
        "critical_count": critical,
        "moderate_count": moderate,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Static WCAG 2.2 A/AA HTML & CSS accessibility auditor.")
    parser.add_argument("target", help="HTML/CSS file or directory to audit")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only static audit (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = audit_a11y(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"STATUS: {report['status']} | files={report['files_scanned']} | "
            f"critical={report['critical_count']} | moderate={report['moderate_count']}"
        )
        for f in report["findings"]:
            print(f"  [{f['severity']}] WCAG {f['wcag']} {f['location']}: {f['defect']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
