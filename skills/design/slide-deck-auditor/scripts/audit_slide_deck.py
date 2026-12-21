#!/usr/bin/env python3
"""Deterministic, offline, read-only slide deck auditor.

Python 3.10+ stdlib only. Zero external dependencies (no python-pptx required).
Never modifies, creates, or deletes files.

Supported formats:
  - PowerPoint (.pptx) parsed via zipfile + xml.etree.ElementTree
  - Marp / Markdown (.md, .markdown) split on standalone '---' lines
  - Reveal / HTML (.html, .htm) parsed via html.parser

Checks:
  - Placeholder text ('Click to add', 'Lorem ipsum', 'TBD', 'TODO') (CRITICAL)
  - Wall-of-text density: > --critical-words (default 150) (CRITICAL),
    > --max-words (default 80) (MODERATE)
  - Tiny font sizes: < --min-font-pt * 100 in OOXML a:rPr/@sz or
    < --min-font-pt px/pt in HTML/Markdown inline styles (MODERATE)
  - Missing slide title (MODERATE)
  - Bloated bullet count > --max-bullets (default 6) (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing target, or unsupported single file type
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple
from xml.etree import ElementTree as ET

SUPPORTED_EXTENSIONS: Set[str] = {".pptx", ".md", ".markdown", ".html", ".htm"}
DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
META_PLACEHOLDER_TYPES: Set[str] = {"ftr", "dt", "sldNum", "hdr"}
TITLE_PLACEHOLDER_TYPES: Set[str] = {"title", "ctrTitle"}
BODY_PLACEHOLDER_TYPES: Set[str] = {"", "body", "obj"}

PLACEHOLDER_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Click to add", re.compile(r"(?i)\bclick to add\b")),
    ("Lorem ipsum", re.compile(r"(?i)\blorem ipsum\b")),
    ("TBD", re.compile(r"(?i)\btbd\b")),
    ("TODO", re.compile(r"(?i)\btodo\b")),
)

FONT_SIZE_RE = re.compile(r"(?i)font-size\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*(px|pt)\b")
SLIDE_XML_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
MD_HEADING_RE = re.compile(r"^\s*#{1,3}\s+\S")
MD_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'/-]*")

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    deck: str
    slide: int
    message: str
    suggestion: str


@dataclass
class SlideMetrics:
    deck: str
    slide: int
    has_title: bool
    word_count: int
    bullet_count: int
    min_font_size: Optional[float] = None
    font_unit: Optional[str] = None


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only offline slide deck auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to a slide deck file (.pptx, .md, .html) or directory.",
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
        "--max-words",
        type=int,
        default=80,
        help="Word count per slide above which MODERATE WALL_OF_TEXT is raised (default: 80).",
    )
    parser.add_argument(
        "--critical-words",
        type=int,
        default=150,
        help="Word count per slide above which CRITICAL WALL_OF_TEXT is raised (default: 150).",
    )
    parser.add_argument(
        "--max-bullets",
        type=int,
        default=6,
        help="Bullet count per slide above which MODERATE TOO_MANY_BULLETS is raised (default: 6).",
    )
    parser.add_argument(
        "--min-font-pt",
        type=int,
        default=14,
        help="Minimum readable font size in pt (PPTX) or px/pt (HTML/MD) (default: 14).",
    )
    return parser.parse_args(argv)


def local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def evaluate_slide_rules(
    deck_label: str,
    slide_num: int,
    has_title: bool,
    visible_text: str,
    bullet_count: int,
    small_fonts: List[Tuple[float, str]],
    max_words: int,
    critical_words: int,
    max_bullets: int,
    min_font_pt: int,
    findings: List[Finding],
) -> SlideMetrics:
    words = count_words(visible_text)

    if not has_title:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_SLIDE_TITLE",
                deck=deck_label,
                slide=slide_num,
                message=f"Slide {slide_num} has no explicit title heading.",
                suggestion="Add a concise takeaway or topic title so skimmers can anchor the slide.",
            )
        )

    for label, pattern in PLACEHOLDER_PATTERNS:
        if pattern.search(visible_text):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PLACEHOLDER_TEXT",
                    deck=deck_label,
                    slide=slide_num,
                    message=f"Slide {slide_num} contains unfinished placeholder text matching '{label}'.",
                    suggestion="Replace placeholder copy with final slide content or remove the draft slide.",
                )
            )

    if words > critical_words:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="WALL_OF_TEXT",
                deck=deck_label,
                slide=slide_num,
                message=(
                    f"Slide {slide_num} has {words} words, exceeding the critical "
                    f"ceiling of {critical_words} words."
                ),
                suggestion="Split this slide into two or more focused slides and move narrative prose to speaker notes.",
            )
        )
    elif words > max_words:
        findings.append(
            Finding(
                severity="MODERATE",
                code="WALL_OF_TEXT",
                deck=deck_label,
                slide=slide_num,
                message=(
                    f"Slide {slide_num} has {words} words, exceeding the recommended "
                    f"budget of {max_words} words."
                ),
                suggestion="Tighten phrasing or offload supporting details into speaker notes.",
            )
        )

    if bullet_count > max_bullets:
        findings.append(
            Finding(
                severity="MODERATE",
                code="TOO_MANY_BULLETS",
                deck=deck_label,
                slide=slide_num,
                message=(
                    f"Slide {slide_num} has {bullet_count} bullet points, exceeding "
                    f"the limit of {max_bullets}."
                ),
                suggestion="Group related bullets or split the list across consecutive slides.",
            )
        )

    min_font_val: Optional[float] = None
    min_font_unit: Optional[str] = None
    if small_fonts:
        smallest, unit = min(small_fonts, key=lambda pair: pair[0])
        min_font_val = smallest
        min_font_unit = unit
        findings.append(
            Finding(
                severity="MODERATE",
                code="TINY_FONT_SIZE",
                deck=deck_label,
                slide=slide_num,
                message=(
                    f"Slide {slide_num} uses {smallest:g}{unit} text "
                    f"({len(small_fonts)} occurrence(s)), below the {min_font_pt}{unit} floor."
                ),
                suggestion=f"Increase body font size to at least {min_font_pt}{unit} for back-row legibility.",
            )
        )

    return SlideMetrics(
        deck=deck_label,
        slide=slide_num,
        has_title=has_title,
        word_count=words,
        bullet_count=bullet_count,
        min_font_size=min_font_val,
        font_unit=min_font_unit,
    )


def get_placeholder_type(shape_elem: ET.Element) -> Tuple[bool, str]:
    """Return (has_placeholder_element, placeholder_type_string)."""
    nv_sp_pr = shape_elem.find(f"{{{NS_P}}}nvSpPr")
    if nv_sp_pr is None:
        return False, ""
    nv_pr = nv_sp_pr.find(f"{{{NS_P}}}nvPr")
    if nv_pr is None:
        return False, ""
    ph = nv_pr.find(f"{{{NS_P}}}ph")
    if ph is None:
        return False, ""
    return True, ph.attrib.get("type", "")


def audit_pptx_file(
    deck_path: Path,
    deck_label: str,
    max_words: int,
    critical_words: int,
    max_bullets: int,
    min_font_pt: int,
    findings: List[Finding],
    metrics: List[SlideMetrics],
) -> int:
    min_sz_hundredths = min_font_pt * 100
    try:
        zf = zipfile.ZipFile(deck_path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_DECK_ARCHIVE",
                deck=deck_label,
                slide=0,
                message=f"Could not open .pptx ZIP archive: {exc}",
                suggestion="Confirm the file is a valid uncompressed/standard .pptx archive and not corrupted.",
            )
        )
        return 0

    slides_processed = 0
    with zf:
        slide_entries: List[Tuple[int, str]] = []
        for name in zf.namelist():
            match = SLIDE_XML_RE.match(name)
            if match:
                slide_entries.append((int(match.group(1)), name))
        slide_entries.sort(key=lambda pair: pair[0])

        for slide_num, entry_name in slide_entries:
            slides_processed += 1
            try:
                raw_xml = zf.read(entry_name)
                root = ET.fromstring(raw_xml)
            except (ET.ParseError, KeyError, OSError) as exc:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_SLIDE_XML",
                        deck=deck_label,
                        slide=slide_num,
                        message=f"Failed to parse XML in {entry_name}: {exc}",
                        suggestion="Repair or re-export the corrupted slide before presenting.",
                    )
                )
                continue

            has_title = False
            visible_chunks: List[str] = []
            bullet_count = 0
            small_fonts: List[Tuple[float, str]] = []

            for elem in root.iter():
                if local_tag(elem.tag) != "sp":
                    continue
                has_ph, ph_type = get_placeholder_type(elem)
                if ph_type in META_PLACEHOLDER_TYPES:
                    continue

                tx_body = elem.find(f"{{{NS_P}}}txBody")
                if tx_body is None:
                    tx_body = elem.find(f"{{{NS_A}}}txBody")
                if tx_body is None:
                    continue

                shape_texts: List[str] = []
                for p_elem in tx_body.findall(f"{{{NS_A}}}p"):
                    p_texts = [t.text for t in p_elem.iter(f"{{{NS_A}}}t") if t.text]
                    p_joined = "".join(p_texts).strip()
                    if not p_joined:
                        continue
                    shape_texts.append(p_joined)

                    p_pr = p_elem.find(f"{{{NS_A}}}pPr")
                    has_explicit_bullet = False
                    has_bu_none = False
                    if p_pr is not None:
                        if p_pr.find(f"{{{NS_A}}}buChar") is not None or p_pr.find(f"{{{NS_A}}}buAutoNum") is not None:
                            has_explicit_bullet = True
                        if p_pr.find(f"{{{NS_A}}}buNone") is not None:
                            has_bu_none = True

                    if ph_type not in TITLE_PLACEHOLDER_TYPES and ph_type != "subTitle":
                        if has_explicit_bullet or (has_ph and ph_type in BODY_PLACEHOLDER_TYPES and not has_bu_none):
                            bullet_count += 1

                    # Check font size on non-empty runs and default paragraph properties
                    for r_elem in p_elem.findall(f"{{{NS_A}}}r"):
                        r_text = "".join(t.text for t in r_elem.iter(f"{{{NS_A}}}t") if t.text).strip()
                        if not r_text:
                            continue
                        r_pr = r_elem.find(f"{{{NS_A}}}rPr")
                        if r_pr is not None and "sz" in r_pr.attrib:
                            try:
                                sz_val = int(r_pr.attrib["sz"])
                            except ValueError:
                                continue
                            if sz_val < min_sz_hundredths:
                                small_fonts.append((sz_val / 100.0, "pt"))

                    if p_pr is not None:
                        def_rpr = p_pr.find(f"{{{NS_A}}}defRPr")
                        if def_rpr is not None and "sz" in def_rpr.attrib:
                            try:
                                sz_val = int(def_rpr.attrib["sz"])
                            except ValueError:
                                continue
                            if sz_val < min_sz_hundredths:
                                small_fonts.append((sz_val / 100.0, "pt"))

                if shape_texts:
                    joined_shape = "\n".join(shape_texts)
                    visible_chunks.append(joined_shape)
                    if ph_type in TITLE_PLACEHOLDER_TYPES:
                        has_title = True

            # Capture text inside tables (<a:tbl>) as well
            for tbl in root.iter(f"{{{NS_A}}}tbl"):
                for r_elem in tbl.iter(f"{{{NS_A}}}r"):
                    r_text = "".join(t.text for t in r_elem.iter(f"{{{NS_A}}}t") if t.text).strip()
                    if not r_text:
                        continue
                    visible_chunks.append(r_text)
                    r_pr = r_elem.find(f"{{{NS_A}}}rPr")
                    if r_pr is not None and "sz" in r_pr.attrib:
                        try:
                            sz_val = int(r_pr.attrib["sz"])
                        except ValueError:
                            continue
                        if sz_val < min_sz_hundredths:
                            small_fonts.append((sz_val / 100.0, "pt"))

            visible_text = "\n".join(visible_chunks)
            metrics.append(
                evaluate_slide_rules(
                    deck_label=deck_label,
                    slide_num=slide_num,
                    has_title=has_title,
                    visible_text=visible_text,
                    bullet_count=bullet_count,
                    small_fonts=small_fonts,
                    max_words=max_words,
                    critical_words=critical_words,
                    max_bullets=max_bullets,
                    min_font_pt=min_font_pt,
                    findings=findings,
                )
            )
    return slides_processed


def strip_leading_frontmatter(text: str) -> str:
    if text.startswith("---\n") or text.startswith("---\r\n"):
        lines = text.splitlines()
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return "\n".join(lines[idx + 1 :])
    return text


def split_markdown_slides(text: str) -> List[str]:
    stripped = strip_leading_frontmatter(text)
    slides: List[str] = []
    current: List[str] = []
    in_fence = False
    for line in stripped.splitlines():
        s = line.strip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            current.append(line)
            continue
        if not in_fence and s == "---":
            slides.append("\n".join(current))
            current = []
            continue
        current.append(line)
    if current or not slides:
        slides.append("\n".join(current))
    # Drop completely empty trailing chunk created by trailing '---'
    if len(slides) > 1 and not slides[-1].strip():
        slides.pop()
    return slides


def audit_markdown_file(
    deck_path: Path,
    deck_label: str,
    max_words: int,
    critical_words: int,
    max_bullets: int,
    min_font_pt: int,
    findings: List[Finding],
    metrics: List[SlideMetrics],
) -> int:
    try:
        raw = deck_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_DECK_ARCHIVE",
                deck=deck_label,
                slide=0,
                message=f"Could not read Markdown deck: {exc}",
                suggestion="Confirm file permissions and encoding before auditing.",
            )
        )
        return 0

    slides = split_markdown_slides(raw)
    for idx, slide_raw in enumerate(slides, start=1):
        no_comments = HTML_COMMENT_RE.sub("", slide_raw)
        has_title = False
        bullet_count = 0
        visible_lines: List[str] = []
        small_fonts: List[Tuple[float, str]] = []

        for match in FONT_SIZE_RE.finditer(no_comments):
            val = float(match.group(1))
            unit = match.group(2).lower()
            if val < min_font_pt:
                small_fonts.append((val, unit))

        for line in no_comments.splitlines():
            if MD_HEADING_RE.match(line):
                has_title = True
            if MD_BULLET_RE.match(line):
                bullet_count += 1
            plain_line = re.sub(r"<[^>]+>", " ", line)
            plain_line = re.sub(r"^\s*#{1,6}\s+", "", plain_line)
            if plain_line.strip():
                visible_lines.append(plain_line)

        metrics.append(
            evaluate_slide_rules(
                deck_label=deck_label,
                slide_num=idx,
                has_title=has_title,
                visible_text="\n".join(visible_lines),
                bullet_count=bullet_count,
                small_fonts=small_fonts,
                max_words=max_words,
                critical_words=critical_words,
                max_bullets=max_bullets,
                min_font_pt=min_font_pt,
                findings=findings,
            )
        )
    return len(slides)


class _SlideHTMLParser(HTMLParser):
    """Extract leaf <section> slides, headings, bullets, visible text, and font sizes."""

    def __init__(self, min_font_pt: int) -> None:
        super().__init__(convert_charrefs=True)
        self.min_font_pt = min_font_pt
        self.slides: List[Dict[str, object]] = []
        self._section_stack: List[Dict[str, object]] = []
        self._skip_depth = 0
        self._in_style = False
        self._style_chunks: List[str] = []
        self._global_text: List[str] = []
        self._global_has_title = False
        self._global_bullets = 0
        self._global_small_fonts: List[Tuple[float, str]] = []

    def _record_small_fonts(self, css_text: str) -> None:
        for match in FONT_SIZE_RE.finditer(css_text):
            val = float(match.group(1))
            unit = match.group(2).lower()
            if val < self.min_font_pt:
                if self._section_stack:
                    self._section_stack[-1]["small_fonts"].append((val, unit))
                else:
                    self._global_small_fonts.append((val, unit))

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        low = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if low in ("script", "noscript"):
            self._skip_depth += 1
            return
        if low == "style":
            self._in_style = True
            self._style_chunks = []
            return
        if low == "aside" and "notes" in attr_map.get("class", "").lower():
            self._skip_depth += 1
            return

        if low == "section":
            if self._section_stack:
                self._section_stack[-1]["has_child_section"] = True
            self._section_stack.append(
                {
                    "has_child_section": False,
                    "has_title": False,
                    "bullets": 0,
                    "text": [],
                    "small_fonts": [],
                }
            )

        if self._skip_depth == 0:
            style_attr = attr_map.get("style", "")
            if style_attr:
                self._record_small_fonts(style_attr)

            if low in ("h1", "h2", "h3"):
                if self._section_stack:
                    self._section_stack[-1]["has_title"] = True
                else:
                    self._global_has_title = True
            elif low == "li":
                if self._section_stack:
                    self._section_stack[-1]["bullets"] = int(self._section_stack[-1]["bullets"]) + 1
                else:
                    self._global_bullets += 1

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in ("script", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if low == "aside" and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if low == "style":
            self._in_style = False
            css = "".join(self._style_chunks)
            self._style_chunks = []
            self._record_small_fonts(css)
            return
        if low == "section" and self._section_stack:
            sec = self._section_stack.pop()
            if not sec["has_child_section"]:
                self.slides.append(sec)

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_chunks.append(data)
            return
        if self._skip_depth > 0:
            return
        stripped = data.strip()
        if not stripped:
            return
        if self._section_stack:
            self._section_stack[-1]["text"].append(stripped)
        else:
            self._global_text.append(stripped)


def audit_html_file(
    deck_path: Path,
    deck_label: str,
    max_words: int,
    critical_words: int,
    max_bullets: int,
    min_font_pt: int,
    findings: List[Finding],
    metrics: List[SlideMetrics],
) -> int:
    try:
        raw = deck_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_DECK_ARCHIVE",
                deck=deck_label,
                slide=0,
                message=f"Could not read HTML deck: {exc}",
                suggestion="Confirm file permissions and encoding before auditing.",
            )
        )
        return 0

    parser = _SlideHTMLParser(min_font_pt=min_font_pt)
    parser.feed(raw)
    parser.close()

    slide_dicts = parser.slides
    if not slide_dicts:
        slide_dicts = [
            {
                "has_title": parser._global_has_title,
                "bullets": parser._global_bullets,
                "text": parser._global_text,
                "small_fonts": parser._global_small_fonts,
            }
        ]
    elif parser._global_small_fonts:
        # Global <style> rules below min_font_pt affect the deck; attach to slide 1
        slide_dicts[0]["small_fonts"].extend(parser._global_small_fonts)

    for idx, slide in enumerate(slide_dicts, start=1):
        visible_text = " ".join(slide["text"])
        metrics.append(
            evaluate_slide_rules(
                deck_label=deck_label,
                slide_num=idx,
                has_title=bool(slide["has_title"]),
                visible_text=visible_text,
                bullet_count=int(slide["bullets"]),
                small_fonts=list(slide["small_fonts"]),
                max_words=max_words,
                critical_words=critical_words,
                max_bullets=max_bullets,
                min_font_pt=min_font_pt,
                findings=findings,
            )
        )
    return len(slide_dicts)


def discover_decks(target: Path) -> Tuple[List[Path], Path]:
    if target.is_file():
        return [target], target.parent
    decks: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in DEFAULT_IGNORED_DIRS)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS and not fpath.is_symlink():
                decks.append(fpath)
    return decks, target


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Slide Deck Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Decks: {summary['decks_scanned']} | Slides: {summary['slides_scanned']}"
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
            slide_ref = f"#{item['slide']}" if item["slide"] else ""
            lines.append(
                f"{item['severity']} | {item['code']} | {item['deck']}{slide_ref} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_words < 1 or args.critical_words < args.max_words:
        sys.stderr.write("error: require 1 <= --max-words <= --critical-words\n")
        return 2
    if args.max_bullets < 1 or args.min_font_pt < 1:
        sys.stderr.write("error: --max-bullets and --min-font-pt must be >= 1\n")
        return 2

    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2
    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        sys.stderr.write(
            f"error: unsupported deck format '{target.suffix}'; expected one of "
            f"{sorted(SUPPORTED_EXTENSIONS)}\n"
        )
        return 2

    decks, base_dir = discover_decks(target)
    findings: List[Finding] = []
    metrics: List[SlideMetrics] = []
    total_slides = 0

    for deck_path in decks:
        deck_label = (
            deck_path.name
            if target.is_file()
            else deck_path.relative_to(base_dir).as_posix()
        )
        ext = deck_path.suffix.lower()
        if ext == ".pptx":
            total_slides += audit_pptx_file(
                deck_path, deck_label, args.max_words, args.critical_words,
                args.max_bullets, args.min_font_pt, findings, metrics,
            )
        elif ext in (".md", ".markdown"):
            total_slides += audit_markdown_file(
                deck_path, deck_label, args.max_words, args.critical_words,
                args.max_bullets, args.min_font_pt, findings, metrics,
            )
        elif ext in (".html", ".htm"):
            total_slides += audit_html_file(
                deck_path, deck_label, args.max_words, args.critical_words,
                args.max_bullets, args.min_font_pt, findings, metrics,
            )

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.deck, item.slide, item.code))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (args.dry_run or counts["CRITICAL"] == 0) else 1
    report: Dict[str, object] = {
        "status": status,
        "dry_run": args.dry_run,
        "target": target.as_posix(),
        "thresholds": {
            "max_words": args.max_words,
            "critical_words": args.critical_words,
            "max_bullets": args.max_bullets,
            "min_font_pt": args.min_font_pt,
        },
        "summary": {
            "decks_scanned": len(decks),
            "slides_scanned": total_slides,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "slides": [asdict(m) for m in metrics],
        "findings": [asdict(f) for f in findings],
        "exit_code": exit_code,
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
