#!/usr/bin/env python3
"""Deterministic verifier for ethical, zero-CLS developer monetization slots.

Zero external dependencies (Python 3.10+ stdlib only).

Checks:
  1. spec/monetization.json stage schema (sponsor_direct / ethical_ads),
     enabled booleans, disclosure labels ("Sponsored" / "Sponsor"),
     CLS reservation (reserved_height_px or aspect_ratio), fallback_copy,
     and allow_third_party_scripts == False when a stage is disabled.
  2. site/styles.css fixed-height / min-height / aspect-ratio reservations
     on declared slot classes and non-mixing with Gate 7 badge selectors.
  3. site/index.html absence of disallowed external ad/tracker scripts
     (googlesyndication, doubleclick, googletagmanager, and ethicalads.io
     when ethical_ads is disabled) and zero class overlap between sponsor
     slot classes and Gate 7 verification badge classes (verified,
     status-pill, gate7).

Exit codes:
  0 = PASS (or --dry-run preview)
  1 = FAIL (one or more compliance blockers found)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_STAGES = ("sponsor_direct", "ethical_ads")
ALLOWED_DISCLOSURES = {"Sponsored", "Sponsor"}
DEFAULT_SLOT_CLASSES = ("sponsor-slot", "ethical-ad-slot", "ad-slot")
GATE7_BADGE_CLASSES = ("verified", "status-pill", "gate7")
ALWAYS_BANNED_TRACKERS = (
    "googlesyndication",
    "doubleclick",
    "googletagmanager",
)
ETHICAL_AD_HOST = "ethicalads.io"
ASPECT_RATIO_RE = re.compile(r"^\s*\d+(?:\.\d+)?\s*(?:/\s*\d+(?:\.\d+)?)?\s*$")
CSS_BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.DOTALL)
CLS_PROP_RE = re.compile(r"\b(height|min-height|aspect-ratio)\s*:\s*([^;]+)", re.IGNORECASE)
CLASS_ATTR_RE = re.compile(r"""class\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
SCRIPT_SRC_RE = re.compile(
    r"""<script[^>]*\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    re.IGNORECASE,
)


def make_check(name: str, target: str, status: str, evidence: str) -> dict[str, str]:
    return {
        "check": name,
        "target": target,
        "status": status,
        "evidence": evidence,
    }


def extract_stages(config: dict[str, Any]) -> dict[str, Any]:
    raw_stages = config.get("stages")
    if isinstance(raw_stages, dict):
        return raw_stages
    return {k: v for k, v in config.items() if k in ALLOWED_STAGES and isinstance(v, dict)}


def collect_slot_classes(stages: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for stage_data in stages.values():
        if not isinstance(stage_data, dict):
            continue
        single = stage_data.get("slot_class")
        if isinstance(single, str) and single.strip():
            found.append(single.strip().lstrip("."))
        many = stage_data.get("slot_classes")
        if isinstance(many, list):
            for entry in many:
                if isinstance(entry, str) and entry.strip():
                    found.append(entry.strip().lstrip("."))
    if not found:
        return list(DEFAULT_SLOT_CLASSES)
    return list(dict.fromkeys(found))


def validate_config(config_path: Path) -> tuple[list[dict[str, str]], dict[str, Any], bool]:
    checks: list[dict[str, str]] = []
    if not config_path.is_file():
        checks.append(
            make_check(
                "config_exists",
                str(config_path),
                "FAIL",
                "Monetization config file is missing.",
            )
        )
        return checks, {}, False

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        checks.append(
            make_check(
                "config_json",
                str(config_path),
                "FAIL",
                f"Unable to parse config JSON: {exc}",
            )
        )
        return checks, {}, False

    if not isinstance(config, dict):
        checks.append(
            make_check("config_root", str(config_path), "FAIL", "Config root must be a JSON object.")
        )
        return checks, {}, False

    stages = extract_stages(config)
    if not stages:
        checks.append(
            make_check(
                "stages_present",
                str(config_path),
                "FAIL",
                "Config must declare at least one stage: sponsor_direct or ethical_ads.",
            )
        )
        return checks, {}, False

    ethical_enabled = False
    for stage_name, stage_data in stages.items():
        if stage_name not in ALLOWED_STAGES:
            checks.append(
                make_check(
                    "stage_name",
                    stage_name,
                    "FAIL",
                    f"Unknown stage '{stage_name}'; expected one of {', '.join(ALLOWED_STAGES)}.",
                )
            )
            continue
        if not isinstance(stage_data, dict):
            checks.append(
                make_check("stage_object", stage_name, "FAIL", "Stage configuration must be an object.")
            )
            continue

        enabled = stage_data.get("enabled")
        if not isinstance(enabled, bool):
            checks.append(
                make_check("stage_enabled_bool", stage_name, "FAIL", "'enabled' must be a boolean.")
            )
            enabled = False
        else:
            checks.append(
                make_check("stage_enabled_bool", stage_name, "PASS", f"enabled={str(enabled).lower()}")
            )
            if stage_name == "ethical_ads" and enabled:
                ethical_enabled = True

        allow_scripts = stage_data.get("allow_third_party_scripts")
        if not isinstance(allow_scripts, bool):
            checks.append(
                make_check(
                    "third_party_script_flag",
                    stage_name,
                    "FAIL",
                    "'allow_third_party_scripts' must be a boolean.",
                )
            )
        elif not enabled and allow_scripts:
            checks.append(
                make_check(
                    "disabled_stage_scripts",
                    stage_name,
                    "FAIL",
                    "allow_third_party_scripts must be false when stage is disabled.",
                )
            )
        else:
            checks.append(
                make_check(
                    "disabled_stage_scripts",
                    stage_name,
                    "PASS",
                    f"allow_third_party_scripts={str(allow_scripts).lower()}",
                )
            )

        disclosure = stage_data.get("disclosure_label")
        if disclosure not in ALLOWED_DISCLOSURES:
            checks.append(
                make_check(
                    "disclosure_label",
                    stage_name,
                    "FAIL",
                    "disclosure_label must be 'Sponsored' or 'Sponsor'.",
                )
            )
        else:
            checks.append(
                make_check("disclosure_label", stage_name, "PASS", f"label='{disclosure}'")
            )

        fallback_copy = stage_data.get("fallback_copy")
        if not isinstance(fallback_copy, str) or not fallback_copy.strip():
            checks.append(
                make_check(
                    "fallback_copy",
                    stage_name,
                    "FAIL",
                    "fallback_copy must be a non-empty string.",
                )
            )
        else:
            checks.append(
                make_check("fallback_copy", stage_name, "PASS", "non-empty fallback copy declared")
            )

        height_px = stage_data.get("reserved_height_px")
        aspect = stage_data.get("aspect_ratio")
        valid_height = isinstance(height_px, (int, float)) and not isinstance(height_px, bool) and height_px > 0
        valid_aspect = isinstance(aspect, str) and bool(ASPECT_RATIO_RE.match(aspect))
        if not (valid_height or valid_aspect):
            checks.append(
                make_check(
                    "cls_config_reservation",
                    stage_name,
                    "FAIL",
                    "Declare positive reserved_height_px or valid aspect_ratio for CLS safety.",
                )
            )
        else:
            geom = f"reserved_height_px={height_px}" if valid_height else f"aspect_ratio={aspect}"
            checks.append(make_check("cls_config_reservation", stage_name, "PASS", geom))

    return checks, stages, ethical_enabled


def validate_css(css_path: Path, slot_classes: list[str]) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    if not css_path.is_file():
        checks.append(
            make_check("css_exists", str(css_path), "FAIL", "Stylesheet styles.css not found.")
        )
        return checks

    css_text = css_path.read_text(encoding="utf-8")
    css_clean = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    blocks = CSS_BLOCK_RE.findall(css_clean)

    matched_any = False
    for slot_cls in slot_classes:
        cls_pat = re.compile(rf"\.{re.escape(slot_cls)}(?![a-zA-Z0-9_-])")
        matching_blocks = [(sel.strip(), body) for sel, body in blocks if cls_pat.search(sel)]
        if not matching_blocks:
            continue
        matched_any = True
        has_cls_prop = False
        mixed_badge: list[str] = []
        for sel, body in matching_blocks:
            if CLS_PROP_RE.search(body):
                has_cls_prop = True
            for badge_cls in GATE7_BADGE_CLASSES:
                if re.search(rf"\.{re.escape(badge_cls)}(?![a-zA-Z0-9_-])", sel):
                    mixed_badge.append(badge_cls)
        if has_cls_prop:
            checks.append(
                make_check(
                    "css_cls_reservation",
                    f".{slot_cls}",
                    "PASS",
                    "Found height/min-height/aspect-ratio declaration.",
                )
            )
        else:
            checks.append(
                make_check(
                    "css_cls_reservation",
                    f".{slot_cls}",
                    "FAIL",
                    f".{slot_cls} lacks height, min-height, or aspect-ratio reservation.",
                )
            )
        if mixed_badge:
            checks.append(
                make_check(
                    "css_badge_isolation",
                    f".{slot_cls}",
                    "FAIL",
                    f"Selector shares rule with Gate 7 class(es): {', '.join(sorted(set(mixed_badge)))}.",
                )
            )
        else:
            checks.append(
                make_check(
                    "css_badge_isolation",
                    f".{slot_cls}",
                    "PASS",
                    "No selector overlap with Gate 7 verification classes.",
                )
            )

    if not matched_any:
        checks.append(
            make_check(
                "css_cls_reservation",
                str(css_path),
                "FAIL",
                f"No CSS rule found for declared slot class(es): {', '.join(slot_classes)}.",
            )
        )
    return checks


def validate_html(
    html_path: Path,
    slot_classes: list[str],
    ethical_enabled: bool,
) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    if not html_path.is_file():
        checks.append(
            make_check("html_exists", str(html_path), "FAIL", "HTML entrypoint index.html not found.")
        )
        return checks

    html_text = html_path.read_text(encoding="utf-8")
    low_html = html_text.lower()

    banned_found: list[str] = []
    for host in ALWAYS_BANNED_TRACKERS:
        if host in low_html:
            banned_found.append(host)
    if not ethical_enabled and ETHICAL_AD_HOST in low_html:
        banned_found.append(f"{ETHICAL_AD_HOST} (ethical_ads disabled)")

    if banned_found:
        checks.append(
            make_check(
                "external_tracker_scripts",
                str(html_path),
                "FAIL",
                f"Disallowed ad/tracker reference(s): {', '.join(banned_found)}.",
            )
        )
    else:
        script_srcs = [next(g for g in m.groups() if g is not None) for m in SCRIPT_SRC_RE.finditer(html_text)]
        checks.append(
            make_check(
                "external_tracker_scripts",
                str(html_path),
                "PASS",
                f"No disallowed trackers found across {len(script_srcs)} external script tag(s).",
            )
        )

    slot_set = set(slot_classes) | set(DEFAULT_SLOT_CLASSES)
    badge_set = set(GATE7_BADGE_CLASSES)
    overlaps: list[str] = []
    for match in CLASS_ATTR_RE.finditer(html_text):
        raw_classes = match.group(1) if match.group(1) is not None else match.group(2)
        tokens = set(raw_classes.split())
        hit_slots = tokens.intersection(slot_set)
        hit_badges = tokens.intersection(badge_set)
        if hit_slots and hit_badges:
            overlaps.append(
                f"slots={sorted(hit_slots)} mixed with badges={sorted(hit_badges)}"
            )

    if overlaps:
        checks.append(
            make_check(
                "html_badge_isolation",
                str(html_path),
                "FAIL",
                "; ".join(overlaps),
            )
        )
    else:
        checks.append(
            make_check(
                "html_badge_isolation",
                str(html_path),
                "PASS",
                "Zero class overlap between monetization slots and Gate 7 badge classes.",
            )
        )

    return checks


def build_dry_run_plan(config_path: Path, site_dir: Path) -> dict[str, Any]:
    return {
        "mode": "dry-run",
        "status": "PLANNED",
        "config": str(config_path),
        "config_exists": config_path.is_file(),
        "site_dir": str(site_dir),
        "site_dir_exists": site_dir.is_dir(),
        "planned_checks": [
            make_check(
                "config_schema",
                str(config_path),
                "PLANNED",
                "Validate sponsor_direct/ethical_ads booleans, disclosure labels, CLS geometry, fallback_copy, and disabled third-party script lock.",
            ),
            make_check(
                "css_cls_reservation",
                str(site_dir / "styles.css"),
                "PLANNED",
                "Assert height, min-height, or aspect-ratio reservation on declared slot classes.",
            ),
            make_check(
                "external_tracker_scripts",
                str(site_dir / "index.html"),
                "PLANNED",
                "Reject googlesyndication, doubleclick, googletagmanager, and ethicalads.io when disabled.",
            ),
            make_check(
                "badge_rank_isolation",
                str(site_dir / "index.html"),
                "PLANNED",
                "Assert zero overlap between sponsor slot classes and Gate 7 classes (verified, status-pill, gate7).",
            ),
        ],
    }


def render_text(payload: dict[str, Any]) -> str:
    lines = [
        f"Monetization slot check: {payload['status']} (mode={payload['mode']})",
        f"Config: {payload['config']}",
        f"Site dir: {payload['site_dir']}",
    ]
    rows = payload.get("checks") or payload.get("planned_checks") or []
    for item in rows:
        lines.append(
            f"- [{item['status']}] {item['check']} ({item['target']}): {item['evidence']}"
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate zero-CLS, disclosure-labeled, tracker-gated monetization slots."
    )
    parser.add_argument(
        "--config",
        default="spec/monetization.json",
        help="Path to monetization JSON config (default: spec/monetization.json).",
    )
    parser.add_argument(
        "--site-dir",
        default="site",
        help="Path to static site directory (default: site).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format: text or json (default: text).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned checks and exit 0 even if config does not exist yet.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    config_path = Path(args.config)
    site_dir = Path(args.site_dir)

    if args.dry_run:
        payload = build_dry_run_plan(config_path, site_dir)
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(render_text(payload))
        return 0

    checks, stages, ethical_enabled = validate_config(config_path)
    slot_classes = collect_slot_classes(stages)
    checks.extend(validate_css(site_dir / "styles.css", slot_classes))
    checks.extend(validate_html(site_dir / "index.html", slot_classes, ethical_enabled))

    failed = sum(1 for item in checks if item["status"] == "FAIL")
    payload = {
        "mode": "verify",
        "status": "PASS" if failed == 0 else "FAIL",
        "config": str(config_path),
        "site_dir": str(site_dir),
        "failed_count": failed,
        "checks": checks,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_text(payload))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
