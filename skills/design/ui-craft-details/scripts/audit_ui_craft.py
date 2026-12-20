#!/usr/bin/env python3
"""Deterministic static auditor for component-level UI craft details.

Checks HTML and CSS files inside a target directory (offline, read-only,
Python 3.10+ stdlib only):
  - :focus-visible rule present when outline: none / outline: 0 is used (CRITICAL)
  - :active press state present for buttons (MODERATE)
  - @font-face local .woff2 integrity (> 1000 bytes on disk) (CRITICAL)
  - Zero external font/icon CDNs (fonts.googleapis.com, fonts.gstatic.com,
    cdnjs, unpkg, jsdelivr) (CRITICAL)
  - Competing solid primary CTA buttons in <header> + .hero (> 2) (MODERATE)
  - Mixed decorative Unicode glyphs inside button/icon/glyph elements alongside
    inline <svg> (MODERATE)
  - Segmented/tab active-state visual separation and non-opacity-only cue
    check (`segmented_active_signal`) when segmented controls exist (MODERATE)

Exit codes:
  0 = --dry-run OR zero CRITICAL findings
  1 = one or more CRITICAL findings
  2 = invalid arguments or missing target directory
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

DECORATIVE_UNICODE_GLYPHS = (
    "\u2726",  # ✦
    "\u2605",  # ★
    "\u2665",  # ♥
    "\u2699",  # ⚙
    "\u26a1",  # ⚡
    "\U0001f50d",  # 🔍
)
GLYPH_PATTERN = re.compile("[" + "".join(re.escape(ch) for ch in DECORATIVE_UNICODE_GLYPHS) + "]")

EXTERNAL_CDN_PATTERN = re.compile(
    r"(?:fonts\.googleapis\.com|fonts\.gstatic\.com|cdnjs|unpkg|jsdelivr)",
    re.IGNORECASE,
)

CSS_COMMENT_PATTERN = re.compile(r"/\*.*?\*/", re.DOTALL)
HTML_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
FONT_FACE_PATTERN = re.compile(r"@font-face\s*\{([^}]*)\}", re.IGNORECASE | re.DOTALL)
URL_PATTERN = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)", re.IGNORECASE)
OUTLINE_NONE_PATTERN = re.compile(r"\boutline\s*:\s*(?:none|0(?:px|rem|em)?)\b", re.IGNORECASE)
FOCUS_VISIBLE_BLOCK_PATTERN = re.compile(r"[^{}]*:focus-visible[^{]*\{([^}]*)\}", re.IGNORECASE | re.DOTALL)
ACTIVE_PSEUDO_PATTERN = re.compile(r":active\b", re.IGNORECASE)
BOX_SHADOW_PATTERN = re.compile(r"\bbox-shadow\s*:\s*(?!none\b)[^;]+", re.IGNORECASE)
MIN_WOFF2_BYTES = 1000
PRIMARY_CTA_CLASSES = {"btn-primary", "nav-btn-accent"}
ICON_SLOT_CLASS_TOKENS = ("icon", "glyph")
SEGMENTED_CLASS_TOKENS = {"segmented", "browse-mode-switch", "seg-btn"}

CSS_RULE_BLOCK_PATTERN = re.compile(r"([^{};]+)\{([^{}]*)\}", re.DOTALL)
SEGMENTED_ACTIVE_SELECTOR_PATTERN = re.compile(
    r"(?:"
    r"\.segmented\s+(?:\.seg-btn\.active|\[aria-selected\s*=\s*['\"]?true['\"]?\])"
    r"|\.browse-mode-switch\s+(?:\.seg-btn\.active|\[aria-selected\s*=\s*['\"]?true['\"]?\])"
    r"|\.seg-btn\.active"
    r"|\[role\s*=\s*['\"]?tab['\"]?\]\s*\[aria-selected\s*=\s*['\"]?true['\"]?\]"
    r")(?:::?(?:after|before))?$",
    re.IGNORECASE,
)
CSS_DECL_PATTERN = re.compile(r"([a-z-]+)\s*:\s*([^;]+)", re.IGNORECASE)
ZERO_OR_NONE_VALUES = {"none", "0", "0px", "0rem", "0em", "transparent", "initial", "unset"}


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    line: int
    message: str


class CraftHTMLParser(HTMLParser):
    """Track inline <style>, inline <svg>, primary CTA buttons in header/.hero, and Unicode icon glyphs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[Tuple[str, Set[str]]] = []
        self.inline_styles: List[Tuple[int, str]] = []
        self._in_style = False
        self._style_start_line = 1
        self._style_buf: List[str] = []
        self.has_inline_svg = False
        self.primary_ctas_in_top_zones: List[Tuple[int, str, str]] = []
        self.unicode_icon_hits: List[Tuple[int, str, str]] = []
        self.segmented_first_line: Optional[int] = None

    def _in_top_zone(self) -> bool:
        for tag, classes in self.stack:
            if tag == "header" or "hero" in classes:
                return True
        return False

    def _current_icon_or_button_ancestor(self) -> Optional[Tuple[str, Set[str]]]:
        for tag, classes in reversed(self.stack):
            if tag == "button":
                return (tag, classes)
            for cls in classes:
                if any(tok in cls for tok in ICON_SLOT_CLASS_TOKENS):
                    return (tag, classes)
        return None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_low = tag.lower()
        attr_map: Dict[str, str] = {}
        for k, v in attrs:
            if k:
                attr_map[k.lower()] = v or ""
        class_raw = attr_map.get("class", "")
        classes = {c.strip() for c in class_raw.split() if c.strip()}
        line, _ = self.getpos()

        if tag_low == "svg":
            self.has_inline_svg = True

        role_val = attr_map.get("role", "").strip().lower()
        if self.segmented_first_line is None and (
            classes.intersection(SEGMENTED_CLASS_TOKENS)
            or role_val == "tablist"
            or (role_val == "tab" and "aria-selected" in attr_map)
        ):
            self.segmented_first_line = line

        if tag_low == "style":
            self._in_style = True
            self._style_start_line = line
            self._style_buf = []

        self.stack.append((tag_low, classes))

        matched_primary = sorted(classes.intersection(PRIMARY_CTA_CLASSES))
        if matched_primary and self._in_top_zone():
            cls_label = " ".join(matched_primary)
            self.primary_ctas_in_top_zones.append((line, tag_low, cls_label))

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag_low = tag.lower()
        if tag_low == "style" and self._in_style:
            self._in_style = False
            self.inline_styles.append((self._style_start_line, "".join(self._style_buf)))
            self._style_buf = []

        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx][0] == tag_low:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_buf.append(data)
            return
        if not data:
            return
        hits = GLYPH_PATTERN.findall(data)
        if not hits:
            return
        ancestor = self._current_icon_or_button_ancestor()
        if ancestor is None:
            return
        line, _ = self.getpos()
        tag_name, classes = ancestor
        cls_text = "." + ".".join(sorted(classes)) if classes else ""
        unique_hits = "".join(dict.fromkeys(hits))
        label = tag_name + cls_text
        self.unicode_icon_hits.append((line, label, unique_hits))


