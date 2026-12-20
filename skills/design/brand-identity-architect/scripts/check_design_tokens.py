#!/usr/bin/env python3
"""Verify DESIGN.md tokens, WCAG 2.1 contrast ratios, and self-hosted .woff2 fonts.

Zero external dependencies (Python 3.10+ stdlib only). Read-only static verifier.

Exit codes:
  0 = PASS (zero blockers; --dry-run always exits 0)
  1 = FAIL (one or more blocker defects found)
  2 = Usage error
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-fA-F_-])")
OKLCH_RE = re.compile(
    r"oklch\(\s*([0-9]*\.?[0-9]+%?)\s+([0-9]*\.?[0-9]+)\s+([0-9]*\.?[0-9]+(?:deg|rad|turn)?)"
    r"(?:\s*/\s*([0-9]*\.?[0-9]+%?))?\s*\)",
    re.IGNORECASE,
)
RGB_RE = re.compile(
    r"rgba?\(\s*([0-9]*\.?[0-9]+%?)\s*[,\s]\s*([0-9]*\.?[0-9]+%?)\s*[,\s]\s*([0-9]*\.?[0-9]+%?)"
    r"(?:\s*[,/]\s*([0-9]*\.?[0-9]+%?))?\s*\)",
    re.IGNORECASE,
)
TOKEN_DECL_RE = re.compile(r"(?<![A-Za-z0-9_-])--([a-z][a-z0-9_-]*)\s*:")
BACKTICK_TOKEN_RE = re.compile(r"`--([a-z][a-z0-9_-]{1,})`")
VAR_REF_RE = re.compile(r"var\(\s*--([a-zA-Z][a-zA-Z0-9_-]*)")
URL_RE = re.compile(r"url\(\s*(['\"]?)([^'\"\)]+)\1\s*\)", re.IGNORECASE)
FONT_FACE_RE = re.compile(r"@font-face\s*\{([^}]*)\}", re.IGNORECASE | re.DOTALL)
IMPORT_REMOTE_RE = re.compile(
    r"@import\s+(?:url\(\s*['\"]?|['\"])\s*((?:https?:)?//[^'\"\)\s]+)",
    re.IGNORECASE,
)
CLI_FLAG_IGNORE = {
    "design-doc",
    "styles",
    "fonts-dir",
    "format",
    "dry-run",
    "help",
    "site-dir",
}
MIN_WOFF2_BYTES = 100


def strip_css_comments(text: str) -> str:
    """Replace CSS comments with spaces/newlines so line numbers stay accurate."""
    def repl(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    return re.sub(r"/\*.*?\*/", repl, text, flags=re.DOTALL)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def clamp01(val: float) -> float:
    return max(0.0, min(1.0, val))


def parse_color(raw: str) -> Optional[Tuple[float, float, float, float]]:
    """Parse #hex, oklch(...), or rgb(...)/rgba(...) into linear-ready (r, g, b, a) in 0..1 sRGB."""
    token = raw.strip()
    m_hex = HEX_RE.fullmatch(token)
    if m_hex:
        h = token[1:]
        if len(h) in (3, 4):
            r = int(h[0] * 2, 16) / 255.0
            g = int(h[1] * 2, 16) / 255.0
            b = int(h[2] * 2, 16) / 255.0
            a = int(h[3] * 2, 16) / 255.0 if len(h) == 4 else 1.0
            return (r, g, b, a)
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (r, g, b, a)

    m_ok = OKLCH_RE.fullmatch(token)
    if m_ok:
        l_raw, c_raw, h_raw, a_raw = m_ok.groups()
        lightness = float(l_raw[:-1]) / 100.0 if l_raw.endswith("%") else float(l_raw)
        chroma = float(c_raw)
        if h_raw.lower().endswith("rad"):
            hue_rad = float(h_raw[:-3])
        elif h_raw.lower().endswith("turn"):
            hue_rad = float(h_raw[:-4]) * 2.0 * math.pi
        elif h_raw.lower().endswith("deg"):
            hue_rad = math.radians(float(h_raw[:-3]))
        else:
            hue_rad = math.radians(float(h_raw))
        alpha = 1.0
        if a_raw is not None:
            alpha = float(a_raw[:-1]) / 100.0 if a_raw.endswith("%") else float(a_raw)
        # OKLCH -> Oklab -> linear sRGB -> gamma-encoded sRGB
        a_lab = chroma * math.cos(hue_rad)
        b_lab = chroma * math.sin(hue_rad)
        l_ = lightness + 0.3963377774 * a_lab + 0.2158037573 * b_lab
        m_ = lightness - 0.1055613458 * a_lab - 0.0638541728 * b_lab
        s_ = lightness - 0.0894841775 * a_lab - 1.2914855480 * b_lab
        l3, m3, s3 = l_ ** 3, m_ ** 3, s_ ** 3
        rl = +4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3
        gl = -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3
        bl = -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3

        def to_srgb(ch: float) -> float:
            ch = clamp01(ch)
            if ch <= 0.0031308:
                return 12.92 * ch
            return 1.055 * (ch ** (1.0 / 2.4)) - 0.055

        return (to_srgb(rl), to_srgb(gl), to_srgb(bl), clamp01(alpha))

    m_rgb = RGB_RE.fullmatch(token)
    if m_rgb:
        parts = m_rgb.groups()
        vals: List[float] = []
        for idx in range(3):
            p = parts[idx]
            vals.append(float(p[:-1]) / 100.0 if p.endswith("%") else float(p) / 255.0)
        alpha = 1.0
        if parts[3] is not None:
            p = parts[3]
            alpha = float(p[:-1]) / 100.0 if p.endswith("%") else float(p)
        return (clamp01(vals[0]), clamp01(vals[1]), clamp01(vals[2]), clamp01(alpha))

    return None


