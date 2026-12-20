#!/usr/bin/env python3
"""Offline JSON Schema contract drift & PII exposure auditor.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

PII_FIELD_RE = re.compile(r"(?i)(email|phone|ssn|passport|tax_id|date_of_birth|dob|ip_address|credit_card)")


def diff_schemas(v1: Dict[str, object], v2: Dict[str, object]) -> Dict[str, object]:
    p1 = v1.get("properties") or {}
    p2 = v2.get("properties") or {}
    r1 = set(v1.get("required") or [])
    r2 = set(v2.get("required") or [])

    findings: List[Dict[str, str]] = []

    for field, spec1 in p1.items():
        if field not in p2:
            findings.append({
                "severity": "BLOCKER-SCHEMA",
                "class": "BREAKING-REMOVAL",
                "field": field,
                "detail": f"Removed field (was {spec1.get('type')})",
            })
            continue
        spec2 = p2[field]
        if spec1.get("type") != spec2.get("type"):
            findings.append({
                "severity": "BLOCKER-SCHEMA",
                "class": "BREAKING-TYPE",
                "field": field,
                "detail": f"Type changed {spec1.get('type')} -> {spec2.get('type')}",
            })
        u1, u2 = spec1.get("unit"), spec2.get("unit")
        if u1 and u2 and u1 != u2:
            findings.append({
                "severity": "BLOCKER-UNIT-DRIFT",
                "class": "UNIT-DRIFT",
                "field": field,
                "detail": f"Unit changed {u1} -> {u2} without field rename",
            })

    for field in sorted(r2 - r1):
        spec2 = p2.get(field, {})
        if "default" not in spec2:
            findings.append({
                "severity": "BLOCKER-SCHEMA",
                "class": "BREAKING-REQUIRED",
                "field": field,
                "detail": "Newly required field without default value",
            })

    for field, spec2 in p2.items():
        if PII_FIELD_RE.search(field) and not (spec2.get("x-pii") or spec2.get("classification")):
            findings.append({
                "severity": "BLOCKER-PII",
                "class": "PII-UNCLASSIFIED",
                "field": field,
                "detail": "PII-like field lacks x-pii or classification metadata",
            })

    has_pii = any(f["severity"] == "BLOCKER-PII" for f in findings)
    has_break = any(f["severity"] in {"BLOCKER-SCHEMA", "BLOCKER-UNIT-DRIFT"} for f in findings)
    verdict = "PII-BLOCKED" if has_pii else ("BREAKING" if has_break else "BACKWARD-COMPATIBLE")
    return {
        "verdict": verdict,
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Diff baseline and candidate JSON Schemas for breaking drift & PII.")
    parser.add_argument("baseline", help="Baseline v1 JSON Schema file")
    parser.add_argument("candidate", help="Candidate v2 JSON Schema file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only diff (default)")
    args = parser.parse_args(argv)

    b_path, c_path = Path(args.baseline), Path(args.candidate)
    if not b_path.is_file() or not c_path.is_file():
        print("ERROR: Both baseline and candidate schema files must exist.", file=sys.stderr)
        return 2

    v1 = json.loads(b_path.read_text(encoding="utf-8"))
    v2 = json.loads(c_path.read_text(encoding="utf-8"))
    report = diff_schemas(v1, v2)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"VERDICT: {report['verdict']} | findings={report['finding_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['class']} {f['field']}: {f['detail']}")
    return 0 if report["verdict"] == "BACKWARD-COMPATIBLE" else 1


if __name__ == "__main__":
    sys.exit(main())
