#!/usr/bin/env python3
"""Deterministic, offline, read-only e-commerce checkout template auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes template files.
Supports .html, .htm, .jsx, and .tsx storefront/checkout files.

Checks:
  - Pre-checked upsell/add-on/newsletter/warranty checkboxes (CRITICAL)
  - Disabled paste on checkout/payment/email inputs (CRITICAL)
  - autocomplete="off" / autoComplete="off" blocking managers (CRITICAL)
  - Missing order total / summary display (CRITICAL)
  - Missing price / currency indicator (MODERATE)
  - Missing shipping / return / refund disclosure (MODERATE)
  - Checkout inputs missing standard autocomplete tokens (MODERATE)
  - Placeholder copy such as TBD or Lorem ipsum (CRITICAL)
  - Broken or placeholder checkout submit controls (CRITICAL)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, or no supported template files found
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TEMPLATE_EXTENSIONS: Set[str] = {".html", ".htm", ".jsx", ".tsx"}
IGNORED_DIRS: Set[str] = {".git", "node_modules", "dist", "build", "__pycache__", ".next"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

INPUT_TAG_RE = re.compile(r"<input\b[^>]*>", re.IGNORECASE | re.DOTALL)
CHECKBOX_TYPE_RE = re.compile(r"""type\s*=\s*(?:["']checkbox["']|\{\s*["']checkbox["']\s*\})""", re.IGNORECASE)
CHECKED_ATTR_RE = re.compile(
    r"""(?<![a-zA-Z0-9_-])(?:checked(?:\s*=\s*(?:["'](?:checked|true|)["']|\{\s*true\s*\}))?(?=[\s/>])|defaultChecked(?:\s*=\s*(?:\{\s*true\s*\}|["']true["']))?(?=[\s/>]))""",
    re.IGNORECASE,
)
CHECKED_FALSE_RE = re.compile(r"""(?:checked|defaultChecked)\s*=\s*\{\s*false\s*\}""", re.IGNORECASE)

DARK_PATTERN_TERM_RE = re.compile(
    r"\b(?:upsell|add[-_\s]?on|warranty|insurance|protection|newsletter|marketing|"
    r"promo(?:tional)?|subscribe|subscription|sms|offer|donation|tip|club|membership|"
    r"email[-_\s]?list|opt[-_\s]?in|upgrade|bundle|express[-_\s]?cover)\b",
    re.IGNORECASE,
)
BENIGN_CHECKBOX_RE = re.compile(
    r"\b(?:same[-_\s]?as[-_\s]?(?:shipping|billing)|billing[-_\s]?same|remember[-_\s]?me|save[-_\s]?address)\b",
    re.IGNORECASE,
)

PASTE_BLOCK_RE = re.compile(
    r"""onpaste\s*=\s*(?:["'][^"']*(?:return\s+false|preventDefault)[^"']*["']|\{[^}]*preventDefault[^}]*\})""",
    re.IGNORECASE | re.DOTALL,
)
AUTOCOMPLETE_OFF_RE = re.compile(
    r"""auto[Cc]omplete\s*=\s*(?:["'](?:off|nope|false|disabled)["']|\{\s*["'](?:off|nope|false|disabled)["']\s*\})""",
    re.IGNORECASE,
)
AUTOCOMPLETE_PRESENT_RE = re.compile(r"""auto[Cc]omplete\s*=\s*(?:["']([^"']+)["']|\{\s*["']([^"']+)["']\s*\})""", re.IGNORECASE)

FIELD_AUTOCOMPLETE_RULES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"""(?:type|name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:e-?mail)\b[^"']*["']|\{[^}]*e-?mail[^}]*\})""", re.IGNORECASE), "email"),
    (re.compile(r"""(?:name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:street|address[-_\s]?1|address[-_\s]?line|shipping[-_\s]?address)\b[^"']*["']|\{[^}]*(?:street|address1)[^}]*\})""", re.IGNORECASE), "street-address"),
    (re.compile(r"""(?:name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:zip|postal|postcode|post[-_\s]?code)\b[^"']*["']|\{[^}]*(?:zip|postal|postcode)[^}]*\})""", re.IGNORECASE), "postal-code"),
    (re.compile(r"""(?:name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:card[-_\s]?num(?:ber)?|cc[-_\s]?number|cardnumber|pan)\b[^"']*["']|\{[^}]*(?:cardnumber|ccnumber)[^}]*\})""", re.IGNORECASE), "cc-number"),
    (re.compile(r"""(?:name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:expir(?:y|ation)?|cc[-_\s]?exp|mm/yy)\b[^"']*["']|\{[^}]*(?:expiry|ccexp)[^}]*\})""", re.IGNORECASE), "cc-exp"),
    (re.compile(r"""(?:name|id|placeholder|aria-label)\s*=\s*(?:["'][^"']*\b(?:cvv|cvc|csc|security[-_\s]?code)\b[^"']*["']|\{[^}]*(?:cvv|cvc|csc)[^}]*\})""", re.IGNORECASE), "cc-csc"),
)