def relative_luminance(rgb: Tuple[float, float, float, float]) -> float:
    def lin(ch: float) -> float:
        return ch / 12.92 if ch <= 0.04045 else ((ch + 0.055) / 1.055) ** 2.4

    r, g, b, _ = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(c1: Tuple[float, float, float, float], c2: Tuple[float, float, float, float]) -> float:
    l1 = relative_luminance(c1)
    l2 = relative_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def extract_design_tokens(design_text: str) -> List[str]:
    """Extract declared CSS custom property names from DESIGN.md."""
    found: List[str] = []
    seen = set()
    for pattern in (TOKEN_DECL_RE, BACKTICK_TOKEN_RE):
        for match in pattern.finditer(design_text):
            name = match.group(1)
            if name in CLI_FLAG_IGNORE or name.startswith("dry-"):
                continue
            full = f"--{name}"
            if full not in seen:
                seen.add(full)
                found.append(full)
    return found


def extract_css_tokens(css_clean: str) -> Tuple[Dict[str, str], Dict[str, Dict[str, str]], set[str]]:
    """Extract custom property definitions globally, per theme polarity, and var() references."""
    defined: Dict[str, str] = {}
    themes: Dict[str, Dict[str, str]] = {"default": {}, "light": {}}
    referenced = {f"--{m.group(1)}" for m in VAR_REF_RE.finditer(css_clean)}

    pos = 0
    length = len(css_clean)
    while pos < length:
        brace_open = css_clean.find("{", pos)
        if brace_open == -1:
            break
        selector = css_clean[pos:brace_open].strip()
        depth = 1
        cur = brace_open + 1
        while cur < length and depth > 0:
            if css_clean[cur] == "{":
                depth += 1
            elif css_clean[cur] == "}":
                depth -= 1
            cur += 1
        block = css_clean[brace_open + 1 : cur - 1]
        pos = cur

        low_sel = selector.lower()
        is_token_scope = any(tok in low_sel for tok in (":root", "[data-theme", ":host", "@theme"))
        if not is_token_scope:
            continue
        bucket = "light" if "light" in low_sel else "default"
        for m in re.finditer(r"--([a-zA-Z][a-zA-Z0-9_-]*)\s*:\s*([^;]+);", block):
            key = f"--{m.group(1)}"
            val = m.group(2).strip()
            defined[key] = val
            themes[bucket][key] = val

    return defined, themes, referenced


def extract_color_literals(text: str) -> List[str]:
    matches: List[Tuple[int, str]] = []
    for pat in (OKLCH_RE, RGB_RE, HEX_RE):
        for m in pat.finditer(text):
            matches.append((m.start(), m.group(0)))
    matches.sort(key=lambda item: item[0])
    return [val for _, val in matches]


