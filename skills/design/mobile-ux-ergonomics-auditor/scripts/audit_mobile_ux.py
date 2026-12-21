#!/usr/bin/env python3
"""Deterministic, offline, read-only mobile UX ergonomics auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - Missing <meta name="viewport"> in full HTML documents (CRITICAL)
  - Zoom-disabling viewport meta tags (user-scalable=no/0, maximum-scale<=1) (CRITICAL)
  - Interactive CSS selectors with explicit width/height < --min-tap-px (default 36px)
    without compensating padding or min-width/min-height (MODERATE)
  - Form inputs (input/select/textarea) with font-size < 16px / < 1rem triggering
    iOS Safari auto-zoom (MODERATE)
  - position: fixed/sticky with bottom: 0 missing env(safe-area-inset-bottom) (MODERATE)
  - Hardcoded pixel width/min-width > --viewport-width (default 390px) without
    max-width: 100% / 100vw or horizontal scroll containment (MODERATE)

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
    "dist",
    "_site",
    "build",
}

SUPPORTED_EXTENSIONS: Set[str] = {".html", ".htm", ".css", ".tsx", ".jsx"}
HTML_EXTENSIONS: Set[str] = {".html", ".htm"}
CSS_EXTENSIONS: Set[str] = {".css"}
JSX_EXTENSIONS: Set[str] = {".tsx", ".jsx"}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

INTERACTIVE_SELECTOR_RE = re.compile(
    r"(?:^|[\s,>+~])(button|a|select|textarea|input(?:\[[^\]]*\])?|\.(?:btn|button|icon-btn|tap-target|nav-link|chip|tab)\b|\[role\s*=\s*['\"]button['\"]\])",
    re.IGNORECASE,
)
NON_TEXT_INPUT_RE = re.compile(
    r"input\s*\[\s*type\s*=\s*['\"]?(hidden|checkbox|radio|submit|button|reset|image|range|color)['\"]?\s*\]",
    re.IGNORECASE,
)
FORM_CONTROL_SELECTOR_RE = re.compile(
    r"(?:^|[\s,>+~])(input(?:\[[^\]]*\])?|select|textarea)(?:$|[\s,.:>+~\[])",
    re.IGNORECASE,
)
DESKTOP_MEDIA_MIN_WIDTH_RE = re.compile(
    r"min-width\s*:\s*(\d+(?:\.\d+)?)\s*(px|rem|em)", re.IGNORECASE
)
CSS_DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")
PX_VALUE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*px\s*$", re.IGNORECASE)
LENGTH_VALUE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(px|rem|em)\s*$", re.IGNORECASE)
ZERO_VALUE_RE = re.compile(r"^\s*0+(?:\.0+)?(?:px|rem|em|%|vw|vh)?\s*$", re.IGNORECASE)
JSX_META_VIEWPORT_RE = re.compile(
    r"<meta\b[^>]*name\s*=\s*['\"{]+viewport['\"}]+[^>]*>",
    re.IGNORECASE | re.DOTALL,
)
JSX_CONTENT_ATTR_RE = re.compile(
    r"content\s*=\s*(?:['\"]([^'\"]*)['\"]|\{\s*['\"]([^'\"]*)['\"]\s*\})",
    re.IGNORECASE,
)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    evidence: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only mobile UX ergonomics auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target file or directory containing .html/.css/.tsx/.jsx files.",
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
        "--viewport-width",
        type=int,
        default=390,
        help="Target narrow mobile viewport width in px for overflow checks (default: 390).",
    )
    parser.add_argument(
        "--min-tap-px",
        type=int,
        default=36,
        help="Minimum explicit CSS width/height in px for interactive controls (default: 36).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def strip_css_comments_preserve_lines(css_text: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return CSS_COMMENT_RE.sub(_replace, css_text)


def parse_declarations(block_body: str) -> Dict[str, str]:
    decls: Dict[str, str] = {}
    for match in CSS_DECL_RE.finditer(block_body):
        prop = match.group(1).strip().lower()
        val = match.group(2).strip()
        decls[prop] = val
    return decls


def parse_px(value: str) -> Optional[float]:
    cleaned = re.sub(r"\s*!important\s*$", "", value, flags=re.IGNORECASE).strip()
    m = PX_VALUE_RE.match(cleaned)
    if m:
        return float(m.group(1))
    return None


def parse_font_size_px(value: str) -> Optional[float]:
    cleaned = re.sub(r"\s*!important\s*$", "", value, flags=re.IGNORECASE).strip()
    m = LENGTH_VALUE_RE.match(cleaned)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "px":
        return num
    if unit in ("rem", "em"):
        return num * 16.0
    return None


def is_desktop_media_query(media_header: str, viewport_width: int) -> bool:
    for m in DESKTOP_MEDIA_MIN_WIDTH_RE.finditer(media_header):
        val = float(m.group(1))
        unit = m.group(2).lower()
        px = val * 16.0 if unit in ("rem", "em") else val
        if px > viewport_width:
            return True
    return False


def is_visually_hidden_rule(decls: Dict[str, str]) -> bool:
    overflow = decls.get("overflow", "").lower()
    clip = decls.get("clip", "").lower()
    clip_path = decls.get("clip-path", "").lower()
    position = decls.get("position", "").lower()
    if position == "absolute" and overflow == "hidden" and (clip or clip_path):
        return True
    w = parse_px(decls.get("width", ""))
    h = parse_px(decls.get("height", ""))
    if w is not None and h is not None and w <= 1 and h <= 1 and overflow == "hidden":
        return True
    return False


def padding_adds_enough(decls: Dict[str, str], axis: str, explicit_px: float, min_tap_px: int) -> bool:
    """Return True if padding combined with explicit dimension meets min_tap_px."""
    box_sizing = decls.get("box-sizing", "").lower()
    if "border-box" in box_sizing:
        return False

    p_top = p_right = p_bottom = p_left = 0.0
    shorthand = decls.get("padding", "")
    if shorthand:
        parts = re.sub(r"\s*!important\s*$", "", shorthand, flags=re.IGNORECASE).split()
        vals: List[Optional[float]] = [parse_px(p) for p in parts]
        if all(v is not None for v in vals) and vals:
            nums = [float(v) for v in vals if v is not None]
            if len(nums) == 1:
                p_top = p_right = p_bottom = p_left = nums[0]
            elif len(nums) == 2:
                p_top = p_bottom = nums[0]
                p_right = p_left = nums[1]
            elif len(nums) == 3:
                p_top, p_right, p_left, p_bottom = nums[0], nums[1], nums[1], nums[2]
            elif len(nums) >= 4:
                p_top, p_right, p_bottom, p_left = nums[0], nums[1], nums[2], nums[3]

    for key, val in decls.items():
        px = parse_px(val)
        if px is None:
            continue
        if key == "padding-top":
            p_top = px
        elif key == "padding-bottom":
            p_bottom = px
        elif key == "padding-left":
            p_left = px
        elif key == "padding-right":
            p_right = px
        elif key == "padding-block":
            p_top = p_bottom = px
        elif key == "padding-inline":
            p_left = p_right = px

    if axis == "height":
        return (explicit_px + p_top + p_bottom) >= min_tap_px
    return (explicit_px + p_left + p_right) >= min_tap_px


def has_safe_area_inset(decls: Dict[str, str], raw_body: str) -> bool:
    if "safe-area-inset-bottom" in raw_body.lower():
        return True
    if "safe-area-inset" in raw_body.lower():
        return True
    return False


def has_overflow_mitigation(decls: Dict[str, str]) -> bool:
    max_w = decls.get("max-width", "").lower()
    if "100%" in max_w or "100vw" in max_w or "min(" in max_w or "clamp(" in max_w:
        return True
    for prop in ("overflow", "overflow-x"):
        val = decls.get(prop, "").lower()
        if any(tok in val for tok in ("auto", "scroll", "hidden", "clip")):
            return True
    return False


def inspect_rule_declarations(
    rel_path: str,
    selector: str,
    line_no: int,
    raw_body: str,
    decls: Dict[str, str],
    in_desktop_media: bool,
    viewport_width: int,
    min_tap_px: int,
    findings: List[Finding],
    is_inline: bool = False,
) -> None:
    sel_clean = " ".join(selector.split())
    sel_low = sel_clean.lower()

    # Skip pseudo-elements (decorative shapes)
    if "::before" in sel_low or "::after" in sel_low or "::placeholder" in sel_low:
        return

    # 1. Fixed/sticky bottom bar missing safe-area-inset-bottom
    pos = re.sub(r"\s*!important\s*$", "", decls.get("position", ""), flags=re.IGNORECASE).strip().lower()
    bottom = decls.get("bottom", "")
    if pos in ("fixed", "sticky") and bottom and ZERO_VALUE_RE.match(re.sub(r"\s*!important\s*$", "", bottom, flags=re.IGNORECASE)):
        if not has_safe_area_inset(decls, raw_body):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="FIXED_BOTTOM_NO_SAFE_AREA",
                    path=rel_path,
                    line=line_no,
                    message=f"Fixed/sticky bottom element '{sel_clean}' lacks env(safe-area-inset-bottom).",
                    evidence=f"position: {pos}; bottom: {bottom}",
                    suggestion="Add padding-bottom: calc(12px + env(safe-area-inset-bottom)); and viewport-fit=cover in meta viewport.",
                )
            )

    # 2. Form input font-size < 16px (triggers iOS Safari auto-zoom)
    is_form_ctrl = False
    if is_inline:
        is_form_ctrl = sel_low in ("<input>", "<select>", "<textarea>")
    else:
        if FORM_CONTROL_SELECTOR_RE.search(sel_clean) and not NON_TEXT_INPUT_RE.search(sel_clean):
            is_form_ctrl = True
    if is_form_ctrl and "font-size" in decls:
        fs_px = parse_font_size_px(decls["font-size"])
        if fs_px is not None and 0 < fs_px < 16.0:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="INPUT_FONT_SIZE_IOS_ZOOM",
                    path=rel_path,
                    line=line_no,
                    message=f"Form control '{sel_clean}' sets font-size {decls['font-size']} (< 16px), triggering iOS Safari auto-zoom.",
                    evidence=f"font-size: {decls['font-size']}",
                    suggestion="Set font-size: 16px (or 1rem) on mobile viewports instead of locking viewport zoom.",
                )
            )

    # 3. Undersized interactive tap target (< min_tap_px)
    if not is_visually_hidden_rule(decls):
        is_interactive = (
            sel_low in ("<button>", "<a>", "<select>", "<input>", "<textarea>")
            if is_inline
            else bool(INTERACTIVE_SELECTOR_RE.search(sel_clean) and not NON_TEXT_INPUT_RE.search(sel_clean))
        )
        if is_interactive:
            for dim_prop, min_prop, axis in (
                ("height", "min-height", "height"),
                ("width", "min-width", "width"),
            ):
                if dim_prop not in decls:
                    continue
                dim_px = parse_px(decls[dim_prop])
                if dim_px is None or dim_px <= 0 or dim_px >= min_tap_px:
                    continue
                min_px = parse_px(decls.get(min_prop, ""))
                if min_px is not None and min_px >= min_tap_px:
                    continue
                if padding_adds_enough(decls, axis, dim_px, min_tap_px):
                    continue
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SMALL_TAP_TARGET",
                        path=rel_path,
                        line=line_no,
                        message=(
                            f"Interactive element '{sel_clean}' sets {dim_prop}: {decls[dim_prop]} "
                            f"(< {min_tap_px}px warning floor; 44px recommended)."
                        ),
                        evidence=f"{dim_prop}: {decls[dim_prop]}",
                        suggestion="Increase hit target to at least 44x44px via min-width/min-height or compensating touch padding.",
                    )
                )

    # 4. Hardcoded pixel width/min-width > viewport_width without max-width: 100%
    if not in_desktop_media and not has_overflow_mitigation(decls):
        for prop in ("width", "min-width"):
            if prop not in decls:
                continue
            val_px = parse_px(decls[prop])
            if val_px is not None and val_px > viewport_width:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HARDCODED_WIDE_PX_WIDTH",
                        path=rel_path,
                        line=line_no,
                        message=(
                            f"Selector '{sel_clean}' sets {prop}: {decls[prop]} (> {viewport_width}px) "
                            f"without max-width: 100% or horizontal scroll containment."
                        ),
                        evidence=f"{prop}: {decls[prop]}",
                        suggestion="Replace with width: 100%; max-width: <desktop-px>; or guard inside a desktop @media (min-width: ...) block.",
                    )
                )


def audit_css_text(
    rel_path: str,
    css_text: str,
    base_line: int,
    viewport_width: int,
    min_tap_px: int,
    findings: List[Finding],
) -> None:
    cleaned = strip_css_comments_preserve_lines(css_text)
    length = len(cleaned)
    idx = 0
    stack: List[Tuple[str, bool]] = []  # (block_kind, in_desktop_media)

    def current_desktop_media() -> bool:
        return any(flag for _, flag in stack)

    while idx < length:
        next_open = cleaned.find("{", idx)
        next_close = cleaned.find("}", idx)

        if next_open == -1 and next_close == -1:
            break

        if next_close != -1 and (next_open == -1 or next_close < next_open):
            if stack:
                stack.pop()
            idx = next_close + 1
            continue

        header = cleaned[idx:next_open].strip()
        header_line = base_line + cleaned.count("\n", 0, next_open)
        if header.startswith("@"):
            low_h = header.lower()
            is_desktop = False
            if low_h.startswith("@media"):
                is_desktop = is_desktop_media_query(header, viewport_width)
            stack.append((low_h.split()[0], is_desktop))
            idx = next_open + 1
            continue

        # Regular rule block: read up to matching '}' (no nested rules expected for standard CSS)
        close_idx = cleaned.find("}", next_open + 1)
        if close_idx == -1:
            break
        # Handle unexpected nested '{' gracefully by skipping outer block open
        inner_open = cleaned.find("{", next_open + 1, close_idx)
        if inner_open != -1:
            stack.append(("nested", current_desktop_media()))
            idx = next_open + 1
            continue

        raw_body = cleaned[next_open + 1 : close_idx]
        decls = parse_declarations(raw_body)
        selector_line = base_line + cleaned.count("\n", 0, idx + max(0, len(cleaned[idx:next_open]) - len(cleaned[idx:next_open].lstrip())))
        if decls:
            inspect_rule_declarations(
                rel_path=rel_path,
                selector=header or "<rule>",
                line_no=selector_line if selector_line >= base_line else header_line,
                raw_body=raw_body,
                decls=decls,
                in_desktop_media=current_desktop_media(),
                viewport_width=viewport_width,
                min_tap_px=min_tap_px,
                findings=findings,
                is_inline=False,
            )
        idx = close_idx + 1


def check_viewport_content(
    rel_path: str,
    content: str,
    line_no: int,
    findings: List[Finding],
) -> None:
    directives: Dict[str, str] = {}
    for part in content.split(","):
        piece = part.strip()
        if not piece or "=" not in piece:
            continue
        k, v = piece.split("=", 1)
        directives[k.strip().lower()] = v.strip().lower()

    us = directives.get("user-scalable")
    if us in ("no", "0", "false"):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="VIEWPORT_ZOOM_LOCKED",
                path=rel_path,
                line=line_no,
                message=f"Viewport meta disables pinch-to-zoom with user-scalable={us}.",
                evidence=f'content="{content}"',
                suggestion="Remove user-scalable=no so users can pinch-to-zoom freely.",
            )
        )

    ms = directives.get("maximum-scale")
    if ms is not None:
        try:
            ms_val = float(ms)
        except ValueError:
            ms_val = None
        if ms_val is not None and ms_val <= 1.0:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="VIEWPORT_ZOOM_LOCKED",
                    path=rel_path,
                    line=line_no,
                    message=f"Viewport meta locks pinch-to-zoom with maximum-scale={ms}.",
                    evidence=f'content="{content}"',
                    suggestion="Remove maximum-scale=1 (or allow >= 5) to preserve user zoom.",
                )
            )


class MobileHTMLParser(HTMLParser):
    def __init__(
        self,
        rel_path: str,
        viewport_width: int,
        min_tap_px: int,
        findings: List[Finding],
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.viewport_width = viewport_width
        self.min_tap_px = min_tap_px
        self.findings = findings
        self.is_full_document = False
        self.has_viewport_meta = False
        self._in_style = False
        self._style_start_line = 1
        self._style_chunks: List[str] = []

    def handle_decl(self, decl: str) -> None:
        if "doctype html" in decl.lower():
            self.is_full_document = True

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_low = tag.lower()
        line_no, _ = self.getpos()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag_low == "html":
            self.is_full_document = True

        if tag_low == "meta" and attr_map.get("name", "").strip().lower() == "viewport":
            self.has_viewport_meta = True
            content = attr_map.get("content", "")
            check_viewport_content(self.rel_path, content, line_no, self.findings)

        if tag_low == "style":
            self._in_style = True
            self._style_start_line = line_no
            self._style_chunks = []

        style_attr = attr_map.get("style", "")
        if style_attr:
            decls = parse_declarations(style_attr)
            if decls:
                inspect_rule_declarations(
                    rel_path=self.rel_path,
                    selector=f"<{tag_low}>",
                    line_no=line_no,
                    raw_body=style_attr,
                    decls=decls,
                    in_desktop_media=False,
                    viewport_width=self.viewport_width,
                    min_tap_px=self.min_tap_px,
                    findings=self.findings,
                    is_inline=True,
                )

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style" and self._in_style:
            self._in_style = False
            css_text = "".join(self._style_chunks)
            audit_css_text(
                rel_path=self.rel_path,
                css_text=css_text,
                base_line=self._style_start_line,
                viewport_width=self.viewport_width,
                min_tap_px=self.min_tap_px,
                findings=self.findings,
            )
            self._style_chunks = []


def audit_html_file(
    rel_path: str,
    text: str,
    viewport_width: int,
    min_tap_px: int,
    findings: List[Finding],
) -> None:
    parser = MobileHTMLParser(rel_path, viewport_width, min_tap_px, findings)
    parser.feed(text)
    parser.close()

    if parser.is_full_document and not parser.has_viewport_meta:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="VIEWPORT_META_MISSING",
                path=rel_path,
                line=1,
                message="Full HTML document is missing <meta name=\"viewport\">.",
                evidence="No viewport meta tag found in document",
                suggestion='Add <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"> inside <head>.',
            )
        )


def audit_jsx_file(
    rel_path: str,
    text: str,
    findings: List[Finding],
) -> None:
    for match in JSX_META_VIEWPORT_RE.finditer(text):
        line_no = text.count("\n", 0, match.start()) + 1
        content_match = JSX_CONTENT_ATTR_RE.search(match.group(0))
        if content_match:
            content = content_match.group(1) if content_match.group(1) is not None else content_match.group(2)
            check_viewport_content(rel_path, content, line_no, findings)


def collect_target_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []

    ignored_dirs = DEFAULT_IGNORED_DIRS | extra_ignores
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                files.append(fpath)
    return files


def audit_target(
    target: Path,
    viewport_width: int,
    min_tap_px: int,
    extra_ignores: Set[str],
    dry_run: bool,
) -> Dict[str, object]:
    files = collect_target_files(target, extra_ignores)
    base_dir = target.parent if target.is_file() else target
    findings: List[Finding] = []

    for fpath in files:
        rel_path = fpath.relative_to(base_dir).as_posix()
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        ext = fpath.suffix.lower()
        if ext in HTML_EXTENSIONS:
            audit_html_file(rel_path, text, viewport_width, min_tap_px, findings)
        elif ext in CSS_EXTENSIONS:
            audit_css_text(rel_path, text, 1, viewport_width, min_tap_px, findings)
        elif ext in JSX_EXTENSIONS:
            audit_jsx_file(rel_path, text, findings)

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
        "viewport_width": viewport_width,
        "min_tap_px": min_tap_px,
        "summary": {
            "files_scanned": len(files),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Mobile UX Ergonomics Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Viewport: {report['viewport_width']}px | Min tap: {report['min_tap_px']}px | "
            f"Files: {summary['files_scanned']}"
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
    if args.viewport_width < 240:
        sys.stderr.write("error: --viewport-width must be >= 240\n")
        return 2
    if args.min_tap_px < 1:
        sys.stderr.write("error: --min-tap-px must be >= 1\n")
        return 2

    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_target(
        target=target,
        viewport_width=args.viewport_width,
        min_tap_px=args.min_tap_px,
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
