#!/usr/bin/env python3
"""Offline static scanner for common application security sinks and secret literals.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

SINK_RULES = [
    ("SQL-INJECTION-SINK", "HIGH", re.compile(r"(?i)(execute|query)\(\s*(f[\"']|[\"'][^\"']*[\"']\s*[\+%])")),
    ("CMD-INJECTION-SINK", "CRITICAL", re.compile(r"(os\.system\(|subprocess\.[A-Za-z_]+\([^)]*shell\s*=\s*True|child_process\.exec\()")),
    ("UNSAFE-DESERIALIZE", "HIGH", re.compile(r"(pickle\.loads?\(|yaml\.load\((?![^)]*SafeLoader))")),
    ("DYNAMIC-EVAL-SINK", "HIGH", re.compile(r"\b(eval|exec)\s*\(")),
    ("HARDCODED-SECRET", "CRITICAL", re.compile(r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----)")),
    ("XSS-INNERHTML-SINK", "MEDIUM", re.compile(r"\.innerHTML\s*=|dangerouslySetInnerHTML")),
]

CODE_EXTS = {".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".java", ".rb", ".php", ".sql"}


def scan_codebase(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(
        p for p in target.rglob("*") if p.is_file() and p.suffix.lower() in CODE_EXTS
    )
    leads: List[Dict[str, object]] = []
    for fp in files:
        if any(part in {"node_modules", ".git", "__pycache__", "venv", ".venv"} for part in fp.parts):
            continue
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        text = fp.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), start=1):
            for cls, sev, pat in SINK_RULES:
                if pat.search(line):
                    leads.append({
                        "severity": sev,
                        "class": cls,
                        "location": f"{rel}:{idx}",
                        "snippet": line.strip()[:120],
                    })
    return {
        "files_scanned": len(files),
        "lead_count": len(leads),
        "status": "PASS" if not leads else "LEADS_FOUND",
        "leads": leads,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Static security sink & secret lead scanner.")
    parser.add_argument("target", help="Source file or directory to scan")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only scan (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = scan_codebase(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | files={report['files_scanned']} | leads={report['lead_count']}")
        for lead in report["leads"]:
            print(f"  [{lead['severity']}] {lead['class']} {lead['location']}: {lead['snippet']}")
    return 0 if report["lead_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
