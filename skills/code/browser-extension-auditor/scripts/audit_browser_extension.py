#!/usr/bin/env python3
"""Deterministic, offline, read-only browser extension auditor (Manifest V3).

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - manifest_version != 3 or invalid manifest.json (CRITICAL)
  - <all_urls> or *://*/* in host_permissions/permissions (CRITICAL)
  - Broad host patterns (http://*/*, https://*/*) or content_scripts wildcards (MODERATE)
  - unsafe-eval, unsafe-inline, or remote script sources in CSP (CRITICAL)
  - Overly broad web_accessible_resources matches (MODERATE)
  - innerHTML / outerHTML / eval / new Function in content scripts (CRITICAL)
  - eval / new Function in other extension scripts (CRITICAL)
  - innerHTML / outerHTML in popup/other UI scripts (MODERATE)
  - setInterval, localStorage, or mutable global containers in MV3 service worker (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-directory target
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SCRIPT_SUFFIXES: Set[str] = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

CRITICAL_HOST_PATTERNS: Set[str] = {"<all_urls>", "*://*/*"}
BROAD_HOST_PATTERNS: Tuple[str, ...] = (
    "<all_urls>",
    "*://*/*",
    "http://*/*",
    "https://*/*",
    "*://*/",
)

REMOTE_SCHEME_RE = re.compile(r"https?://", re.IGNORECASE)
UNSAFE_CSP_TOKENS = ("unsafe-eval", "unsafe-inline")

HTML_SINK_RE = re.compile(
    r"\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b"
)
DYNAMIC_CODE_RE = re.compile(r"(?<![.\w$])(?:eval\s*\(|new\s+Function\s*\()")
SET_INTERVAL_RE = re.compile(r"(?<![.\w$])setInterval\s*\(")
LOCAL_STORAGE_RE = re.compile(r"(?<![.\w$])localStorage\b")
GLOBAL_MUTABLE_STATE_RE = re.compile(
    r"^(?:let|var)\s+[A-Za-z_$][A-Za-z0-9_$]*\s*=\s*(?:\{\s*\}|\[\s*\]|new\s+(?:Map|Set)\s*\()"
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only browser extension Manifest V3 auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Target browser extension directory to audit (default: current directory).",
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


def collect_csp_entries(csp_value: Any) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    if isinstance(csp_value, str):
        entries.append(("content_security_policy", csp_value))
    elif isinstance(csp_value, dict):
        for key, val in csp_value.items():
            if isinstance(val, str):
                entries.append((f"content_security_policy.{key}", val))
    return entries


def check_csp_value(csp_key: str, policy: str, rel_manifest: str, findings: List[Finding]) -> None:
    low = policy.lower()
    for token in UNSAFE_CSP_TOKENS:
        if token in low:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNSAFE_CSP",
                    path=rel_manifest,
                    message=f"{csp_key} includes forbidden directive token '{token}'.",
                    suggestion="Remove unsafe-eval/unsafe-inline and bundle local scripts using \"script-src 'self'; object-src 'self';\".",
                )
            )
    for part in policy.split(";"):
        directive = part.strip()
        if not directive:
            continue
        tokens = directive.split()
        name = tokens[0].lower()
        if name in {"script-src", "script-src-elem", "default-src"}:
            for src in tokens[1:]:
                if REMOTE_SCHEME_RE.search(src):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNSAFE_CSP",
                            path=rel_manifest,
                            message=f"{csp_key} allows remote script origin '{src}' in '{name}'.",
                            suggestion="Remove remote script URLs from CSP and bundle executable code inside the extension package.",
                        )
                    )


def is_broad_pattern(pattern: str) -> bool:
    p = pattern.strip().lower()
    return p in BROAD_HOST_PATTERNS or p.startswith("*://*.") or p == "http://*/" or p == "https://*/"


def audit_manifest(
    manifest_path: Path,
    target_dir: Path,
    findings: List[Finding],
) -> Tuple[int | None, Set[Path], Set[Path]]:
    rel_manifest = manifest_path.relative_to(target_dir).as_posix()
    service_workers: Set[Path] = set()
    content_scripts: Set[Path] = set()
    manifest_dir = manifest_path.parent

    try:
        raw = manifest_path.read_text(encoding="utf-8", errors="replace")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_MANIFEST_JSON",
                path=rel_manifest,
                message=f"Failed to parse manifest.json: {exc}",
                suggestion="Fix JSON syntax errors before packaging or auditing the extension.",
            )
        )
        return None, service_workers, content_scripts

    if not isinstance(data, dict):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_MANIFEST_JSON",
                path=rel_manifest,
                message="manifest.json root value must be a JSON object.",
                suggestion="Replace the root value with a valid Manifest V3 object.",
            )
        )
        return None, service_workers, content_scripts

    mv = data.get("manifest_version")
    if mv != 3:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_MANIFEST_VERSION",
                path=rel_manifest,
                message=f"Expected manifest_version 3, found {mv!r}.",
                suggestion="Migrate the extension to Manifest V3 before store submission.",
            )
        )

    for perm_key in ("host_permissions", "permissions"):
        items = data.get(perm_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, str):
                continue
            low = item.strip().lower()
            if low in CRITICAL_HOST_PATTERNS:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="OVERBROAD_HOST_PERMISSION",
                        path=rel_manifest,
                        message=f"'{perm_key}' grants unrestricted host access via '{item}'.",
                        suggestion="Replace with specific origin patterns or 'activeTab' (or move to optional_host_permissions).",
                    )
                )
            elif is_broad_pattern(item):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="BROAD_HOST_MATCH",
                        path=rel_manifest,
                        message=f"'{perm_key}' contains broad wildcard host pattern '{item}'.",
                        suggestion="Narrow host access to only the origins required by core functionality.",
                    )
                )

    for csp_key, csp_policy in collect_csp_entries(data.get("content_security_policy")):
        check_csp_value(csp_key, csp_policy, rel_manifest, findings)

    war = data.get("web_accessible_resources")
    if isinstance(war, list):
        for entry in war:
            if isinstance(entry, str):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="LEGACY_WEB_ACCESSIBLE_RESOURCES",
                        path=rel_manifest,
                        message=f"web_accessible_resources entry '{entry}' uses MV2 string format.",
                        suggestion="Use MV3 objects with explicit 'resources' and narrowly scoped 'matches'.",
                    )
                )
            elif isinstance(entry, dict):
                matches = entry.get("matches")
                if isinstance(matches, list):
                    for pat in matches:
                        if isinstance(pat, str) and is_broad_pattern(pat):
                            findings.append(
                                Finding(
                                    severity="MODERATE",
                                    code="BROAD_WEB_ACCESSIBLE_RESOURCES",
                                    path=rel_manifest,
                                    message=f"web_accessible_resources exposes assets to broad match '{pat}'.",
                                    suggestion="Restrict 'matches' to specific origins and consider 'use_dynamic_url': true.",
                                )
                            )

    bg = data.get("background")
    if isinstance(bg, dict):
        sw = bg.get("service_worker")
        if isinstance(sw, str) and sw.strip():
            service_workers.add((manifest_dir / sw.strip()).resolve())

    cs_list = data.get("content_scripts")
    if isinstance(cs_list, list):
        for cs in cs_list:
            if not isinstance(cs, dict):
                continue
            matches = cs.get("matches")
            if isinstance(matches, list):
                for pat in matches:
                    if isinstance(pat, str) and is_broad_pattern(pat):
                        findings.append(
                            Finding(
                                severity="MODERATE",
                                code="BROAD_CONTENT_SCRIPT_MATCH",
                                path=rel_manifest,
                                message=f"content_scripts matches broad pattern '{pat}'.",
                                suggestion="Scope content script injection to specific domains or use programmatic scripting on user action.",
                            )
                        )
            js_files = cs.get("js")
            if isinstance(js_files, list):
                for js_rel in js_files:
                    if isinstance(js_rel, str) and js_rel.strip():
                        content_scripts.add((manifest_dir / js_rel.strip()).resolve())

    return mv if isinstance(mv, int) else None, service_workers, content_scripts


def classify_script(script_path: Path, service_workers: Set[Path], content_scripts: Set[Path]) -> Tuple[bool, bool]:
    resolved = script_path.resolve()
    name_low = script_path.name.lower()
    is_sw = resolved in service_workers or name_low in {
        "background.js",
        "background.ts",
        "service-worker.js",
        "service-worker.ts",
        "service_worker.js",
        "service_worker.ts",
    }
    is_cs = resolved in content_scripts or "content" in name_low
    return is_sw, is_cs


def audit_script(
    script_path: Path,
    target_dir: Path,
    is_sw: bool,
    is_cs: bool,
    findings: List[Finding],
) -> None:
    rel_path = script_path.relative_to(target_dir).as_posix()
    try:
        text = script_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    for lineno, line in enumerate(text.splitlines(), start=1):
        if is_comment_line(line):
            continue
        loc = f"{rel_path}:{lineno}"

        if DYNAMIC_CODE_RE.search(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="CONTENT_SCRIPT_XSS_SINK" if is_cs else "EXTENSION_DYNAMIC_CODE",
                    path=loc,
                    message="Dynamic code execution (eval or new Function) detected in extension script.",
                    suggestion="Remove eval/new Function and use deterministic parsing or static functions.",
                )
            )

        if HTML_SINK_RE.search(line):
            if is_cs:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="CONTENT_SCRIPT_XSS_SINK",
                        path=loc,
                        message="Unsafe HTML injection sink detected in content script.",
                        suggestion="Replace innerHTML/outerHTML/insertAdjacentHTML/document.write with textContent or createElement.",
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="EXTENSION_DOM_SINK",
                        path=loc,
                        message="HTML injection sink detected in extension script.",
                        suggestion="Prefer textContent or DOM construction helpers to prevent DOM XSS.",
                    )
                )

        if is_sw:
            if SET_INTERVAL_RE.search(line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SERVICE_WORKER_SET_INTERVAL",
                        path=loc,
                        message="setInterval used in MV3 service worker; timers stop when worker suspends.",
                        suggestion="Replace setInterval with chrome.alarms.create and chrome.alarms.onAlarm.",
                    )
                )
            if LOCAL_STORAGE_RE.search(line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SERVICE_WORKER_LOCAL_STORAGE",
                        path=loc,
                        message="localStorage is unavailable inside MV3 service workers.",
                        suggestion="Migrate state reads/writes to chrome.storage.local or chrome.storage.session.",
                    )
                )
            if GLOBAL_MUTABLE_STATE_RE.match(line):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="SERVICE_WORKER_IN_MEMORY_STATE",
                        path=loc,
                        message="Top-level mutable in-memory container in service worker resets on worker suspension.",
                        suggestion="Persist mutable state in chrome.storage instead of relying on global memory.",
                    )
                )


def audit_extension(target_dir: Path, dry_run: bool) -> Dict[str, Any]:
    findings: List[Finding] = []
    manifest_paths: List[Path] = []
    script_paths: List[Path] = []

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        current = Path(root_str)
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            if fname == "manifest.json":
                manifest_paths.append(fpath)
            elif fpath.suffix.lower() in SCRIPT_SUFFIXES:
                script_paths.append(fpath)

    service_workers: Set[Path] = set()
    content_scripts: Set[Path] = set()

    if not manifest_paths:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_MANIFEST",
                path=".",
                message="No manifest.json found under the target directory.",
                suggestion="Provide the root directory of a browser extension containing manifest.json.",
            )
        )
    else:
        for mpath in manifest_paths:
            _, sw_set, cs_set = audit_manifest(mpath, target_dir, findings)
            service_workers |= sw_set
            content_scripts |= cs_set

    for spath in script_paths:
        is_sw, is_cs = classify_script(spath, service_workers, content_scripts)
        audit_script(spath, target_dir, is_sw, is_cs, findings)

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
            "manifests_scanned": len(manifest_paths),
            "files_scanned": len(script_paths),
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
        f"Browser Extension Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Manifests: {summary['manifests_scanned']} | Scripts: {summary['files_scanned']}"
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

    report = audit_extension(target_dir=target_dir, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