def resolve_token_color(raw: str, theme_map: Dict[str, str], fallback_map: Dict[str, str]) -> Optional[Tuple[float, float, float, float]]:
    val = raw.strip()
    if val.startswith("--"):
        resolved = theme_map.get(val) or fallback_map.get(val)
        if not resolved:
            return None
        val = resolved
    return parse_color(val)


def extract_declared_pairs(design_text: str) -> List[Dict[str, str]]:
    """Extract explicit foreground/background contrast pairs declared in DESIGN.md."""
    pairs: List[Dict[str, str]] = []
    pair_line_re = re.compile(
        r"(?i)(body|text|muted|ui|border|button|badge|heading|large)[^\n]*?(?<![A-Za-z0-9_-])"
        r"(--[a-z][a-z0-9_-]*|#[0-9a-fA-F]{3,8}|oklch\([^)]+\)|rgba?\([^)]+\))\s*"
        r"(?:on|/|vs\.?)\s*"
        r"(--[a-z][a-z0-9_-]*|#[0-9a-fA-F]{3,8}|oklch\([^)]+\)|rgba?\([^)]+\))"
    )
    for line_no, line in enumerate(design_text.splitlines(), start=1):
        # Skip markdown table separator rows
        if re.fullmatch(r"[\s|:-]+", line):
            continue
        m = pair_line_re.search(line)
        if m:
            role_word, fg, bg = m.group(1).lower(), m.group(2), m.group(3)
            kind = "ui" if role_word in ("ui", "border", "large", "heading") else "body"
            pairs.append({"line": str(line_no), "role": role_word, "kind": kind, "fg": fg, "bg": bg})
    return pairs


