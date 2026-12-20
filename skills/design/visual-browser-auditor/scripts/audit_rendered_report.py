#!/usr/bin/env python3
"""Offline validator for visual-audit-receipt.json artifacts.

Strictly offline Python 3.10+ stdlib only (argparse, json, pathlib, sys).
Zero network, subprocess, browser, or environment access.

Exit codes:
  0 = PASS (or dry-run plan completed without blockers)
  1 = FAIL (one or more blocking defects or unverified run)
  2 = Usage or I/O error
"""

import argparse
import json
import sys
from pathlib import Path


def parse_csv(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def validate_receipt(
    receipt: object,
    required_viewports: list[str],
    required_themes: list[str],
) -> dict:
    blockers: list[dict] = []
    capture_summaries: list[dict] = []

    if not isinstance(receipt, dict):
        return {
            "status": "FAIL",
            "blocker_count": 1,
            "blockers": [
                {
                    "code": "INVALID_SCHEMA",
                    "scope": "receipt",
                    "message": "Receipt root must be a JSON object.",
                }
            ],
            "required_viewports": required_viewports,
            "required_themes": required_themes,
            "captures_checked": 0,
            "captures": [],
        }

    receipt_status = str(receipt.get("status", "")).upper()
    if receipt_status == "UNVERIFIED-LOCAL-RUN":
        install_cmd = receipt.get(
            "install_command",
            "pip install playwright && python -m playwright install chromium",
        )
        blockers.append(
            {
                "code": "UNVERIFIED_LOCAL_RUN",
                "scope": "receipt",
                "message": (
                    "[UNVERIFIED-LOCAL-RUN] Browser runner was unavailable. "
                    f"Install with: {install_cmd}"
                ),
            }
        )

    for top_err_key, code in (
        ("console_errors", "CONSOLE_ERROR"),
        ("page_errors", "PAGE_ERROR"),
    ):
        top_errs = receipt.get(top_err_key)
        if isinstance(top_errs, list) and len(top_errs) > 0:
            blockers.append(
                {
                    "code": code,
                    "scope": "receipt",
                    "message": f"Top-level {top_err_key} contains {len(top_errs)} error(s).",
                }
            )

    captures = receipt.get("captures")
    if not isinstance(captures, list):
        blockers.append(
            {
                "code": "MISSING_CAPTURES",
                "scope": "receipt",
                "message": "Receipt must contain a 'captures' array.",
            }
        )
        captures = []

    seen_pairs: set[tuple[str, str]] = set()
    for idx, cap in enumerate(captures):
        if not isinstance(cap, dict):
            blockers.append(
                {
                    "code": "INVALID_CAPTURE",
                    "scope": f"captures[{idx}]",
                    "message": "Each capture entry must be a JSON object.",
                }
            )
            continue

        viewport = str(cap.get("viewport", "")).strip()
        theme = str(cap.get("theme", "")).strip()
        scope = f"{viewport or 'unknown'}:{theme or 'unknown'}"
        if viewport and theme:
            seen_pairs.add((viewport, theme))

        cap_blockers: list[str] = []

        console_errors = cap.get("console_errors")
        if not isinstance(console_errors, list):
            cap_blockers.append("missing console_errors list")
            blockers.append(
                {
                    "code": "MISSING_FIELD",
                    "scope": scope,
                    "message": "Capture is missing 'console_errors' list.",
                }
            )
        elif len(console_errors) > 0:
            cap_blockers.append(f"{len(console_errors)} console error(s)")
            blockers.append(
                {
                    "code": "CONSOLE_ERROR",
                    "scope": scope,
                    "message": f"{len(console_errors)} console error(s): {console_errors[0]}",
                }
            )

        page_errors = cap.get("page_errors")
        if not isinstance(page_errors, list):
            cap_blockers.append("missing page_errors list")
            blockers.append(
                {
                    "code": "MISSING_FIELD",
                    "scope": scope,
                    "message": "Capture is missing 'page_errors' list.",
                }
            )
        elif len(page_errors) > 0:
            cap_blockers.append(f"{len(page_errors)} page error(s)")
            blockers.append(
                {
                    "code": "PAGE_ERROR",
                    "scope": scope,
                    "message": f"{len(page_errors)} uncaught page error(s): {page_errors[0]}",
                }
            )

        overflow_flag = cap.get("horizontal_overflow")
        scroll_width = cap.get("scroll_width")
        client_width = cap.get("client_width")
        width_overflow = (
            isinstance(scroll_width, (int, float))
            and isinstance(client_width, (int, float))
            and not isinstance(scroll_width, bool)
            and not isinstance(client_width, bool)
            and scroll_width > client_width
        )
        if overflow_flag is True or width_overflow:
            detail = (
                f"scroll_width={scroll_width} > client_width={client_width}"
                if width_overflow
                else "horizontal_overflow=true"
            )
            cap_blockers.append(f"horizontal overflow ({detail})")
            blockers.append(
                {
                    "code": "HORIZONTAL_OVERFLOW",
                    "scope": scope,
                    "message": f"Horizontal overflow detected: {detail}.",
                }
            )
        elif overflow_flag is None and not (
            isinstance(scroll_width, (int, float))
            and isinstance(client_width, (int, float))
        ):
            cap_blockers.append("missing overflow metrics")
            blockers.append(
                {
                    "code": "MISSING_FIELD",
                    "scope": scope,
                    "message": "Capture must include horizontal_overflow or scroll_width/client_width.",
                }
            )

        for metric_key, code, label in (
            ("broken_images", "BROKEN_IMAGE", "broken image(s)"),
            ("failed_fonts", "FAILED_FONT", "failed font load(s)"),
            (
                "missing_aria_or_alt",
                "MISSING_ARIA_OR_ALT",
                "missing required accessibility attribute(s)",
            ),
        ):
            val = cap.get(metric_key)
            if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                cap_blockers.append(f"invalid {metric_key}")
                blockers.append(
                    {
                        "code": "MISSING_FIELD",
                        "scope": scope,
                        "message": f"Capture must include non-negative integer '{metric_key}'.",
                    }
                )
            elif val > 0:
                cap_blockers.append(f"{val} {label}")
                blockers.append(
                    {
                        "code": code,
                        "scope": scope,
                        "message": f"Detected {val} {label}.",
                    }
                )

        capture_summaries.append(
            {
                "viewport": viewport,
                "theme": theme,
                "status": "FAIL" if cap_blockers else "PASS",
                "issues": cap_blockers,
            }
        )

    for vp in required_viewports:
        for th in required_themes:
            if (vp, th) not in seen_pairs:
                blockers.append(
                    {
                        "code": "MISSING_COVERAGE",
                        "scope": f"{vp}:{th}",
                        "message": f"Missing required capture for viewport={vp}, theme={th}.",
                    }
                )

    if receipt_status == "FAIL" and not blockers:
        blockers.append(
            {
                "code": "RECEIPT_FAILED",
                "scope": "receipt",
                "message": "Receipt status is FAIL.",
            }
        )

    overall = "UNVERIFIED-LOCAL-RUN" if receipt_status == "UNVERIFIED-LOCAL-RUN" else (
        "PASS" if not blockers else "FAIL"
    )
    return {
        "status": overall,
        "blocker_count": len(blockers),
        "blockers": blockers,
        "required_viewports": required_viewports,
        "required_themes": required_themes,
        "captures_checked": len(captures),
        "captures": capture_summaries,
    }


def render_text(report: dict) -> str:
    lines = [
        f"STATUS: {report['status']}",
        f"REQUIRED_VIEWPORTS: {', '.join(report['required_viewports'])}",
        f"REQUIRED_THEMES: {', '.join(report['required_themes'])}",
    ]
    if report.get("dry_run"):
        lines.append("MODE: dry-run")
    if "checks" in report:
        lines.append("CHECKS: " + ", ".join(report["checks"]))
    if "blocker_count" in report:
        lines.append(
            f"CAPTURES_CHECKED: {report['captures_checked']} | BLOCKERS: {report['blocker_count']}"
        )
        for item in report.get("blockers", []):
            lines.append(f"- [{item['code']}] ({item['scope']}) {item['message']}")
    if report.get("message"):
        lines.append(report["message"])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline validator for visual-audit-receipt.json."
    )
    parser.add_argument(
        "--receipt",
        default=None,
        help="Path to visual-audit-receipt.json.",
    )
    parser.add_argument(
        "--require-themes",
        default="dark,light",
        help="Comma-separated list of required themes (default: dark,light).",
    )
    parser.add_argument(
        "--require-viewports",
        default="1440x900,390x844",
        help="Comma-separated list of required viewports (default: 1440x900,390x844).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print validation plan or validate an existing receipt cleanly.",
    )
    return parser