ORDER_TOTAL_RE = re.compile(
    r"(?:order[-_\s]?(?:total|summary)|grand[-_\s]?total|total[-_\s]?due|amount[-_\s]?due|"
    r"cart[-_\s]?total|total\s*:|data-total\b|orderTotal|totalAmount)",
    re.IGNORECASE,
)
PRICE_CURRENCY_RE = re.compile(
    r"(?:[$€£¥]\s*\d|\b(?:USD|EUR|GBP|CAD|AUD|JPY|CHF|MXN|BRL|SGD|INR)\b|currency\b|data-price\b)",
    re.IGNORECASE,
)
DISCLOSURE_RE = re.compile(
    r"(?:href\s*=\s*[\"'][^\"']*(?:shipping|returns?|refunds?|policy|terms)[^\"']*[\"']|"
    r"\b(?:shipping\s+(?:policy|terms|details|info|rates|costs|options|calculated)|"
    r"returns?\s*(?:&(?:amp;)?|and|/)\s*refunds?|"
    r"(?:return|refund|cancellation)\s+policy|"
    r"(?:free|30[-_\s]?day|easy)\s+returns?|"
    r"money[-_\s]?back\s+guarantee|"
    r"refunds?\s+(?:available|guaranteed|within|policy))\b)",
    re.IGNORECASE,
)
PLACEHOLDER_COPY_RE = re.compile(
    r"\b(?:lorem\s+ipsum|TBD|TODO:|FIXME|placeholder\s+text|coming\s+soon)\b",
    re.IGNORECASE,
)