def audit_design_tokens(design_doc: Path, styles_path: Path, fonts_dir: Path) -> Dict[str, object]:
    findings: List[Dict[str, object]] = []
    checked_pairs: List[Dict[str, object]] = []
    checked_fonts: List[Dict[str, object]] = []

    def add(severity: str, rule: str, file_str: str, line: int, message: str) -> None:
        findings.append(
            {
                "severity": severity,
                "rule": rule,
                "file": file_str,
                "line": line,
                "message": message,
            }
        )

    if not design_doc.is_file():
        add("blocker", "missing-design-doc", str(design_doc), 0, f"DESIGN.md not found: {design_doc}")
    if not styles_path.is_file():
        add("blocker", "missing-styles", str(styles_path), 0, f"Stylesheet not found: {styles_path}")

    if not design_doc.is_file() or not styles_path.is_file():
        return {
            "status": "FAIL",
            "blocker_count": sum(1 for f in findings if f["severity"] == "blocker"),
            "warning_count": sum(1 for f in findings if f["severity"] == "warning"),
            "declared_tokens": 0,
            "missing_tokens": [],
            "contrast_pairs": checked_pairs,
            "fonts": checked_fonts,
            "findings": findings,
        }

    design_text = design_doc.read_text(encoding="utf-8")
    styles_raw = styles_path.read_text(encoding="utf-8")
    styles_clean = strip_css_comments(styles_raw)

    # 1. Token coverage between DESIGN.md and styles.css
    declared_tokens = extract_design_tokens(design_text)
    css_defined, css_themes, css_referenced = extract_css_tokens(styles_clean)
    missing_tokens: List[str] = []
    for tok in declared_tokens:
        if tok not in css_defined and tok not in css_referenced:
            missing_tokens.append(tok)
            add(
                "blocker",
                "undeclared-css-token",
                str(styles_path),
                0,
                f"Token {tok} declared in DESIGN.md is neither defined nor used in {styles_path.name}.",
            )

    # 2. Contrast checks on explicit DESIGN.md pairs + standard stylesheet pairs
    declared_pairs = extract_declared_pairs(design_text)
    for pair in declared_pairs:
        fg_col = resolve_token_color(pair["fg"], css_themes["default"], css_defined)
        bg_col = resolve_token_color(pair["bg"], css_themes["default"], css_defined)
        if fg_col is None or bg_col is None:
            continue
        if fg_col[3] < 0.99 or bg_col[3] < 0.99:
            continue
        ratio = round(contrast_ratio(fg_col, bg_col), 2)
        min_ratio = 4.5 if pair["kind"] == "body" else 3.0
        ok = ratio >= min_ratio
        checked_pairs.append(
            {
                "source": "DESIGN.md",
                "role": pair["role"],
                "kind": pair["kind"],
                "fg": pair["fg"],
                "bg": pair["bg"],
                "ratio": ratio,
                "min_ratio": min_ratio,
                "pass": ok,
            }
        )
        if not ok:
            add(
                "blocker",
                "contrast-below-threshold",
                str(design_doc),
                int(pair["line"]),
                f"Contrast ratio {ratio}:1 for {pair['role']} ({pair['fg']} on {pair['bg']}) is below {min_ratio}:1.",
            )

    auto_pairs = [
        ("text-on-bg", "body", "--text", "--bg"),
        ("text-muted-on-bg", "body", "--text-muted", "--bg"),
        ("btn-primary", "body", "--btn-primary-fg", "--btn-primary-bg"),
    ]
    for theme_name, theme_map in css_themes.items():
        if not theme_map:
            continue
        for role, kind, fg_tok, bg_tok in auto_pairs:
            if fg_tok not in theme_map and bg_tok not in theme_map:
                continue
            fg_col = resolve_token_color(fg_tok, theme_map, css_themes["default"])
            bg_col = resolve_token_color(bg_tok, theme_map, css_themes["default"])
            if fg_col is None or bg_col is None or fg_col[3] < 0.99 or bg_col[3] < 0.99:
                continue
            ratio = round(contrast_ratio(fg_col, bg_col), 2)
            min_ratio = 4.5 if kind == "body" else 3.0
            ok = ratio >= min_ratio
            checked_pairs.append(
                {
                    "source": f"styles.css:{theme_name}",
                    "role": role,
                    "kind": kind,
                    "fg": fg_tok,
                    "bg": bg_tok,
                    "ratio": ratio,
                    "min_ratio": min_ratio,
                    "pass": ok,
                }
            )
            if not ok:
                add(
                    "blocker",
                    "contrast-below-threshold",
                    str(styles_path),
                    0,
                    f"[{theme_name}] Contrast ratio {ratio}:1 for {role} ({fg_tok} on {bg_tok}) is below {min_ratio}:1.",
                )

    # 3. External @import CDN check in stylesheet
    for imp in IMPORT_REMOTE_RE.finditer(styles_clean):
        ln = line_of(styles_clean, imp.start())
        add(
            "blocker",
            "external-font-cdn",
            str(styles_path),
            ln,
            f"External @import CDN URL forbidden: {imp.group(1)}",
        )

    # 4. @font-face checks
    seen_stub_paths: set[Path] = set()
    for ff in FONT_FACE_RE.finditer(styles_clean):
        block = ff.group(1)
        ln = line_of(styles_clean, ff.start())
        if not re.search(r"font-display\s*:\s*swap\b", block, re.IGNORECASE):
            add(
                "warning",
                "missing-font-display-swap",
                str(styles_path),
                ln,
                "@font-face block should declare font-display: swap.",
            )
        for u in URL_RE.finditer(block):
            raw_url = u.group(2).strip()
            if raw_url.startswith(("http://", "https://", "//")):
                checked_fonts.append({"url": raw_url, "status": "blocked-cdn", "bytes": 0})
                add(
                    "blocker",
                    "external-font-cdn",
                    str(styles_path),
                    ln,
                    f"External font CDN URL forbidden in @font-face: {raw_url}",
                )
                continue
            if raw_url.startswith("data:"):
                continue
            clean_rel = raw_url.split("?", 1)[0].split("#", 1)[0]
            if not clean_rel.lower().endswith(".woff2"):
                continue
            resolved = (styles_path.parent / clean_rel).resolve()
            if not resolved.is_file():
                checked_fonts.append({"url": raw_url, "path": str(resolved), "status": "missing", "bytes": 0})
                add(
                    "blocker",
                    "missing-font-file",
                    str(styles_path),
                    ln,
                    f"Local @font-face file does not exist: {raw_url} (resolved {resolved}).",
                )
                continue
            size = resolved.stat().st_size
            if size <= MIN_WOFF2_BYTES:
                seen_stub_paths.add(resolved)
                checked_fonts.append({"url": raw_url, "path": str(resolved), "status": "fake-stub", "bytes": size})
                add(
                    "blocker",
                    "fake-woff2-stub",
                    str(resolved),
                    0,
                    f"Font file {resolved.name} is only {size} bytes (<= {MIN_WOFF2_BYTES}); empty or stub .woff2 files are banned.",
                )
            else:
                header = resolved.read_bytes()[:4]
                if header != b"wOF2":
                    add(
                        "warning",
                        "non-woff2-magic",
                        str(resolved),
                        0,
                        f"Font file {resolved.name} ({size} bytes) does not start with standard wOF2 magic bytes.",
                    )
                checked_fonts.append({"url": raw_url, "path": str(resolved), "status": "ok", "bytes": size})

    # 5. Direct scan of fonts_dir for fake/empty .woff2 stubs
    if fonts_dir.is_dir():
        for font_file in sorted(fonts_dir.rglob("*.woff2")):
            resolved_font = font_file.resolve()
            if resolved_font in seen_stub_paths:
                continue
            size = resolved_font.stat().st_size
            if size <= MIN_WOFF2_BYTES:
                add(
                    "blocker",
                    "fake-woff2-stub",
                    str(resolved_font),
                    0,
                    f"Font file {resolved_font.name} in fonts directory is only {size} bytes (<= {MIN_WOFF2_BYTES}).",
                )

    blocker_count = sum(1 for f in findings if f["severity"] == "blocker")
    warning_count = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "status": "PASS" if blocker_count == 0 else "FAIL",
        "blocker_count": blocker_count,
        "warning_count": warning_count,
        "declared_tokens": len(declared_tokens),
        "missing_tokens": missing_tokens,
        "contrast_pairs": checked_pairs,
        "fonts": checked_fonts,
        "findings": findings,
    }


