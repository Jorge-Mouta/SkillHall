#!/usr/bin/env python3
"""Offline static auditor for Dockerfiles, Compose files, and CI YAML workflows.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

PINNED_SHA_RE = re.compile(r"uses:\s*[^@\s]+@[0-9a-f]{40}\b")
USES_RE = re.compile(r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#]+)")
PUBLIC_DB_RE = re.compile(r"0\.0\.0\.0:(5432|3306|6379|27017|9200)\b")


def audit_infra(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
    findings: List[Dict[str, object]] = []
    scanned = 0

    for fp in files:
        if any(part in {".git", "node_modules", "__pycache__"} for part in fp.parts):
            continue
        name = fp.name.lower()
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        is_docker = name == "dockerfile" or name.startswith("dockerfile.") or name.endswith(".dockerfile")
        is_yaml = fp.suffix.lower() in {".yml", ".yaml"}
        if not (is_docker or is_yaml):
            continue
        scanned += 1
        text = fp.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()

        if is_docker:
            has_expose = False
            has_nonroot_user = False
            for idx, line in enumerate(lines, start=1):
                stripped = line.strip()
                if re.match(r"(?i)^FROM\s+\S+:latest(\s|$)", stripped):
                    findings.append({"severity": "WARNING", "rule": "DOCKER-UNPINNED-TAG", "location": f"{rel}:{idx}", "evidence": stripped[:100]})
                if re.match(r"(?i)^EXPOSE\s+", stripped):
                    has_expose = True
                if re.match(r"(?i)^USER\s+(?!root\b|0\b)\S+", stripped):
                    has_nonroot_user = True
            if has_expose and not has_nonroot_user:
                findings.append({"severity": "FAILURE", "rule": "DOCKER-ROOT-NET", "location": f"{rel}:1", "evidence": "Dockerfile exposes port without non-root USER"})

        if is_yaml:
            for idx, line in enumerate(lines, start=1):
                if re.search(r"permissions\s*:\s*write-all\b", line):
                    findings.append({"severity": "FAILURE", "rule": "CI-WRITE-ALL", "location": f"{rel}:{idx}", "evidence": line.strip()[:100]})
                if PUBLIC_DB_RE.search(line):
                    findings.append({"severity": "FAILURE", "rule": "PUBLIC-ADMIN-BIND", "location": f"{rel}:{idx}", "evidence": line.strip()[:100]})
                m = USES_RE.search(line)
                if m and not PINNED_SHA_RE.search(line):
                    findings.append({"severity": "WARNING", "rule": "CI-UNPINNED-ACTION", "location": f"{rel}:{idx}", "evidence": f"uses: {m.group(1)}@{m.group(2)}"})

    failures = sum(1 for f in findings if f["severity"] == "FAILURE")
    warnings = sum(1 for f in findings if f["severity"] == "WARNING")
    return {
        "files_scanned": scanned,
        "status": "PASS" if failures == 0 else "FAIL",
        "failure_count": failures,
        "warning_count": warnings,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Static security & hygiene audit for Dockerfiles and CI YAML.")
    parser.add_argument("target", help="Config file or directory to audit")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only static audit (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = audit_infra(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"STATUS: {report['status']} | files={report['files_scanned']} | "
            f"failures={report['failure_count']} | warnings={report['warning_count']}"
        )
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['rule']} {f['location']}: {f['evidence']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