def emit(report: dict, fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    required_themes = parse_csv(args.require_themes)
    required_viewports = parse_csv(args.require_viewports)

    if not required_themes or not required_viewports:
        print("ERROR: --require-themes and --require-viewports must be non-empty.", file=sys.stderr)
        return 2

    checks = [
        "capture_coverage",
        "console_errors==0",
        "page_errors==0",
        "horizontal_overflow==false",
        "scroll_width<=client_width",
        "broken_images==0",
        "failed_fonts==0",
        "missing_aria_or_alt==0",
    ]

    if args.dry_run and not args.receipt:
        plan = {
            "status": "DRY-RUN",
            "dry_run": True,
            "receipt": None,
            "required_viewports": required_viewports,
            "required_themes": required_themes,
            "expected_pairs": [
                f"{vp}:{th}" for vp in required_viewports for th in required_themes
            ],
            "checks": checks,
            "message": "Dry-run plan only; no receipt provided.",
        }
        emit(plan, args.format)
        return 0

    if not args.receipt:
        print("ERROR: --receipt is required unless --dry-run is specified.", file=sys.stderr)
        return 2

    receipt_path = Path(args.receipt)
    if not receipt_path.is_file():
        if args.dry_run:
            plan = {
                "status": "DRY-RUN",
                "dry_run": True,
                "receipt": str(receipt_path),
                "required_viewports": required_viewports,
                "required_themes": required_themes,
                "expected_pairs": [
                    f"{vp}:{th}" for vp in required_viewports for th in required_themes
                ],
                "checks": checks,
                "message": "Dry-run plan only; receipt file does not exist yet.",
            }
            emit(plan, args.format)
            return 0
        print(f"ERROR: Receipt file not found: {receipt_path}", file=sys.stderr)
        return 2

    try:
        raw_text = receipt_path.read_text(encoding="utf-8")
        receipt_data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        report = {
            "status": "FAIL",
            "blocker_count": 1,
            "blockers": [
                {
                    "code": "INVALID_JSON",
                    "scope": str(receipt_path),
                    "message": f"Failed to parse receipt JSON: {exc}",
                }
            ],
            "required_viewports": required_viewports,
            "required_themes": required_themes,
            "captures_checked": 0,
            "captures": [],
        }
        emit(report, args.format)
        return 1

    report = validate_receipt(receipt_data, required_viewports, required_themes)
    report["receipt"] = str(receipt_path)
    if args.dry_run:
        report["dry_run"] = True
        report["checks"] = checks
    emit(report, args.format)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
