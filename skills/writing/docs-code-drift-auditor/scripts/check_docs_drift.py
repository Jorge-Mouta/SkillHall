#!/usr/bin/env python3
"""Offline documentation-vs-code drift checker for Markdown repos.

Zero external dependencies (Python 3.10+ stdlib only).
Checks local relative Markdown links and compares documented CLI --flags in README/docs
against argparse add_argument() definitions found in Python files under the repo root.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)")
CODE_FLAG_RE = re.compile(r"add_argument\([^)]*[\"'](--[a-zA-Z0-9][a-zA-Z0-9_-]*)[\"']")
DOC_CLI_CMD_RE = re.compile(r"python(?:3)?\s+([A-Za-z0-9_./-]+\.py)([^\n`]*)")
DOC_FLAG_RE = re.compile(r"(--[a-zA-Z0-9][a-zA-Z0-9_-]*)")


def collect_python_flags(repo_root: Path) -> Dict[str, Set[str]]:
    flags_by_script: Dict[str, Set[str]] = {}
    for py_file in repo_root.rglob("*.py"):
        if any(part in {".git", "__pycache__", "venv", ".venv"} for part in py_file.parts):
            continue
        rel = py_file.relative_to(repo_root).as_posix()
        text = py_file.read_text(encoding="utf-8", errors="replace")
        found = set(CODE_FLAG_RE.findall(text))
        found.update({"--help"})
        flags_by_script[rel] = found
    return flags_by_script


def audit_docs(repo_root: Path) -> Dict[str, object]:
    md_files = sorted(
        p for p in repo_root.rglob("*.md")
        if not any(part in {".git", "node_modules", "__pycache__"} for part in p.parts)
    )
    flags_by_script = collect_python_flags(repo_root)
    findings: List[Dict[str, str]] = []

    for md in md_files:
        rel_md = md.relative_to(repo_root).as_posix()
        text = md.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), start=1):
            for m in MD_LINK_RE.finditer(line):
                raw_target = m.group(1).split("#", 1)[0].split("?", 1)[0].strip()
                if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                if "<" in raw_target or ">" in raw_target:
                    continue
                resolved = (md.parent / raw_target).resolve()
                if not resolved.exists():
                    findings.append({
                        "severity": "BLOCKER-DOC",
                        "class": "BROKEN-LINK",
                        "location": f"{rel_md}:{idx}",
                        "detail": f"Missing link target: {raw_target}",
                    })

            for cm in DOC_CLI_CMD_RE.finditer(line):
                script_ref = cm.group(1).lstrip("./")
                rest = cm.group(2)
                if "<" in script_ref or ">" in script_ref:
                    continue
                script_path = repo_root / script_ref
                if not script_path.is_file():
                    findings.append({
                        "severity": "MAJOR-DOC",
                        "class": "STALE-PATH",
                        "location": f"{rel_md}:{idx}",
                        "detail": f"Documented script not found: {script_ref}",
                    })
                    continue
                known_flags = flags_by_script.get(script_ref, set())
                for flag in DOC_FLAG_RE.findall(rest):
                    if known_flags and flag not in known_flags:
                        findings.append({
                            "severity": "BLOCKER-DOC",
                            "class": "GHOST-FLAG",
                            "location": f"{rel_md}:{idx}",
                            "detail": f"Flag {flag} not found in {script_ref}",
                        })

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER-DOC")
    return {
        "md_files_scanned": len(md_files),
        "status": "PASS" if blockers == 0 and not findings else "FAIL",
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Markdown docs for broken links, stale script paths, and ghost CLI flags.")
    parser.add_argument("target", help="Repository root directory to audit")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        print(f"ERROR: Directory not found: {target}", file=sys.stderr)
        return 2

    report = audit_docs(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | docs={report['md_files_scanned']} | findings={report['finding_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['location']}: {f['detail']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
