#!/usr/bin/env python3
"""Deterministic, offline, read-only i18n JSON locale bundle auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Compares secondary locale *.json files in a directory against --base-locale (default: en):
  - Invalid JSON syntax or non-object root payload (CRITICAL)
  - Missing keys in secondary locales vs base locale (CRITICAL)
  - Extra orphan keys not present in base locale (MODERATE)
  - Empty or whitespace-only string translations (CRITICAL)
  - Interpolation variable mismatches ({var}, {{var}}, %s, %d) (CRITICAL)
  - Inline HTML tag mismatches vs base locale (CRITICAL)
  - Identical untranslated long strings >= --min-untranslated-len (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing directory, or missing base locale file
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

DOUBLE_BRACE_RE = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}")
SINGLE_BRACE_RE = re.compile(r"\{\s*([A-Za-z0-9_.-]+)\s*\}")
PRINTF_RE = re.compile(r"(?<!%)(%[sd])")
HTML_TAG_RE = re.compile(r"<\s*(/?)\s*([A-Za-z][A-Za-z0-9]*)\b[^>]*?(/?)\s*>")
VOID_HTML_TAGS = {"br", "hr", "img", "input", "meta", "link", "wbr"}


@dataclass
class Finding:
    severity: str
    code: str
    locale: str
    key: str
    path: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only i18n JSON locale bundle auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Directory containing locale *.json files (default: current directory).",
    )
    parser.add_argument(
        "--base-locale",
        default="en",
        help="Base locale stem to compare against (default: en).",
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
        "--min-untranslated-len",
        type=int,
        default=20,
        help="Minimum string length to flag identical untranslated values (default: 20).",
    )
    return parser.parse_args(argv)


def flatten_mapping(obj: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    flat: Dict[str, Any] = {}
    for key, value in obj.items():
        full_key = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            nested = flatten_mapping(value, full_key)
            if not nested:
                flat[full_key] = {}
            else:
                flat.update(nested)
        else:
            flat[full_key] = value
    return flat


def extract_placeholders(text: str) -> Counter:
    tokens: Counter = Counter()
    masked_parts: List[str] = []
    last = 0
    for match in DOUBLE_BRACE_RE.finditer(text):
        tokens[f"{{{{{match.group(1)}}}}}"] += 1
        masked_parts.append(text[last : match.start()])
        masked_parts.append(" " * (match.end() - match.start()))
        last = match.end()
    masked_parts.append(text[last:])
    masked = "".join(masked_parts)

    for match in SINGLE_BRACE_RE.finditer(masked):
        tokens[f"{{{match.group(1)}}}"] += 1
    for match in PRINTF_RE.finditer(masked):
        tokens[match.group(1)] += 1
    return tokens


def extract_html_tag_signature(text: str) -> Tuple[Counter, List[str]]:
    """Return (tag_counts, balance_errors)."""
    counts: Counter = Counter()
    stack: List[str] = []
    errors: List[str] = []
    for match in HTML_TAG_RE.finditer(text):
        is_close = match.group(1) == "/"
        tag = match.group(2).lower()
        is_self_close = match.group(3) == "/" or tag in VOID_HTML_TAGS
        if is_close:
            counts[f"</{tag}>"] += 1
            if not stack or stack[-1] != tag:
                errors.append(f"unexpected closing </{tag}>")
            else:
                stack.pop()
        elif is_self_close:
            counts[f"<{tag}/>"] += 1
        else:
            counts[f"<{tag}>"] += 1
            stack.append(tag)
    for unclosed in stack:
        errors.append(f"unclosed <{unclosed}>")
    return counts, errors


def load_locale_file(path: Path, locale: str) -> Tuple[Dict[str, Any] | None, Finding | None]:
    try:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, Finding(
            severity="CRITICAL",
            code="INVALID_JSON",
            locale=locale,
            key="<file>",
            path=path.name,
            message=f"Unable to decode locale file as UTF-8: {exc}",
            suggestion="Save the locale bundle as valid UTF-8 JSON without BOM.",
        )

    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, Finding(
            severity="CRITICAL",
            code="INVALID_JSON",
            locale=locale,
            key="<file>",
            path=path.name,
            message=f"Invalid JSON syntax at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            suggestion="Fix JSON syntax errors and re-run the locale bundle audit.",
        )

    if not isinstance(parsed, dict):
        return None, Finding(
            severity="CRITICAL",
            code="INVALID_JSON",
            locale=locale,
            key="<file>",
            path=path.name,
            message=f"Locale bundle root must be a JSON object, got {type(parsed).__name__}.",
            suggestion="Wrap translation key-value pairs in a top-level JSON object.",
        )

    return flatten_mapping(parsed), None


def format_counter(counter: Counter) -> str:
    items = sorted(counter.elements())
    return ", ".join(items) if items else "(none)"


def audit_locales(
    target_dir: Path,
    base_locale: str,
    min_untranslated_len: int,
    dry_run: bool,
) -> Tuple[Dict[str, object] | None, str | None]:
    json_files = sorted(
        p for p in target_dir.iterdir() if p.is_file() and p.suffix.lower() == ".json"
    )
    if not json_files:
        return None, f"error: no locale .json files found in {target_dir}"

    locale_map = {p.stem: p for p in json_files}
    if base_locale not in locale_map:
        return (
            None,
            f"error: base locale '{base_locale}.json' not found in {target_dir} "
            f"(available: {', '.join(sorted(locale_map))})",
        )

    findings: List[Finding] = []
    base_data, base_err = load_locale_file(locale_map[base_locale], base_locale)
    if base_err is not None or base_data is None:
        if base_err is not None:
            findings.append(base_err)
        return (
            {
                "status": "critical",
                "dry_run": dry_run,
                "target": target_dir.as_posix(),
                "base_locale": base_locale,
                "locales_audited": sorted(locale_map),
                "summary": {
                    "locales_count": len(locale_map),
                    "base_keys": 0,
                    "total_findings": len(findings),
                    "critical": len(findings),
                    "moderate": 0,
                    "minor": 0,
                },
                "findings": [asdict(item) for item in findings],
                "exit_code": 0 if dry_run else 1,
            },
            None,
        )

    base_keys = set(base_data.keys())
    secondary_locales = [loc for loc in sorted(locale_map) if loc != base_locale]

    for locale in secondary_locales:
        loc_path = locale_map[locale]
        loc_data, loc_err = load_locale_file(loc_path, locale)
        if loc_err is not None or loc_data is None:
            if loc_err is not None:
                findings.append(loc_err)
            continue

        loc_keys = set(loc_data.keys())

        for key in sorted(base_keys - loc_keys):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_LOCALE_KEY",
                    locale=locale,
                    key=key,
                    path=loc_path.name,
                    message=f"Key '{key}' exists in '{base_locale}' but is missing in '{locale}'.",
                    suggestion=f"Add a reviewed translation for '{key}' in {loc_path.name}.",
                )
            )

        for key in sorted(loc_keys - base_keys):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXTRA_ORPHAN_KEY",
                    locale=locale,
                    key=key,
                    path=loc_path.name,
                    message=f"Key '{key}' exists in '{locale}' but not in base locale '{base_locale}'.",
                    suggestion="Confirm via codebase search whether this key is still referenced before removing.",
                )
            )

        for key in sorted(base_keys & loc_keys):
            base_val = base_data[key]
            loc_val = loc_data[key]
            if not isinstance(base_val, str) or not isinstance(loc_val, str):
                continue

            if base_val.strip() and not loc_val.strip():
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="EMPTY_TRANSLATION",
                        locale=locale,
                        key=key,
                        path=loc_path.name,
                        message=f"Translation for '{key}' is empty or whitespace-only in '{locale}'.",
                        suggestion=f"Provide a non-empty translation for '{key}' matching '{base_locale}'.",
                    )
                )
                continue

            base_ph = extract_placeholders(base_val)
            loc_ph = extract_placeholders(loc_val)
            if base_ph != loc_ph:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PLACEHOLDER_MISMATCH",
                        locale=locale,
                        key=key,
                        path=loc_path.name,
                        message=(
                            f"Placeholder mismatch for '{key}': base=[{format_counter(base_ph)}] "
                            f"vs {locale}=[{format_counter(loc_ph)}]."
                        ),
                        suggestion="Preserve exact interpolation placeholder names and counts from the base locale.",
                    )
                )

            base_tags, _ = extract_html_tag_signature(base_val)
            loc_tags, loc_tag_errors = extract_html_tag_signature(loc_val)
            if base_tags != loc_tags or loc_tag_errors:
                detail = "; ".join(loc_tag_errors) if loc_tag_errors else (
                    f"base=[{format_counter(base_tags)}] vs {locale}=[{format_counter(loc_tags)}]"
                )
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="HTML_TAG_MISMATCH",
                        locale=locale,
                        key=key,
                        path=loc_path.name,
                        message=f"Inline HTML tag mismatch for '{key}': {detail}.",
                        suggestion="Match inline HTML tags and nesting with the base locale string.",
                    )
                )

            if (
                loc_val == base_val
                and len(base_val.strip()) >= min_untranslated_len
            ):
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="UNTRANSLATED_LONG_STRING",
                        locale=locale,
                        key=key,
                        path=loc_path.name,
                        message=(
                            f"Value for '{key}' ({len(base_val.strip())} chars) is identical to "
                            f"base locale '{base_locale}'."
                        ),
                        suggestion="Verify whether this string should be translated or kept per glossary rules.",
                    )
                )

    findings.sort(
        key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.locale, item.code, item.key)
    )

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

    return (
        {
            "status": status,
            "dry_run": dry_run,
            "target": target_dir.as_posix(),
            "base_locale": base_locale,
            "locales_audited": sorted(locale_map),
            "min_untranslated_len": min_untranslated_len,
            "summary": {
                "locales_count": len(locale_map),
                "base_keys": len(base_keys),
                "total_findings": len(findings),
                "critical": counts["CRITICAL"],
                "moderate": counts["MODERATE"],
                "minor": counts["MINOR"],
            },
            "findings": [asdict(item) for item in findings],
            "exit_code": exit_code,
        },
        None,
    )


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"i18n Localization Bundle Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Base: {report['base_locale']} | Locales: {', '.join(report['locales_audited'])}"
        ),
        (
            f"Keys (base): {summary['base_keys']} | Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['locale']} | "
                f"{item['key']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.min_untranslated_len < 1:
        sys.stderr.write("error: --min-untranslated-len must be >= 1\n")
        return 2

    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(
            f"error: target directory does not exist or is not a directory: {args.target_dir}\n"
        )
        return 2

    report, err = audit_locales(
        target_dir=target_dir,
        base_locale=args.base_locale,
        min_untranslated_len=args.min_untranslated_len,
        dry_run=args.dry_run,
    )
    if err is not None or report is None:
        sys.stderr.write(f"{err}\n")
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
