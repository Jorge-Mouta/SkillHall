#!/usr/bin/env python3
"""Deterministic, offline, read-only mobile app store readiness auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - android:usesCleartextTraffic="true" (CRITICAL)
  - NSAllowsArbitraryLoads true in Info.plist or app.json (CRITICAL)
  - android:debuggable="true" (CRITICAL)
  - Dangerous Android permissions (READ_CONTACTS, ACCESS_BACKGROUND_LOCATION, READ_SMS, etc.) (MODERATE)
  - iOS privacy NS*UsageDescription keys missing non-empty strings (CRITICAL)
  - Exported Android activities/receivers/services lacking permission guards (MODERATE)
  - Missing android:autoVerify="true" on https deep-link intent-filters (MINOR)
  - Non-localhost http:// API endpoints in mobile source code (CRITICAL)
  - Hardcoded production-like key literals in mobile source code (CRITICAL)
  - Unpinned 'any' dependencies in Flutter pubspec.yaml (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-directory target
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".gradle",
    "build",
    "Pods",
    ".dart_tool",
}

SOURCE_SUFFIXES: Set[str] = {".js", ".jsx", ".ts", ".tsx", ".dart"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

DANGEROUS_ANDROID_PERMISSIONS: Set[str] = {
    "READ_CONTACTS",
    "ACCESS_BACKGROUND_LOCATION",
    "READ_SMS",
    "RECEIVE_SMS",
    "SEND_SMS",
    "READ_CALL_LOG",
    "WRITE_CALL_LOG",
    "RECORD_AUDIO",
    "SYSTEM_ALERT_WINDOW",
}

IOS_PRIVACY_KEYS: Set[str] = {
    "NSCameraUsageDescription",
    "NSPhotoLibraryUsageDescription",
    "NSPhotoLibraryAddUsageDescription",
    "NSLocationWhenInUseUsageDescription",
    "NSLocationAlwaysAndWhenInUseUsageDescription",
    "NSLocationAlwaysUsageDescription",
    "NSMicrophoneUsageDescription",
    "NSContactsUsageDescription",
    "NSCalendarsUsageDescription",
    "NSUserTrackingUsageDescription",
    "NSFaceIDUsageDescription",
    "NSBluetoothAlwaysUsageDescription",
}

PLACEHOLDER_STRINGS: Set[str] = {"todo", "tbd", "placeholder", "fixme", "xxx", "n/a", "none"}

LOCAL_OR_SCHEMA_HOST_RE = re.compile(
    r"^http://(?:"
    r"localhost(?:[:/]|$)"
    r"|127\.0\.0\.1(?:[:/]|$)"
    r"|10\.0\.2\.2(?:[:/]|$)"
    r"|0\.0\.0\.0(?:[:/]|$)"
    r"|\[::1\](?:[:/]|$)"
    r"|schemas\.android\.com"
    r"|www\.w3\.org"
    r"|www\.apple\.com"
    r"|ns\.adobe\.com"
    r")",
    re.IGNORECASE,
)

HTTP_URL_RE = re.compile(r"http://[A-Za-z0-9.\-:\[\]]+(?:/[^\s'\"`)]*)?", re.IGNORECASE)
PROD_KEY_RE = re.compile(
    r"\b(?:"
    + "sk_" + "live_"
    + "|"
    + "rk_" + "live_"
    + r")[A-Za-z0-9_\-]{8,}"
)
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only mobile app store readiness auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Target mobile app directory to audit (default: current directory).",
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
    return parser.parse_args(argv)


def is_comment_line(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")


def is_blank_or_placeholder(val: Any) -> bool:
    if not isinstance(val, str):
        return True
    cleaned = val.strip()
    if not cleaned:
        return True
    return cleaned.lower() in PLACEHOLDER_STRINGS


def local_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def get_android_attr(elem: ET.Element, name: str) -> str | None:
    if ANDROID_NS + name in elem.attrib:
        return elem.attrib[ANDROID_NS + name]
    return elem.attrib.get(f"android:{name}")


def is_launcher_activity(elem: ET.Element) -> bool:
    for intent in elem.findall("intent-filter"):
        has_main = False
        has_launcher = False
        for child in intent:
            cname = local_tag(child.tag)
            aname = get_android_attr(child, "name") or ""
            if cname == "action" and aname == "android.intent.action.MAIN":
                has_main = True
            elif cname == "category" and aname == "android.intent.category.LAUNCHER":
                has_launcher = True
        if has_main and has_launcher:
            return True
    return False


def audit_android_manifest(path: Path, target_dir: Path, findings: List[Finding]) -> None:
    rel = path.relative_to(target_dir).as_posix()
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        # Regex fallback for partial or malformed XML snippets.
        if re.search(r'android:usesCleartextTraffic\s*=\s*"true"', raw, re.IGNORECASE):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ANDROID_CLEARTEXT_TRAFFIC",
                    path=rel,
                    message="android:usesCleartextTraffic=\"true\" enables insecure HTTP traffic.",
                    suggestion="Set usesCleartextTraffic=\"false\" and use HTTPS for all release endpoints.",
                )
            )
        if re.search(r'android:debuggable\s*=\s*"true"', raw, re.IGNORECASE):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ANDROID_DEBUGGABLE_ENABLED",
                    path=rel,
                    message="android:debuggable=\"true\" exposes release builds to debugging and inspection.",
                    suggestion="Remove android:debuggable=\"true\" from main/release manifests.",
                )
            )
        return

    for app_elem in root.iter():
        tag = local_tag(app_elem.tag)
        if tag == "application":
            cleartext = get_android_attr(app_elem, "usesCleartextTraffic")
            if isinstance(cleartext, str) and cleartext.lower() == "true":
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ANDROID_CLEARTEXT_TRAFFIC",
                        path=rel,
                        message="android:usesCleartextTraffic=\"true\" allows unencrypted HTTP traffic.",
                        suggestion="Set usesCleartextTraffic=\"false\" and migrate all endpoints to HTTPS.",
                    )
                )
            debuggable = get_android_attr(app_elem, "debuggable")
            if isinstance(debuggable, str) and debuggable.lower() == "true":
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ANDROID_DEBUGGABLE_ENABLED",
                        path=rel,
                        message="android:debuggable=\"true\" is enabled in AndroidManifest.xml.",
                        suggestion="Remove android:debuggable=\"true\" from main/release manifests.",
                    )
                )
        elif tag == "uses-permission":
            perm_name = get_android_attr(app_elem, "name") or ""
            short = perm_name.split(".")[-1]
            if short in DANGEROUS_ANDROID_PERMISSIONS:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="DANGEROUS_ANDROID_PERMISSION",
                        path=rel,
                        message=f"Sensitive Android permission '{perm_name}' requires justification and store disclosure.",
                        suggestion="Remove if unused, or document core feature necessity and add in-app disclosure.",
                    )
                )
        elif tag in {"activity", "receiver", "service"}:
            exported = get_android_attr(app_elem, "exported")
            perm_guard = get_android_attr(app_elem, "permission")
            comp_name = get_android_attr(app_elem, "name") or tag
            if isinstance(exported, str) and exported.lower() == "true":
                if not perm_guard and not (tag == "activity" and is_launcher_activity(app_elem)):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="EXPORTED_ANDROID_COMPONENT",
                            path=rel,
                            message=f"Exported Android {tag} '{comp_name}' lacks an android:permission guard.",
                            suggestion="Set android:exported=\"false\" or protect with android:permission and strict intent validation.",
                        )
                    )
            for intent in app_elem.findall("intent-filter"):
                has_view = False
                has_browsable = False
                has_https_data = False
                for child in intent:
                    cname = local_tag(child.tag)
                    if cname == "action" and (get_android_attr(child, "name") == "android.intent.action.VIEW"):
                        has_view = True
                    elif cname == "category" and (get_android_attr(child, "name") == "android.intent.category.BROWSABLE"):
                        has_browsable = True
                    elif cname == "data" and (get_android_attr(child, "scheme") == "https"):
                        has_https_data = True
                if has_view and has_browsable and has_https_data:
                    auto_verify = get_android_attr(intent, "autoVerify")
                    if not (isinstance(auto_verify, str) and auto_verify.lower() == "true"):
                        findings.append(
                            Finding(
                                severity="MINOR",
                                code="DEEP_LINK_MISSING_AUTOVERIFY",
                                path=rel,
                                message=f"HTTPS deep-link intent-filter on '{comp_name}' is missing android:autoVerify=\"true\".",
                                suggestion="Enable android:autoVerify=\"true\" and verify hosted Digital Asset Links.",
                            )
                        )


def check_ios_plist_dict(data: Dict[str, Any], rel: str, findings: List[Finding]) -> None:
    ats = data.get("NSAppTransportSecurity")
    if isinstance(ats, dict) and ats.get("NSAllowsArbitraryLoads") is True:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="IOS_ARBITRARY_LOADS",
                path=rel,
                message="NSAppTransportSecurity.NSAllowsArbitraryLoads is enabled (true).",
                suggestion="Remove NSAllowsArbitraryLoads or set it to false and serve all endpoints over HTTPS.",
            )
        )
    for key, val in data.items():
        if key in IOS_PRIVACY_KEYS or (key.startswith("NS") and key.endswith("UsageDescription")):
            if is_blank_or_placeholder(val):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="IOS_MISSING_USAGE_DESCRIPTION",
                        path=rel,
                        message=f"iOS privacy key '{key}' is missing a clear, non-empty usage description.",
                        suggestion="Provide a specific user-facing sentence explaining why the app needs this permission.",
                    )
                )


def audit_info_plist(path: Path, target_dir: Path, findings: List[Finding]) -> None:
    rel = path.relative_to(target_dir).as_posix()
    try:
        raw_bytes = path.read_bytes()
    except OSError:
        return

    try:
        data = plistlib.loads(raw_bytes)
    except Exception:
        text = raw_bytes.decode("utf-8", errors="replace")
        if re.search(r"<key>\s*NSAllowsArbitraryLoads\s*</key>\s*<true\s*/>", text, re.IGNORECASE):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="IOS_ARBITRARY_LOADS",
                    path=rel,
                    message="NSAllowsArbitraryLoads is set to <true/> in Info.plist.",
                    suggestion="Set NSAllowsArbitraryLoads to <false/> and enforce HTTPS/TLS.",
                )
            )
        return

    if isinstance(data, dict):
        check_ios_plist_dict(data, rel, findings)


def audit_app_json(path: Path, target_dir: Path, findings: List[Finding]) -> None:
    rel = path.relative_to(target_dir).as_posix()
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(data, dict):
        return
    expo = data.get("expo")
    if not isinstance(expo, dict):
        return

    ios_cfg = expo.get("ios")
    if isinstance(ios_cfg, dict):
        info_plist = ios_cfg.get("infoPlist")
        if isinstance(info_plist, dict):
            check_ios_plist_dict(info_plist, rel, findings)

    android_cfg = expo.get("android")
    if isinstance(android_cfg, dict):
        if android_cfg.get("usesCleartextTraffic") is True:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ANDROID_CLEARTEXT_TRAFFIC",
                    path=rel,
                    message="expo.android.usesCleartextTraffic is true in app.json.",
                    suggestion="Set usesCleartextTraffic to false and use HTTPS endpoints.",
                )
            )
        perms = android_cfg.get("permissions")
        if isinstance(perms, list):
            for perm in perms:
                if isinstance(perm, str):
                    short = perm.split(".")[-1]
                    if short in DANGEROUS_ANDROID_PERMISSIONS:
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="DANGEROUS_ANDROID_PERMISSION",
                                path=rel,
                                message=f"expo.android.permissions requests sensitive permission '{perm}'.",
                                suggestion="Remove if unnecessary or document core feature justification for Play review.",
                            )
                        )


def audit_pubspec_yaml(path: Path, target_dir: Path, findings: List[Finding]) -> None:
    rel = path.relative_to(target_dir).as_posix()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    in_deps = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith(" ") and stripped.endswith(":"):
            in_deps = stripped in {"dependencies:", "dev_dependencies:"}
            continue
        if in_deps and re.match(r"^[A-Za-z0-9_]+\s*:\s*['\"]?any['\"]?\s*$", stripped):
            findings.append(
                Finding(
                    severity="MINOR",
                    code="FLUTTER_UNPINNED_DEPENDENCY",
                    path=f"{rel}:{lineno}",
                    message=f"Unpinned 'any' dependency constraint in pubspec.yaml: '{stripped}'.",
                    suggestion="Pin dependencies to explicit semantic version ranges for reproducible store builds.",
                )
            )


def audit_source_file(path: Path, target_dir: Path, findings: List[Finding]) -> None:
    rel = path.relative_to(target_dir).as_posix()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    for lineno, line in enumerate(text.splitlines(), start=1):
        if is_comment_line(line):
            continue
        loc = f"{rel}:{lineno}"

        for match in HTTP_URL_RE.findall(line):
            if not LOCAL_OR_SCHEMA_HOST_RE.match(match):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INSECURE_HTTP_ENDPOINT",
                        path=loc,
                        message=f"Non-localhost cleartext HTTP endpoint detected: '{match}'.",
                        suggestion="Migrate endpoint URLs to HTTPS to satisfy ATS and Android network security rules.",
                    )
                )

        if PROD_KEY_RE.search(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="HARDCODED_PROD_KEY",
                    path=loc,
                    message="Potential hardcoded production secret key literal detected in mobile bundle.",
                    suggestion="Remove the secret from client code and proxy privileged API calls through a backend.",
                )
            )


def audit_mobile_app(target_dir: Path, dry_run: bool) -> Dict[str, Any]:
    findings: List[Finding] = []
    manifests_scanned = 0
    files_scanned = 0

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            if fname == "AndroidManifest.xml":
                manifests_scanned += 1
                audit_android_manifest(fpath, target_dir, findings)
            elif fname == "Info.plist":
                manifests_scanned += 1
                audit_info_plist(fpath, target_dir, findings)
            elif fname == "app.json":
                manifests_scanned += 1
                audit_app_json(fpath, target_dir, findings)
            elif fname == "pubspec.yaml":
                manifests_scanned += 1
                audit_pubspec_yaml(fpath, target_dir, findings)
            elif fpath.suffix.lower() in SOURCE_SUFFIXES:
                files_scanned += 1
                audit_source_file(fpath, target_dir, findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path))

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
        "target": target_dir.as_posix(),
        "summary": {
            "manifests_scanned": manifests_scanned,
            "files_scanned": files_scanned,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Mobile App Readiness Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Manifests: {summary['manifests_scanned']} | Sources: {summary['files_scanned']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    for item in report["findings"]:
        lines.append(
            f"{item['severity']} | {item['code']} | {item['path']} | {item['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(f"error: target directory does not exist or is not a directory: {args.target_dir}\n")
        return 2

    report = audit_mobile_app(target_dir=target_dir, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
