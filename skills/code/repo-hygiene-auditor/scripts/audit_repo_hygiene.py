#!/usr/bin/env python3
"""Deterministic, offline, read-only repository hygiene auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - Empty directories (MINOR)
  - Zero-byte files, excluding intentional markers (MODERATE)
  - Stray temp/backup/OS-junk files (CRITICAL)
  - UTF-8 BOM headers (MODERATE)
  - Mixed CRLF/LF line endings in text files (MINOR)
  - Root-level loose file count vs --max-root-files (MODERATE)
  - Duplicate basenames across unrelated folders (MINOR)
  - Common build/cache/scratch dirs present without a .gitignore entry (CRITICAL)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/non-directory target
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

INTENTIONAL_ZERO_BYTE_NAMES: Set[str] = {
    "__init__.py",
    ".gitkeep",
    ".nojekyll",
    ".keep",
}

EXPECTED_REPEATED_NAMES: Set[str] = {
    "__init__.py",
    ".gitkeep",
    ".gitignore",
    ".nojekyll",
    ".keep",
    "readme.md",
    "changelog.md",
    "license",
    "index.html",
    "index.md",
    "index.js",
    "index.ts",
    "skill.md",
    "trigger-suite.json",
    "eval-suite.json",
    "expected.json",
}

STRAY_FILE_PATTERNS: Tuple[str, ...] = (
    "*.bak",
    "*.tmp",
    "*.orig",
    "*.swp",
    "*~",
    ".DS_Store",
    "Thumbs.db",
)

WATCHED_UNIGNORED_DIRS: Tuple[str, ...] = (
    "_site",
    "dist",
    "build",
    "scratch",
    "eval_runs",
    ".pytest_cache",
)

MAX_TEXT_INSPECT_BYTES = 1_048_576
UTF8_BOM = b"\xef\xbb\xbf"
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    suggestion: str
    related_paths: List[str] = field(default_factory=list)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only repository hygiene auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Target repository or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report inventory and findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--max-root-files",
        type=int,
        default=15,
        help="Maximum loose files allowed directly at target root (default: 15).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def load_gitignore_patterns(root: Path) -> List[str]:
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return []
    patterns: List[str] = []
    try:
        raw = gitignore.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("!"):
            continue
        patterns.append(stripped)
    return patterns


def is_dir_ignored_by_gitignore(rel_posix: str, dir_name: str, patterns: Sequence[str]) -> bool:
    rel_clean = rel_posix.strip("/")
    for raw_pat in patterns:
        pat = raw_pat.strip()
        anchored = pat.startswith("/")
        pat_core = pat.lstrip("/").rstrip("/")
        if not pat_core:
            continue
        if pat_core.startswith("**/"):
            pat_core = pat_core[3:]
            anchored = False
        if anchored or "/" in pat_core:
            if fnmatch.fnmatch(rel_clean, pat_core) or rel_clean.startswith(pat_core + "/"):
                return True
        else:
            if fnmatch.fnmatch(dir_name, pat_core):
                return True
            if any(fnmatch.fnmatch(part, pat_core) for part in rel_clean.split("/")):
                return True
    return False


def is_stray_file(filename: str) -> bool:
    low = filename.lower()
    for pattern in STRAY_FILE_PATTERNS:
        if fnmatch.fnmatch(filename, pattern) or fnmatch.fnmatch(low, pattern.lower()):
            return True
    return False


def inspect_file_encoding_and_eol(path: Path, size: int) -> Tuple[bool, bool]:
    """Return (has_utf8_bom, has_mixed_eol)."""
    has_bom = False
    has_mixed_eol = False
    try:
        with path.open("rb") as fh:
            head = fh.read(min(4096, max(3, size)))
            if head.startswith(UTF8_BOM):
                has_bom = True
            if b"\x00" in head:
                return has_bom, False
            if size <= MAX_TEXT_INSPECT_BYTES:
                rest = fh.read(MAX_TEXT_INSPECT_BYTES - len(head))
                data = head + rest
                if b"\r\n" in data:
                    stripped = data.replace(b"\r\n", b"")
                    if b"\n" in stripped:
                        has_mixed_eol = True
    except OSError:
        return False, False
    return has_bom, has_mixed_eol


def audit_repository(
    target_dir: Path,
    max_root_files: int,
    extra_ignores: Set[str],
    dry_run: bool,
) -> Dict[str, object]:
    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    gitignore_patterns = load_gitignore_patterns(target_dir)
    findings: List[Finding] = []
    basename_locations: Dict[str, List[str]] = defaultdict(list)

    files_scanned = 0
    dirs_scanned = 0
    root_file_count = 0

    for root_str, dirnames, filenames in os.walk(target_dir, topdown=True):
        current = Path(root_str)
        rel_dir = current.relative_to(target_dir)
        is_root = rel_dir == Path(".")

        if is_root:
            root_file_count = len(filenames)

        original_dir_count = len(dirnames)
        kept_dirs: List[str] = []
        for dname in sorted(dirnames):
            child_rel = (rel_dir / dname).as_posix() if not is_root else dname
            if dname in WATCHED_UNIGNORED_DIRS and not is_dir_ignored_by_gitignore(
                child_rel, dname, gitignore_patterns
            ):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNIGNORED_BUILD_OR_CACHE_DIR",
                        path=child_rel,
                        message=f"Directory '{child_rel}' is present without a matching .gitignore entry.",
                        suggestion=f"Add '{dname}/' to .gitignore and confirm whether existing files are tracked.",
                    )
                )
            if dname in ignored_dirs:
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        if not is_root:
            dirs_scanned += 1
            if original_dir_count == 0 and len(filenames) == 0:
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="EMPTY_DIR",
                        path=rel_dir.as_posix(),
                        message="Directory contains no files or subdirectories.",
                        suggestion="Remove if obsolete, or add a .gitkeep marker if the path is intentional.",
                    )
                )

        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.is_symlink():
                continue
            rel_path = (rel_dir / fname).as_posix() if not is_root else fname
            files_scanned += 1

            try:
                size = fpath.stat().st_size
            except OSError:
                continue

            if is_stray_file(fname):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="STRAY_TEMP_OR_BACKUP",
                        path=rel_path,
                        message=f"Stray temp, backup, or OS-junk file matched hygiene pattern: '{fname}'.",
                        suggestion="Verify no references exist, add pattern to .gitignore if needed, and confirm before deletion.",
                    )
                )

            if size == 0 and fname not in INTENTIONAL_ZERO_BYTE_NAMES:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="ZERO_BYTE_FILE",
                        path=rel_path,
                        message="Unexpected zero-byte file found.",
                        suggestion="Confirm whether this is a truncated write or unused placeholder before removing.",
                    )
                )

            if size > 0:
                has_bom, has_mixed_eol = inspect_file_encoding_and_eol(fpath, size)
                if has_bom:
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="UTF8_BOM",
                            path=rel_path,
                            message="File starts with a UTF-8 BOM (EF BB BF).",
                            suggestion="Re-save as UTF-8 without BOM to prevent parser and diff issues.",
                        )
                    )
                if has_mixed_eol:
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="MIXED_LINE_ENDINGS",
                            path=rel_path,
                            message="File mixes CRLF and LF line endings.",
                            suggestion="Normalize line endings consistently according to repository .gitattributes.",
                        )
                    )

            low_name = fname.lower()
            if low_name not in EXPECTED_REPEATED_NAMES:
                basename_locations[low_name].append(rel_path)

    if root_file_count > max_root_files:
        findings.append(
            Finding(
                severity="MODERATE",
                code="ROOT_CLUTTER",
                path=".",
                message=(
                    f"Root directory has {root_file_count} loose files, exceeding "
                    f"max_root_files={max_root_files}."
                ),
                suggestion="Group loose docs, scripts, configs, or assets into dedicated subdirectories after verifying links.",
            )
        )

    for low_name, locations in sorted(basename_locations.items()):
        unique_parents = {Path(loc).parent.as_posix() for loc in locations}
        if len(unique_parents) > 1:
            sorted_locs = sorted(locations)
            findings.append(
                Finding(
                    severity="MINOR",
                    code="DUPLICATE_BASENAME",
                    path=sorted_locs[0],
                    message=(
                        f"Basename '{low_name}' appears in {len(sorted_locs)} locations "
                        f"across separate directories."
                    ),
                    suggestion="Confirm these are distinct intentional modules rather than superseded copies.",
                    related_paths=sorted_locs,
                )
            )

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
        "max_root_files": max_root_files,
        "ignored_dirs": sorted(ignored_dirs),
        "summary": {
            "files_scanned": files_scanned,
            "dirs_scanned": dirs_scanned,
            "root_file_count": root_file_count,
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
        f"Repository Hygiene Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Dirs: {summary['dirs_scanned']} | "
            f"Root files: {summary['root_file_count']}/{report['max_root_files']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['path']} | {item['message']}"
            )
            if item.get("related_paths"):
                lines.append(f"  locations: {', '.join(item['related_paths'])}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_root_files < 0:
        sys.stderr.write("error: --max-root-files must be >= 0\n")
        return 2

    target_dir = Path(args.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        sys.stderr.write(f"error: target directory does not exist or is not a directory: {args.target_dir}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report = audit_repository(
        target_dir=target_dir,
        max_root_files=args.max_root_files,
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