BUTTON_TAG_RE = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.IGNORECASE | re.DOTALL)
ANCHOR_TAG_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.IGNORECASE | re.DOTALL)
CTA_LABEL_RE = re.compile(r"\b(?:pay|checkout|check\s*out|place\s+order|complete\s+(?:order|purchase)|buy\s+now|submit\s+order)\b", re.IGNORECASE)
STATIC_DISABLED_RE = re.compile(r"""(?<![a-zA-Z0-9_-])disabled(?:\s*=\s*["'](?:disabled|true|)["']|\s*=\s*\{\s*true\s*\})?(?=[\s/>])""", re.IGNORECASE)
DYNAMIC_DISABLED_RE = re.compile(r"""disabled\s*=\s*\{(?!\s*true\s*\})[^}]+\}""", re.IGNORECASE)
DEAD_HREF_RE = re.compile(r"""href\s*=\s*(?:["'](?:\s*|\s*#\s*|javascript\s*:\s*void\s*\(\s*0\s*\)\s*;?)["'])""", re.IGNORECASE)
ARIA_LABEL_RE = re.compile(r"""aria-label\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    line: int
    message: str
    suggestion: str
    evidence: Dict[str, Any] = field(default_factory=dict)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only e-commerce checkout template auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        help="Path to a checkout template file or directory containing .html/.htm/.jsx/.tsx files.",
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
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _visible_text(snippet: str) -> str:
    return re.sub(r"\s+", " ", HTML_TAG_STRIP_RE.sub(" ", snippet)).strip()


def discover_templates(target: Path) -> List[Path]:
    if not target.exists():
        raise ValueError(f"Target path does not exist: {target}")
    if target.is_file():
        if target.suffix.lower() not in TEMPLATE_EXTENSIONS:
            raise ValueError(
                f"Unsupported template extension '{target.suffix}' (expected: {', '.join(sorted(TEMPLATE_EXTENSIONS))})"
            )
        return [target]

    files: List[Path] = []
    for path in sorted(target.rglob("*")):
        if any(part in IGNORED_DIRS for part in path.relative_to(target).parts):
            continue
        if path.is_file() and path.suffix.lower() in TEMPLATE_EXTENSIONS:
            files.append(path)
    if not files:
        raise ValueError(f"No template files ({', '.join(sorted(TEMPLATE_EXTENSIONS))}) found under: {target}")
    return files


def audit_template(file_path: Path, display_path: str) -> List[Finding]:
    text = file_path.read_text(encoding="utf-8-sig", errors="replace")
    findings: List[Finding] = []

    # 1. Inspect <input> elements
    for match in INPUT_TAG_RE.finditer(text):
        tag = match.group(0)
        start = match.start()
        end = match.end()
        line = _line_of(text, start)

        # Pre-checked dark-pattern checkboxes
        if CHECKBOX_TYPE_RE.search(tag) and CHECKED_ATTR_RE.search(tag) and not CHECKED_FALSE_RE.search(tag):
            context_window = text[max(0, start - 140): min(len(text), end + 180)]
            if DARK_PATTERN_TERM_RE.search(context_window) and not BENIGN_CHECKBOX_RE.search(context_window):
                term = DARK_PATTERN_TERM_RE.search(context_window)
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PRECHECKED_DARK_PATTERN",
                        file=display_path,
                        line=line,
                        message=(
                            f"Pre-checked checkbox appears tied to opt-in/add-on '{term.group(0) if term else 'add-on'}'."
                        ),
                        suggestion="Remove default checked/defaultChecked so shoppers actively opt in.",
                        evidence={"tag": tag[:160]},
                    )
                )

        # Paste disabled
        if PASTE_BLOCK_RE.search(tag):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PASTE_DISABLED",
                    file=display_path,
                    line=line,
                    message="Checkout input disables paste events, breaking password and card managers.",
                    suggestion="Remove onpaste/onPaste handlers that block pasting.",
                    evidence={"tag": tag[:160]},
                )
            )

        # autocomplete="off"
        if AUTOCOMPLETE_OFF_RE.search(tag):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="AUTOCOMPLETE_BLOCKED",
                    file=display_path,
                    line=line,
                    message="Input explicitly disables autocomplete/autofill on checkout field.",
                    suggestion="Replace autocomplete='off' with the appropriate standard autofill token.",
                    evidence={"tag": tag[:160]},
                )
            )
        elif not AUTOCOMPLETE_PRESENT_RE.search(tag) and not CHECKBOX_TYPE_RE.search(tag):
            for field_re, token in FIELD_AUTOCOMPLETE_RULES:
                if field_re.search(tag):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="MISSING_AUTOCOMPLETE",
                            file=display_path,
                            line=line,
                            message=f"Checkout input is missing standard autocomplete='{token}'.",
                            suggestion=f"Add autocomplete=\"{token}\" (or autoComplete=\"{token}\" in JSX).",
                            evidence={"expected_token": token, "tag": tag[:160]},
                        )
                    )
                    break

    # 2. Form/wrapper-level paste or autocomplete blockers outside <input> tags
    for match in PASTE_BLOCK_RE.finditer(text):
        snippet = text[max(0, match.start() - 20): match.end() + 10]
        if "<input" not in text[max(0, match.start() - 160): match.start()].lower():
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PASTE_DISABLED",
                    file=display_path,
                    line=_line_of(text, match.start()),
                    message="Element disables paste inside checkout template.",
                    suggestion="Remove paste-blocking event handlers.",
                    evidence={"snippet": snippet.strip()[:160]},
                )
            )

    # 3. Missing order total / summary
    if not ORDER_TOTAL_RE.search(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_ORDER_TOTAL",
                file=display_path,
                line=1,
                message="No order total or order summary display detected in checkout template.",
                suggestion="Render a clear Order Summary with itemized amounts and final total before payment.",
            )
        )

    # 4. Missing price/currency indicator
    if not PRICE_CURRENCY_RE.search(text):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_PRICE_CURRENCY",
                file=display_path,
                line=1,
                message="No explicit currency symbol or ISO-4217 currency code detected.",
                suggestion="Display prices with clear currency symbols or ISO codes (e.g., $49.00 USD).",
            )
        )

    # 5. Missing shipping/return/refund disclosure
    if not DISCLOSURE_RE.search(text):
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DISCLOSURE",
                file=display_path,
                line=1,
                message="No shipping, return, or refund disclosure link/text found before payment.",
                suggestion="Add visible shipping, return, and refund policy links adjacent to the checkout action.",
            )
        )

    # 6. Placeholder copy
    for match in PLACEHOLDER_COPY_RE.finditer(text):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="PLACEHOLDER_COPY",
                file=display_path,
                line=_line_of(text, match.start()),
                message=f"Placeholder copy detected: '{match.group(0)}'.",
                suggestion="Replace draft placeholder text with finalized customer-facing copy.",
                evidence={"match": match.group(0)},
            )
        )

    # 7. Broken / placeholder submit controls
    for match in BUTTON_TAG_RE.finditer(text):
        attrs = match.group(1)
        inner = match.group(2)
        label = _visible_text(inner)
        aria = ARIA_LABEL_RE.search(attrs)
        effective_label = label or (aria.group(1).strip() if aria else "")
        line = _line_of(text, match.start())
        is_submit = bool(re.search(r"""type\s*=\s*["']submit["']""", attrs, re.IGNORECASE))
        is_cta = is_submit or bool(CTA_LABEL_RE.search(effective_label))

        if is_cta and not effective_label:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="BROKEN_SUBMIT_CONTROL",
                    file=display_path,
                    line=line,
                    message="Checkout submit button has no visible label or aria-label.",
                    suggestion="Provide a clear verb-first label such as 'Place order' or 'Pay now'.",
                )
            )
        if is_cta and STATIC_DISABLED_RE.search(attrs) and not DYNAMIC_DISABLED_RE.search(attrs):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="BROKEN_SUBMIT_CONTROL",
                    file=display_path,
                    line=line,
                    message=f"Checkout submit button '{effective_label or 'submit'}' is statically disabled.",
                    suggestion="Remove static disabled attribute or bind it to live validation/submission state.",
                    evidence={"label": effective_label},
                )
            )

    for match in ANCHOR_TAG_RE.finditer(text):
        attrs = match.group(1)
        inner = match.group(2)
        label = _visible_text(inner)
        if CTA_LABEL_RE.search(label) and DEAD_HREF_RE.search(attrs):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="BROKEN_SUBMIT_CONTROL",
                    file=display_path,
                    line=_line_of(text, match.start()),
                    message=f"Checkout CTA link '{label}' uses a dead placeholder href.",
                    suggestion="Replace dead anchor with a real route or form <button type='submit'>.",
                    evidence={"label": label},
                )
            )

    return findings


def render_text(report: Dict[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        f"Verdict: {report['verdict']} (dry_run={report['dry_run']})",
        (
            f"Counts: files={counts['files']} | critical={counts['critical']} | "
            f"moderate={counts['moderate']} | minor={counts['minor']}"
        ),
    ]
    if not report["findings"]:
        lines.append("Findings: none")
        return "\n".join(lines)
    lines.append("Findings:")
    for f in report["findings"]:
        lines.append(
            f"  [{f['severity']}] {f['code']} {f['file']}:{f['line']}: {f['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    try:
        files = discover_templates(target)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    all_findings: List[Finding] = []
    base = target if target.is_dir() else target.parent
    for file_path in files:
        try:
            rel = str(file_path.relative_to(base)).replace("\\", "/")
        except ValueError:
            rel = file_path.name
        all_findings.extend(audit_template(file_path, rel))

    all_findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.file, f.line, f.code))
    critical = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")
    verdict = "NEEDS-FIXES" if (critical > 0 or moderate > 0) else "SHIP-READY"

    report: Dict[str, Any] = {
        "target": str(target),
        "dry_run": args.dry_run,
        "verdict": verdict,
        "counts": {
            "files": len(files),
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in all_findings],
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run or critical == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
