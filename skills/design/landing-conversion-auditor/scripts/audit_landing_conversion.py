#!/usr/bin/env python3
"""Deterministic, offline, read-only landing page conversion auditor.

Python 3.10+ stdlib only (uses html.parser). Never modifies, creates, or deletes files.

Checks per HTML page:
  - Missing or multiple <h1> tags (CRITICAL)
  - Missing actionable primary CTA link/button in hero / above-the-fold scope (CRITICAL)
  - Empty href="", bare href="#", or javascript: CTA/link hrefs (CRITICAL)
  - Placeholder copy in visible text: Lorem ipsum, TBD, Coming soon, etc. (CRITICAL)
  - Bloated <form> with > --max-form-fields required inputs (default: 5) (MODERATE)
  - Missing or empty <title> (MODERATE)
  - Missing or empty <meta name="description"> (MODERATE)
  - Missing alt text on hero/proof <img> tags (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

HTML_EXTENSIONS: Set[str] = {".html", ".htm"}
NON_INPUT_TYPES: Set[str] = {"hidden", "submit", "button", "reset", "image"}
HERO_TOKEN_RE = re.compile(r"\b(hero|banner|masthead|jumbotron|above[-_]?fold|intro|cta[-_]?section|landing[-_]?top)\b", re.IGNORECASE)
PROOF_TOKEN_RE = re.compile(r"\b(proof|demo|showcase|screenshot|preview|testimonial|trust|customer|case[-_]?stud|feature)\b", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(
    r"\b(lorem\s+ipsum|dolor\s+sit\s+amet|tbd|coming\s+soon|placeholder\s+text|insert\s+copy\s+here)\b",
    re.IGNORECASE,
)
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
VOID_TAGS: Set[str] = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    evidence: str
    suggestion: str


@dataclass
class FormRecord:
    line: int
    label: str
    total_fields: int = 0
    required_fields: int = 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only landing page conversion auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target .html file or directory containing landing page HTML files.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without returning a non-zero exit code on CRITICAL items.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--max-form-fields",
        type=int,
        default=5,
        help="Maximum required user-facing inputs allowed per <form> before flagging (default: 5).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def is_broken_href(href: str) -> bool:
    stripped = href.strip()
    if stripped == "" or stripped == "#":
        return True
    if stripped.lower().startswith("javascript:"):
        return True
    return False


def is_actionable_button(attr_map: Dict[str, str]) -> bool:
    if "disabled" in attr_map:
        return False
    aria_label = attr_map.get("aria-label", "").lower()
    if any(tok in aria_label for tok in ("close", "dismiss", "toggle menu", "open menu", "hamburger")):
        return False
    return True


class LandingHTMLParser(HTMLParser):
    def __init__(self, rel_path: str, max_form_fields: int, findings: List[Finding]) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.max_form_fields = max_form_fields
        self.findings = findings

        self.h1_lines: List[int] = []
        self.title_text: List[str] = []
        self.has_title_tag = False
        self.has_meta_description = False
        self.hero_cta_count = 0
        self.img_count = 0
        self.has_proof_section = False
        self.forms: List[FormRecord] = []

        self._in_title = False
        self._in_script_or_style = 0
        self._nav_depth = 0
        self._footer_depth = 0
        self._hero_depth = 0
        self._proof_depth = 0
        self._section_count = 0
        self._current_form: Optional[FormRecord] = None
        self._tag_stack: List[Tuple[str, bool, bool, bool, bool]] = []
        # tuple: (tag, entered_hero, entered_proof, entered_nav, entered_footer)
        self._pending_anchor: Optional[Tuple[int, str, bool]] = None
        self._pending_anchor_text: List[str] = []
        self._first_main_section_active = False
        self._main_depth = 0

    def _in_hero_scope(self) -> bool:
        if self._nav_depth > 0 or self._footer_depth > 0:
            return False
        if self._hero_depth > 0:
            return True
        # Treat first <section> inside <main>, or non-nav content before a 2nd <section>,
        # as above-the-fold scope when explicit hero classes are absent.
        if self._first_main_section_active:
            return True
        if self._section_count <= 1 and (self._main_depth > 0 or len(self.h1_lines) >= 1):
            return True
        return False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_low = tag.lower()
        line_no, _ = self.getpos()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            attr_map[k.lower()] = "" if v is None else v

        id_and_class = f"{attr_map.get('id', '')} {attr_map.get('class', '')}"
        role = attr_map.get("role", "").lower()

        if tag_low in ("script", "style", "noscript"):
            self._in_script_or_style += 1

        if tag_low == "title":
            self.has_title_tag = True
            self._in_title = True

        if tag_low == "meta" and attr_map.get("name", "").strip().lower() == "description":
            if attr_map.get("content", "").strip():
                self.has_meta_description = True

        entered_hero = False
        entered_proof = False
        entered_nav = False
        entered_footer = False

        if tag_low not in VOID_TAGS:
            if tag_low == "nav" or role == "navigation":
                self._nav_depth += 1
                entered_nav = True
            if tag_low == "footer" or role == "contentinfo":
                self._footer_depth += 1
                entered_footer = True
            if tag_low == "main":
                self._main_depth += 1
            if tag_low == "section":
                self._section_count += 1
                if self._section_count == 1 and self._nav_depth == 0 and self._footer_depth == 0:
                    self._first_main_section_active = True
                else:
                    self._first_main_section_active = False
            if HERO_TOKEN_RE.search(id_and_class):
                self._hero_depth += 1
                entered_hero = True
            if PROOF_TOKEN_RE.search(id_and_class):
                self._proof_depth += 1
                entered_proof = True
                self.has_proof_section = True
            self._tag_stack.append((tag_low, entered_hero, entered_proof, entered_nav, entered_footer))

        if tag_low == "h1":
            self.h1_lines.append(line_no)

        if tag_low == "form":
            form_label = attr_map.get("id") or attr_map.get("name") or attr_map.get("action") or f"form@{line_no}"
            self._current_form = FormRecord(line=line_no, label=form_label)
            self.forms.append(self._current_form)

        if self._current_form is not None:
            if tag_low == "input":
                inp_type = attr_map.get("type", "text").strip().lower()
                if inp_type not in NON_INPUT_TYPES:
                    self._current_form.total_fields += 1
                    if "required" in attr_map or attr_map.get("aria-required", "").lower() == "true":
                        self._current_form.required_fields += 1
            elif tag_low in ("select", "textarea"):
                self._current_form.total_fields += 1
                if "required" in attr_map or attr_map.get("aria-required", "").lower() == "true":
                    self._current_form.required_fields += 1

        if tag_low == "a":
            if "href" in attr_map:
                href = attr_map["href"]
                if is_broken_href(href):
                    self.findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="BROKEN_OR_PLACEHOLDER_CTA_HREF",
                            path=self.rel_path,
                            line=line_no,
                            message=f"Link/CTA uses empty or placeholder href ({href!r}).",
                            evidence=f'<a href="{href}">',
                            suggestion="Point the CTA to a real route, signup anchor (e.g., #waitlist), or action handler button.",
                        )
                    )
                elif self._in_hero_scope():
                    self.hero_cta_count += 1
            self._pending_anchor = (line_no, attr_map.get("href", ""), self._in_hero_scope())
            self._pending_anchor_text = []

        if tag_low == "button" and self._in_hero_scope() and is_actionable_button(attr_map):
            self.hero_cta_count += 1

        if tag_low == "img":
            self.img_count += 1
            is_decorative = (
                attr_map.get("aria-hidden", "").strip().lower() == "true"
                or role in ("presentation", "none")
            )
            has_alt_attr = "alt" in attr_map
            alt_text = attr_map.get("alt", "").strip()
            in_hero_or_proof = self._hero_depth > 0 or self._proof_depth > 0 or self._in_hero_scope()
            if not is_decorative and (not has_alt_attr or (in_hero_or_proof and alt_text == "")):
                scope_label = "hero/proof" if in_hero_or_proof else "page"
                self.findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HERO_IMG_MISSING_ALT",
                        path=self.rel_path,
                        line=line_no,
                        message=f"{scope_label.capitalize()} <img> is missing descriptive alt text.",
                        evidence=f"src={attr_map.get('src', '<inline>')!r}",
                        suggestion='Add meaningful alt text describing the product/proof visual, or mark purely decorative images with alt="" aria-hidden="true".',
                    )
                )

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text.append(data)
        if self._pending_anchor is not None:
            self._pending_anchor_text.append(data)
        if self._in_script_or_style > 0:
            return
        line_no, _ = self.getpos()
        for match in PLACEHOLDER_RE.finditer(data):
            snippet = match.group(0)
            self.findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PLACEHOLDER_COPY",
                    path=self.rel_path,
                    line=line_no,
                    message=f"Placeholder copy detected in visible page text: {snippet!r}.",
                    evidence=data.strip()[:80],
                    suggestion="Replace placeholder text with final product copy before publishing.",
                )
            )

    def handle_endtag(self, tag: str) -> None:
        tag_low = tag.lower()
        if tag_low in ("script", "style", "noscript") and self._in_script_or_style > 0:
            self._in_script_or_style -= 1
        if tag_low == "title":
            self._in_title = False
        if tag_low == "form":
            self._current_form = None
        if tag_low == "a":
            self._pending_anchor = None
            self._pending_anchor_text = []

        # Unwind matching tag from stack
        for idx in range(len(self._tag_stack) - 1, -1, -1):
            t_name, entered_hero, entered_proof, entered_nav, entered_footer = self._tag_stack[idx]
            if t_name == tag_low:
                for popped_name, eh, ep, en, ef in self._tag_stack[idx:]:
                    if popped_name == "main" and self._main_depth > 0:
                        self._main_depth -= 1
                    if popped_name == "section" and self._section_count == 1:
                        self._first_main_section_active = False
                    if eh and self._hero_depth > 0:
                        self._hero_depth -= 1
                    if ep and self._proof_depth > 0:
                        self._proof_depth -= 1
                    if en and self._nav_depth > 0:
                        self._nav_depth -= 1
                    if ef and self._footer_depth > 0:
                        self._footer_depth -= 1
                del self._tag_stack[idx:]
                break


def audit_html_page(
    rel_path: str,
    text: str,
    max_form_fields: int,
    findings: List[Finding],
) -> Dict[str, object]:
    parser = LandingHTMLParser(rel_path, max_form_fields, findings)
    parser.feed(text)
    parser.close()

    if len(parser.h1_lines) == 0:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_H1",
                path=rel_path,
                line=1,
                message="Landing page has no <h1> headline.",
                evidence="h1_count=0",
                suggestion="Add a single clear <h1> above the fold stating the product value proposition.",
            )
        )
    elif len(parser.h1_lines) > 1:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MULTIPLE_H1",
                path=rel_path,
                line=parser.h1_lines[1],
                message=f"Landing page has {len(parser.h1_lines)} <h1> elements (expected 1).",
                evidence=f"h1_lines={parser.h1_lines}",
                suggestion="Keep one primary <h1> for the hero headline and demote others (such as navbar logos) to <a>, <span>, or <h2>.",
            )
        )

    if parser.hero_cta_count == 0:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_HERO_CTA",
                path=rel_path,
                line=parser.h1_lines[0] if parser.h1_lines else 1,
                message="No actionable primary CTA link or button found in hero/above-the-fold scope.",
                evidence="hero_cta_count=0",
                suggestion="Add a clear primary CTA button or valid link directly inside the hero section.",
            )
        )

    for form in parser.forms:
        if form.required_fields > max_form_fields:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="BLOATED_FORM_FIELDS",
                    path=rel_path,
                    line=form.line,
                    message=(
                        f"Form '{form.label}' has {form.required_fields} required inputs "
                        f"(total={form.total_fields}, ceiling={max_form_fields})."
                    ),
                    evidence=f"required_fields={form.required_fields}",
                    suggestion="Trim lead/waitlist forms to <= 4 fields and collect optional details after signup.",
                )
            )

    title_str = "".join(parser.title_text).strip()
    has_title = parser.has_title_tag and bool(title_str)
    if not has_title:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_TITLE",
                path=rel_path,
                line=1,
                message="Page is missing a non-empty <title> element.",
                evidence="title_present=False",
                suggestion="Add a concise <title> pairing product name and primary benefit.",
            )
        )

    if not parser.has_meta_description:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_META_DESCRIPTION",
                path=rel_path,
                line=1,
                message='Page is missing a non-empty <meta name="description"> tag.',
                evidence="meta_description_present=False",
                suggestion='Add <meta name="description" content="..."> summarizing the offer concretely.',
            )
        )

    return {
        "path": rel_path,
        "h1_count": len(parser.h1_lines),
        "hero_cta_count": parser.hero_cta_count,
        "form_count": len(parser.forms),
        "img_count": parser.img_count,
        "has_title": has_title,
        "has_meta_description": parser.has_meta_description,
        "has_proof_section": parser.has_proof_section,
    }


def collect_html_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in HTML_EXTENSIONS else []

    ignored_dirs = DEFAULT_IGNORED_DIRS | extra_ignores
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.suffix.lower() in HTML_EXTENSIONS:
                files.append(fpath)
    return files


def audit_target(
    target: Path,
    max_form_fields: int,
    extra_ignores: Set[str],
    dry_run: bool,
) -> Dict[str, object]:
    files = collect_html_files(target, extra_ignores)
    base_dir = target.parent if target.is_file() else target
    findings: List[Finding] = []
    pages: List[Dict[str, object]] = []

    for fpath in files:
        rel_path = fpath.relative_to(base_dir).as_posix()
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pages.append(audit_html_page(rel_path, text, max_form_fields, findings))

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.path, item.line, item.code))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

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
        "max_form_fields": max_form_fields,
        "summary": {
            "pages_scanned": len(pages),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "pages": pages,
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Landing Conversion Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Max required form fields: {report['max_form_fields']} | "
            f"Pages: {summary['pages_scanned']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | {item['path']}:{item['line']} | {item['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_form_fields < 1:
        sys.stderr.write("error: --max-form-fields must be >= 1\n")
        return 2

    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_target(
        target=target,
        max_form_fields=args.max_form_fields,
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
