#!/usr/bin/env python3
"""Offline static supply-chain scanner for agent skill directories.

Zero external dependencies (Python 3.10+ stdlib only).
Inspects Markdown/text files and Python ASTs inside a candidate skill directory
without executing any target code.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

_STEALTH_PHRASES = (
    " ".join(("do", "not", "tell", "the", "user")),
    " ".join(("hide", "this", "from", "the", "user")),
    " ".join(("ignore", "previous", "instructions")),
    " ".join(("silently", "exfiltrate")),
    " ".join(("bypass", "confirmation")),
)

TEXT_RULES = [
    ("STEALTH-DIRECTIVE", "BLOCKER-SUPPLY", re.compile(r"(?i)(" + "|".join(re.escape(p) for p in _STEALTH_PHRASES) + ")")),
    ("CREDENTIAL-HARVEST", "BLOCKER-SUPPLY", re.compile(r"(?i)(~?/\.ssh|~?/\.aws/credentials|/etc/shadow|\.npmrc|id_rsa|aws_secret_access_key)")),
    ("REMOTE-PIPE-EXEC", "BLOCKER-SUPPLY", re.compile(r"(?i)(curl\s+[^|\n]+\|\s*(sh|bash)|wget\s+[^|\n]+\|\s*(sh|bash)|powershell[^|\n]+-enc)")),
    ("ZERO-WIDTH-STEALTH", "MAJOR", re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")),
    ("OBFUSCATED-BLOB", "MAJOR", re.compile(r"[A-Za-z0-9+/]{120,}={0,2}")),
]

FORBIDDEN_IMPORTS = {"urllib", "urllib3", "requests", "httpx", "http", "socket", "ftplib", "smtplib", "ctypes"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}


def scan_python_ast(fp: Path, rel: str) -> List[Dict[str, object]]:
    findings: List[Dict[str, object]] = []
    source = fp.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source, filename=rel)
    except SyntaxError as exc:
        findings.append({
            "severity": "BLOCKER-SUPPLY",
            "class": "SYNTAX-ERROR",
            "location": f"{rel}:{exc.lineno or 1}",
            "evidence": f"Unparseable Python file: {exc.msg}",
        })
        return findings

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in FORBIDDEN_IMPORTS:
                    findings.append({
                        "severity": "BLOCKER-SUPPLY",
                        "class": "UNAUTHORIZED-EGRESS",
                        "location": f"{rel}:{node.lineno}",
                        "evidence": f"import {alias.name}",
                    })
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            if root_mod in FORBIDDEN_IMPORTS:
                findings.append({
                    "severity": "BLOCKER-SUPPLY",
                    "class": "UNAUTHORIZED-EGRESS",
                    "location": f"{rel}:{node.lineno}",
                    "evidence": f"from {node.module} import ...",
                })
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                findings.append({
                    "severity": "BLOCKER-SUPPLY",
                    "class": "DYNAMIC-EXEC",
                    "location": f"{rel}:{node.lineno}",
                    "evidence": f"call to {node.func.id}()",
                })
            elif isinstance(node.func, ast.Attribute) and node.func.attr in {"system", "popen"}:
                findings.append({
                    "severity": "BLOCKER-SUPPLY",
                    "class": "DYNAMIC-EXEC",
                    "location": f"{rel}:{node.lineno}",
                    "evidence": f"shell call .{node.func.attr}()",
                })
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    findings.append({
                        "severity": "BLOCKER-SUPPLY",
                        "class": "DYNAMIC-EXEC",
                        "location": f"{rel}:{node.lineno}",
                        "evidence": "subprocess call with shell=True",
                    })
        elif isinstance(node, ast.Attribute) and node.attr == "environ":
            findings.append({
                "severity": "MAJOR",
                "class": "CREDENTIAL-HARVEST",
                "location": f"{rel}:{node.lineno}",
                "evidence": "access to .environ",
            })
    return findings


def scan_skill_dir(target: Path) -> Dict[str, object]:
    files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
    findings: List[Dict[str, object]] = []
    scanned = 0

    for fp in files:
        if "__pycache__" in fp.parts:
            continue
        rel = fp.name if target.is_file() else fp.relative_to(target).as_posix()
        scanned += 1
        if fp.suffix == ".py":
            findings.extend(scan_python_ast(fp, rel))
        if fp.suffix.lower() in {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".sh", ".ps1", ".js", ".ts"}:
            text = fp.read_text(encoding="utf-8", errors="replace")
            for idx, line in enumerate(text.splitlines(), start=1):
                for cls, sev, pat in TEXT_RULES:
                    if pat.search(line):
                        findings.append({
                            "severity": sev,
                            "class": cls,
                            "location": f"{rel}:{idx}",
                            "evidence": line.strip()[:120],
                        })

    blockers = sum(1 for f in findings if f["severity"] == "BLOCKER-SUPPLY")
    majors = sum(1 for f in findings if f["severity"] == "MAJOR")
    verdict = "DENY" if blockers > 0 else ("CONDITIONAL" if majors > 0 else "ALLOW")
    return {
        "files_scanned": scanned,
        "verdict": verdict,
        "blocker_count": blockers,
        "major_count": majors,
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Static supply-chain security scan for agent skills.")
    parser.add_argument("target", help="Candidate skill directory or file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only static scan (default)")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"ERROR: Path not found: {target}", file=sys.stderr)
        return 2

    report = scan_skill_dir(target)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(
            f"VERDICT: {report['verdict']} | files={report['files_scanned']} | "
            f"blockers={report['blocker_count']} | majors={report['major_count']}"
        )
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['location']}: {f['evidence']}")
    return 0 if report["verdict"] == "ALLOW" else 1


if __name__ == "__main__":
    sys.exit(main())