def rel_posix(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def strip_css_comments(text: str) -> str:
    return CSS_COMMENT_PATTERN.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def strip_html_comments(text: str) -> str:
    return HTML_COMMENT_PATTERN.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def line_number_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def discover_files(target_dir: Path) -> Tuple[List[Path], List[Path]]:
    html_files: List[Path] = []
    css_files: List[Path] = []
    for item in sorted(target_dir.rglob("*")):
        if not item.is_file():
            continue
        suffix = item.suffix.lower()
        if suffix in (".html", ".htm"):
            html_files.append(item)
        elif suffix == ".css":
            css_files.append(item)
    return html_files, css_files


def check_external_cdns(text: str, rel_file: str, base_line: int, findings: List[Finding]) -> None:
    for match in EXTERNAL_CDN_PATTERN.finditer(text):
        ln = base_line + text.count("\n", 0, match.start())
        token = match.group(0)
        findings.append(
            Finding(
                rule="external-font-icon-cdn",
                severity="CRITICAL",
                file=rel_file,
                line=ln,
                message=f"External font/icon CDN reference detected: {token}",
            )
        )


def check_font_faces(
    css_text: str,
    source_path: Path,
    rel_file: str,
    base_line: int,
    findings: List[Finding],
) -> None:
    for block in FONT_FACE_PATTERN.finditer(css_text):
        body = block.group(1)
        block_line = base_line + css_text.count("\n", 0, block.start())
        for url_match in URL_PATTERN.finditer(body):
            raw_url = url_match.group(2).strip()
            low_url = raw_url.lower()
            if low_url.startswith(("data:", "http://", "https://", "//")):
                continue
            clean_url = raw_url.split("#", 1)[0].split("?", 1)[0]
            if not clean_url.lower().endswith(".woff2"):
                continue
            font_path = (source_path.parent / clean_url).resolve()
            if not font_path.is_file():
                findings.append(
                    Finding(
                        rule="woff2-integrity",
                        severity="CRITICAL",
                        file=rel_file,
                        line=block_line,
                        message=f"Referenced local .woff2 font file is missing: {raw_url}",
                    )
                )
                continue
            size = font_path.stat().st_size
            if size <= MIN_WOFF2_BYTES:
                findings.append(
                    Finding(
                        rule="woff2-integrity",
                        severity="CRITICAL",
                        file=rel_file,
                        line=block_line,
                        message=f"Referenced local .woff2 font looks like an empty/stub file ({size} bytes <= {MIN_WOFF2_BYTES}): {raw_url}",
                    )
                )


def _normalize_selector(sel: str) -> str:
    return re.sub(r"\s+", " ", sel.strip())


def _is_non_empty_visual_value(value: str) -> bool:
    low = value.strip().lower()
    if not low or low in ZERO_OR_NONE_VALUES:
        return False
    return True


def _is_visible_border_value(value: str) -> bool:
    low = value.strip().lower()
    if not low or low in ZERO_OR_NONE_VALUES:
        return False
    # Ignore fully transparent borders such as "1px solid transparent"
    if re.search(r"\btransparent\b", low):
        return False
    return True


def check_segmented_active_signal(
    all_css_chunks: List[Tuple[str, int, str]],
    segmented_html_anchor: Optional[Tuple[str, int]],
    findings: List[Finding],
) -> None:
    if segmented_html_anchor is None:
        return

    has_active_visual_sep = False
    opacity_only_hits: List[Tuple[str, int, str]] = []

    for rel_file, base_line, chunk in all_css_chunks:
        for block in CSS_RULE_BLOCK_PATTERN.finditer(chunk):
            raw_selectors = block.group(1)
            body = block.group(2)
            # Skip @-rule headers such as @media / @keyframes
            if "@" in raw_selectors:
                continue

            matched_selectors: List[str] = []
            for part in raw_selectors.split(","):
                norm = _normalize_selector(part)
                if SEGMENTED_ACTIVE_SELECTOR_PATTERN.search(norm):
                    matched_selectors.append(norm)
            if not matched_selectors:
                continue

            has_surface_border_shadow = False
            has_color = False
            has_opacity = False
            for decl in CSS_DECL_PATTERN.finditer(body):
                prop = decl.group(1).strip().lower()
                val = decl.group(2).strip()
                if prop in ("background", "background-color", "background-image") and _is_non_empty_visual_value(val):
                    has_surface_border_shadow = True
                elif prop in (
                    "border",
                    "border-color",
                    "border-top",
                    "border-right",
                    "border-bottom",
                    "border-left",
                    "border-top-color",
                    "border-right-color",
                    "border-bottom-color",
                    "border-left-color",
                ) and _is_visible_border_value(val):
                    has_surface_border_shadow = True
                elif prop == "box-shadow" and _is_non_empty_visual_value(val):
                    has_surface_border_shadow = True
                elif prop == "color" and _is_non_empty_visual_value(val):
                    has_color = True
                elif prop == "opacity" and val:
                    has_opacity = True

            if has_surface_border_shadow:
                has_active_visual_sep = True
            elif has_opacity and not has_color:
                ln = base_line + chunk.count("\n", 0, block.start())
                opacity_only_hits.append((rel_file, ln, matched_selectors[0]))

    for rel_file, ln, sel in opacity_only_hits:
        findings.append(
            Finding(
                rule="segmented_active_signal",
                severity="MODERATE",
                file=rel_file,
                line=ln,
                message=f"Active segment rule '{sel}' relies solely on opacity without a surface, border, box-shadow, or color cue.",
            )
        )

    if not has_active_visual_sep:
        html_file, html_line = segmented_html_anchor
        findings.append(
            Finding(
                rule="segmented_active_signal",
                severity="MODERATE",
                file=html_file,
                line=html_line,
                message="Segmented control/tab switcher found in HTML without explicit active-state visual separation (background, border-color, box-shadow, or ::after indicator).",
            )
        )


def run_audit(target_dir: Path) -> Tuple[List[Finding], Dict[str, int]]:
    html_files, css_files = discover_files(target_dir)
    findings: List[Finding] = []

    all_css_chunks: List[Tuple[str, int, str]] = []
    segmented_html_anchor: Optional[Tuple[str, int]] = None

    for css_path in css_files:
        rel_file = rel_posix(css_path, target_dir)
        try:
            raw_css = css_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append(Finding("io-error", "CRITICAL", rel_file, 1, f"Unable to read stylesheet: {exc}"))
            continue
        clean_css = strip_css_comments(raw_css)
        all_css_chunks.append((rel_file, 1, clean_css))
        check_external_cdns(clean_css, rel_file, 1, findings)
        check_font_faces(clean_css, css_path, rel_file, 1, findings)

    for html_path in html_files:
        rel_file = rel_posix(html_path, target_dir)
        try:
            raw_html = html_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append(Finding("io-error", "CRITICAL", rel_file, 1, f"Unable to read HTML file: {exc}"))
            continue
        clean_html = strip_html_comments(raw_html)
        check_external_cdns(clean_html, rel_file, 1, findings)

        parser = CraftHTMLParser()
        parser.feed(clean_html)

        for start_line, style_text in parser.inline_styles:
            clean_style = strip_css_comments(style_text)
            all_css_chunks.append((rel_file, start_line, clean_style))
            check_font_faces(clean_style, html_path, rel_file, start_line, findings)

        if segmented_html_anchor is None and parser.segmented_first_line is not None:
            segmented_html_anchor = (rel_file, parser.segmented_first_line)

        cta_count = len(parser.primary_ctas_in_top_zones)
        if cta_count > 2:
            first_line = parser.primary_ctas_in_top_zones[0][0]
            findings.append(
                Finding(
                    rule="competing-primary-ctas",
                    severity="MODERATE",
                    file=rel_file,
                    line=first_line,
                    message=f"Found {cta_count} solid primary CTA elements (.btn-primary/.nav-btn-accent) inside <header> + .hero (max recommended: 2).",
                )
            )

        if parser.has_inline_svg and parser.unicode_icon_hits:
            for ln, elem_label, glyphs in parser.unicode_icon_hits:
                findings.append(
                    Finding(
                        rule="mixed-unicode-icon-glyph",
                        severity="MODERATE",
                        file=rel_file,
                        line=ln,
                        message=f"Decorative Unicode glyph ({glyphs}) inside <{elem_label}> mixed with inline <svg> icons.",
                    )
                )

    has_focus_visible = False
    has_active_state = False
    outline_none_hits: List[Tuple[str, int]] = []
    bad_focus_visible_hits: List[Tuple[str, int]] = []

    for rel_file, base_line, chunk in all_css_chunks:
        if ACTIVE_PSEUDO_PATTERN.search(chunk):
            has_active_state = True
        for fv_match in FOCUS_VISIBLE_BLOCK_PATTERN.finditer(chunk):
            has_focus_visible = True
            fv_body = fv_match.group(1)
            if OUTLINE_NONE_PATTERN.search(fv_body) and not BOX_SHADOW_PATTERN.search(fv_body):
                ln = base_line + chunk.count("\n", 0, fv_match.start())
                bad_focus_visible_hits.append((rel_file, ln))
        for ol_match in OUTLINE_NONE_PATTERN.finditer(chunk):
            ln = base_line + chunk.count("\n", 0, ol_match.start())
            outline_none_hits.append((rel_file, ln))

    if outline_none_hits and not has_focus_visible:
        first_file, first_line = outline_none_hits[0]
        findings.append(
            Finding(
                rule="focus-visible-missing",
                severity="CRITICAL",
                file=first_file,
                line=first_line,
                message="Stylesheets set outline: none/0 without any :focus-visible replacement ring.",
            )
        )

    for rel_file, ln in bad_focus_visible_hits:
        findings.append(
            Finding(
                rule="focus-visible-suppressed",
                severity="CRITICAL",
                file=rel_file,
                line=ln,
                message=":focus-visible removes outline without providing a visible box-shadow focus ring.",
            )
        )

    if all_css_chunks and not has_active_state:
        first_css_file = all_css_chunks[0][0]
        findings.append(
            Finding(
                rule="active-state-missing",
                severity="MODERATE",
                file=first_css_file,
                line=1,
                message="No :active tactile press state rule found in stylesheets.",
            )
        )

    check_segmented_active_signal(all_css_chunks, segmented_html_anchor, findings)

    counts = {
        "html_files": len(html_files),
        "css_files": len(css_files),
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
    }
    return findings, counts


def format_text(target_dir: Path, findings: List[Finding], counts: Dict[str, int], dry_run: bool) -> str:
    if dry_run:
        lines = [
            f"DRY-RUN: {target_dir}",
            f"Discovered: {counts['html_files']} HTML file(s), {counts['css_files']} CSS file(s)",
        ]
        return "\n".join(lines)

    status = "PASS" if counts["critical"] == 0 else "FAIL"
    lines = [
        f"STATUS: {status} (critical={counts['critical']}, moderate={counts['moderate']})",
        f"Scanned: {counts['html_files']} HTML file(s), {counts['css_files']} CSS file(s) in {target_dir}",
    ]
    for f in findings:
        lines.append(f"  [{f.severity}] {f.rule} {f.file}:{f.line} - {f.message}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit HTML/CSS component-level UI craft details (buttons, focus rings, .woff2 integrity, CDNs, Unicode icon glyphs)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default="site",
        help="Target directory containing HTML/CSS files (default: site)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Discover target HTML/CSS files without executing rule checks",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json)",
    )
    args = parser.parse_args(argv)

    target = Path(args.target_dir)
    if not target.is_dir():
        err_msg = f"Target directory not found: {target}"
        if args.format == "json":
            print(json.dumps({"error": err_msg}, indent=2))
        else:
            print(f"ERROR: {err_msg}", file=sys.stderr)
        return 2

    if args.dry_run:
        html_files, css_files = discover_files(target)
        counts = {
            "html_files": len(html_files),
            "css_files": len(css_files),
            "critical": 0,
            "moderate": 0,
        }
        if args.format == "json":
            payload = {
                "target": str(target),
                "dry_run": True,
                "status": "DRY_RUN",
                "counts": counts,
                "html_files": [rel_posix(p, target) for p in html_files],
                "css_files": [rel_posix(p, target) for p in css_files],
            }
            print(json.dumps(payload, indent=2))
        else:
            print(format_text(target, [], counts, dry_run=True))
        return 0

    findings, counts = run_audit(target)
    status = "PASS" if counts["critical"] == 0 else "FAIL"
    if args.format == "json":
        payload = {
            "target": str(target),
            "dry_run": False,
            "status": status,
            "counts": counts,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(format_text(target, findings, counts, dry_run=False))

    return 0 if counts["critical"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
