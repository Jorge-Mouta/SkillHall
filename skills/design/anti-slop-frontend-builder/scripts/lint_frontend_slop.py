#!/usr/bin/env python3
"""Scan static HTML, CSS, and Vanilla JS files for anti-slop, portability, and XSS defects.

Zero external dependencies (Python 3.10+ stdlib only). Read-only static linter.

Exit codes:
  0 = PASS (zero blockers; --dry-run always exits 0)
  1 = FAIL (one or more blocker defects found)
  2 = Usage error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
RAW_HEX_RE = re.compile(r"(?<![A-Za-z0-9_-])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-fA-F_-])")
CSS_DATA_URL_RE = re.compile(r"url\(\s*['\"]?data:[^)]+\)", re.IGNORECASE)
CSS_IMPORT_CDN_RE = re.compile(r"@import\s+(?:url\(\s*['\"]?|['\"])\s*((?:https?:)?//[^'\"\)\s]+)", re.IGNORECASE)
CSS_REMOTE_URL_RE = re.compile(r"url\(\s*['\"]?\s*((?:https?:)?//[^'\"\)\s]+)", re.IGNORECASE)
HTML_SCRIPT_CDN_RE = re.compile(r"<script\b[^>]*\bsrc\s*=\s*['\"]\s*((?:https?:)?//[^'\"]+)['\"]", re.IGNORECASE)
HTML_LINK_TAG_RE = re.compile(r"<link\b([^>]*)>", re.IGNORECASE | re.DOTALL)
HTML_ATTR_HREF_CDN_RE = re.compile(r"\bhref\s*=\s*['\"]\s*((?:https?:)?//[^'\"]+)['\"]", re.IGNORECASE)
HTML_ATTR_REL_RE = re.compile(r"\brel\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
HTML_INLINE_STYLE_RE = re.compile(r"(?<![A-Za-z0-9_-])style\s*=\s*['\"]", re.IGNORECASE)
ROOT_ABS_URL_RE = re.compile(r"""(["'])/(?:api/|archives/|catalog\.json\b|dist/)""")
UNSAFE_JS_SINK_RE = re.compile(
    r"(?:\.\s*(?:innerHTML|outerHTML)\b|\.\s*insertAdjacentHTML\s*\(|\bdocument\s*\.\s*write(?:ln)?\s*\()"
)
ASSET_LINK_RELS = {
    "stylesheet",
    "preload",
    "modulepreload",
    "icon",
    "shortcut",
    "apple-touch-icon",
    "mask-icon",
    "manifest",
}


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def strip_css_comments(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return re.sub(r"/\*.*?\*/", repl, text, flags=re.DOTALL)


def strip_html_comments(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return re.sub(r"<!--.*?-->", repl, text, flags=re.DOTALL)


def mask_non_markup_blocks(html_clean: str) -> str:
    """Blank out <script>...</script> bodies while keeping newlines for inline-style scanning."""
    def repl(match: re.Match[str]) -> str:
        body = match.group(2)
        return match.group(1) + ("\n" * body.count("\n")) + match.group(3)

    return re.sub(
        r"(<script\b[^>]*>)(.*?)(</script>)",
        repl,
        html_clean,
        flags=re.IGNORECASE | re.DOTALL,
    )


def strip_js_comments(text: str) -> str:
    """Remove // and /* */ comments in JS while preserving string literals and newlines."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_quote: str = ""
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == in_quote:
                in_quote = ""
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                out.append("\n" * text[i:].count("\n"))
                break
            out.append("\n" * text[i : end + 2].count("\n"))
            i = end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def blank_data_urls(css_clean: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return "url()" + ("\n" * match.group(0).count("\n"))

    return CSS_DATA_URL_RE.sub(repl, css_clean)


def scan_css_file(path: Path, findings: List[Dict[str, object]]) -> None:
    raw = path.read_text(encoding="utf-8")
    clean = strip_css_comments(raw)
    rel = str(path)

    import_cdn_lines: set[tuple[int, str]] = set()
    for m in CSS_IMPORT_CDN_RE.finditer(clean):
        ln = line_of(clean, m.start())
        url_val = m.group(1)
        import_cdn_lines.add((ln, url_val))
        findings.append(
            {
                "severity": "blocker",
                "rule": "external-cdn",
                "file": rel,
                "line": ln,
                "message": f"External CSS @import CDN URL forbidden: {url_val}",
            }
        )

    for m in CSS_REMOTE_URL_RE.finditer(clean):
        ln = line_of(clean, m.start())
        url_val = m.group(1)
        if (ln, url_val) in import_cdn_lines:
            continue
        findings.append(
            {
                "severity": "blocker",
                "rule": "external-cdn",
                "file": rel,
                "line": ln,
                "message": f"External CSS url() CDN reference forbidden: {url_val}",
            }
        )

    for m in ROOT_ABS_URL_RE.finditer(clean):
        findings.append(
            {
                "severity": "blocker",
                "rule": "root-absolute-url",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"Root-absolute URL breaks subpath hosting: {m.group(0)}",
            }
        )

    # Track selector blocks so :root and [data-theme=...] token definitions are exempted.
    no_data = blank_data_urls(clean)
    pos = 0
    length = len(no_data)
    while pos < length:
        brace_open = no_data.find("{", pos)
        if brace_open == -1:
            break
        selector = no_data[pos:brace_open].strip()
        depth = 1
        cur = brace_open + 1
        while cur < length and depth > 0:
            if no_data[cur] == "{":
                depth += 1
            elif no_data[cur] == "}":
                depth -= 1
            cur += 1
        block_start = brace_open + 1
        block_end = cur - 1
        pos = cur

        low_sel = selector.lower()
        # Handle @media/@supports wrapper by descending one level if it contains nested braces.
        inner = no_data[block_start:block_end]
        if "{" in inner and ("@media" in low_sel or "@supports" in low_sel or "@layer" in low_sel):
            inner_pos = 0
            while inner_pos < len(inner):
                sub_open = inner.find("{", inner_pos)
                if sub_open == -1:
                    break
                sub_sel = inner[inner_pos:sub_open].strip().lower()
                sub_depth = 1
                sub_cur = sub_open + 1
                while sub_cur < len(inner) and sub_depth > 0:
                    if inner[sub_cur] == "{":
                        sub_depth += 1
                    elif inner[sub_cur] == "}":
                        sub_depth -= 1
                    sub_cur += 1
                is_tok = any(k in sub_sel for k in (":root", "[data-theme", ":host", "@theme"))
                if not is_tok:
                    sub_body = inner[sub_open + 1 : sub_cur - 1]
                    for hx in RAW_HEX_RE.finditer(sub_body):
                        abs_off = block_start + sub_open + 1 + hx.start()
                        findings.append(
                            {
                                "severity": "warning",
                                "rule": "off-token-hex",
                                "file": rel,
                                "line": line_of(no_data, abs_off),
                                "message": f"Raw hex color {hx.group(0)} outside token block; prefer var(--token).",
                            }
                        )
                inner_pos = sub_cur
            continue

        is_token_block = any(k in low_sel for k in (":root", "[data-theme", ":host", "@theme"))
        if is_token_block:
            continue
        for hx in RAW_HEX_RE.finditer(inner):
            abs_off = block_start + hx.start()
            findings.append(
                {
                    "severity": "warning",
                    "rule": "off-token-hex",
                    "file": rel,
                    "line": line_of(no_data, abs_off),
                    "message": f"Raw hex color {hx.group(0)} outside token block; prefer var(--token).",
                }
            )


def scan_html_file(path: Path, findings: List[Dict[str, object]]) -> None:
    raw = path.read_text(encoding="utf-8")
    clean = strip_html_comments(raw)
    rel = str(path)

    for m in HTML_SCRIPT_CDN_RE.finditer(clean):
        findings.append(
            {
                "severity": "blocker",
                "rule": "external-cdn",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"External <script> CDN tag forbidden: {m.group(1)}",
            }
        )

    for m in HTML_LINK_TAG_RE.finditer(clean):
        attrs = m.group(1)
        href_m = HTML_ATTR_HREF_CDN_RE.search(attrs)
        if not href_m:
            continue
        rel_m = HTML_ATTR_REL_RE.search(attrs)
        rel_tokens = set(rel_m.group(1).lower().split()) if rel_m else set()
        if rel_tokens and not (rel_tokens & ASSET_LINK_RELS):
            # Ignore SEO metadata links such as canonical, alternate, author, or license.
            continue
        findings.append(
            {
                "severity": "blocker",
                "rule": "external-cdn",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"External <link> CDN asset forbidden: {href_m.group(1)}",
            }
        )

    for m in ROOT_ABS_URL_RE.finditer(clean):
        findings.append(
            {
                "severity": "blocker",
                "rule": "root-absolute-url",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"Root-absolute URL breaks subpath hosting: {m.group(0)}",
            }
        )

    markup_only = mask_non_markup_blocks(clean)
    for m in HTML_INLINE_STYLE_RE.finditer(markup_only):
        findings.append(
            {
                "severity": "warning",
                "rule": "inline-style-attribute",
                "file": rel,
                "line": line_of(markup_only, m.start()),
                "message": "Inline style= attribute detected; move presentation rules into stylesheet classes.",
            }
        )


def scan_js_file(path: Path, findings: List[Dict[str, object]]) -> None:
    raw = path.read_text(encoding="utf-8")
    clean = strip_js_comments(raw)
    rel = str(path)

    for m in ROOT_ABS_URL_RE.finditer(clean):
        findings.append(
            {
                "severity": "blocker",
                "rule": "root-absolute-url",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"Root-absolute URL breaks subpath hosting: {m.group(0)}",
            }
        )

    for m in UNSAFE_JS_SINK_RE.finditer(clean):
        findings.append(
            {
                "severity": "blocker",
                "rule": "unsafe-dom-sink",
                "file": rel,
                "line": line_of(clean, m.start()),
                "message": f"Unsafe HTML sink {m.group(0).strip()!r}; use textContent or safe DOM creation.",
            }
        )


def collect_target_files(site_dir: Path) -> List[Path]:
    files: List[Path] = []
    if not site_dir.is_dir():
        return files
    for item in sorted(site_dir.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.parts):
            continue
        if item.suffix.lower() in (".html", ".css", ".js"):
            files.append(item)
    return files


def lint_site_dir(site_dir: Path) -> Dict[str, object]:
    findings: List[Dict[str, object]] = []
    if not site_dir.is_dir():
        findings.append(
            {
                "severity": "blocker",
                "rule": "missing-site-dir",
                "file": str(site_dir),
                "line": 0,
                "message": f"Site directory not found: {site_dir}",
            }
        )
        return {
            "status": "FAIL",
            "site_dir": str(site_dir),
            "files_scanned": 0,
            "blocker_count": 1,
            "warning_count": 0,
            "findings": findings,
        }

    targets = collect_target_files(site_dir)
    for target in targets:
        ext = target.suffix.lower()
        if ext == ".css":
            scan_css_file(target, findings)
        elif ext == ".html":
            scan_html_file(target, findings)
        elif ext == ".js":
            scan_js_file(target, findings)

    blocker_count = sum(1 for f in findings if f["severity"] == "blocker")
    warning_count = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "status": "PASS" if blocker_count == 0 else "FAIL",
        "site_dir": str(site_dir),
        "files_scanned": len(targets),
        "blocker_count": blocker_count,
        "warning_count": warning_count,
        "findings": findings,
    }


def format_text(result: Dict[str, object]) -> str:
    lines = [
        f"Status: {result['status']} | Files: {result.get('files_scanned', 0)} | "
        f"Blockers: {result['blocker_count']} | Warnings: {result['warning_count']}"
    ]
    for finding in result.get("findings", []):
        loc = f"{finding['file']}:{finding['line']}" if finding["line"] else str(finding["file"])
        lines.append(f"[{finding['severity'].upper()}] {finding['rule']} ({loc}): {finding['message']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lint static HTML, CSS, and Vanilla JS files for anti-slop, CDN, subpath, and XSS defects."
    )
    parser.add_argument("--site-dir", default="site", help="Path to static site directory.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")
    parser.add_argument("--dry-run", action="store_true", help="Report planned read-only checks and exit 0.")
    args = parser.parse_args()

    site_dir = Path(args.site_dir)
    if args.dry_run:
        targets = collect_target_files(site_dir)
        payload = {
            "status": "DRY_RUN",
            "mode": "dry-run",
            "site_dir": str(site_dir),
            "site_dir_exists": site_dir.is_dir(),
            "files_planned": len(targets),
            "blocker_count": 0,
            "warning_count": 0,
            "planned_checks": [
                "css-off-token-raw-hex",
                "external-cdn-link-script-import",
                "root-absolute-urls",
                "html-inline-style-sprawl",
                "js-unsafe-dom-html-sinks",
            ],
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(f"DRY RUN: would scan {len(targets)} file(s) under {site_dir}")
        return 0

    result = lint_site_dir(site_dir)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(format_text(result))
    return 0 if result["blocker_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