def format_text(result: Dict[str, object]) -> str:
    lines = [
        f"Status: {result['status']} | Blockers: {result['blocker_count']} | Warnings: {result['warning_count']}",
        f"Declared tokens: {result.get('declared_tokens', 0)} | Missing: {len(result.get('missing_tokens', []))}",
    ]
    for finding in result.get("findings", []):
        loc = f"{finding['file']}:{finding['line']}" if finding["line"] else str(finding["file"])
        lines.append(f"[{finding['severity'].upper()}] {finding['rule']} ({loc}): {finding['message']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check DESIGN.md tokens, WCAG contrast ratios, and self-hosted .woff2 fonts."
    )
    parser.add_argument("--design-doc", default="site/DESIGN.md", help="Path to DESIGN.md specification.")
    parser.add_argument("--styles", default="site/styles.css", help="Path to primary CSS stylesheet.")
    parser.add_argument("--fonts-dir", default="site/fonts", help="Path to self-hosted fonts directory.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")
    parser.add_argument("--dry-run", action="store_true", help="Report planned read-only checks and exit 0.")
    args = parser.parse_args()

    design_doc = Path(args.design_doc)
    styles_path = Path(args.styles)
    fonts_dir = Path(args.fonts_dir)

    if args.dry_run:
        payload = {
            "status": "DRY_RUN",
            "mode": "dry-run",
            "blocker_count": 0,
            "warning_count": 0,
            "design_doc": {"path": str(design_doc), "exists": design_doc.is_file()},
            "styles": {"path": str(styles_path), "exists": styles_path.is_file()},
            "fonts_dir": {"path": str(fonts_dir), "exists": fonts_dir.is_dir()},
            "planned_checks": [
                "extract-design-md-tokens-and-verify-in-styles",
                "wcag-2.1-contrast-check-hex-and-oklch",
                "font-face-self-hosted-woff2-and-size-check",
                "reject-external-font-cdns-and-imports",
            ],
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(f"DRY RUN: would audit {design_doc}, {styles_path}, and {fonts_dir}")
        return 0

    result = audit_design_tokens(design_doc, styles_path, fonts_dir)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(format_text(result))
    return 0 if result["blocker_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
