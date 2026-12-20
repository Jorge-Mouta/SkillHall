#!/usr/bin/env python3
"""Offline validator for hash-pinned manuscript session handoff packets.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

REQUIRED_SECTIONS = [
    "## Session State",
    "## Pinned Files",
    "## Active Doctrine & Open Sweeps",
    "## Do Not Touch / Invariants",
    "## Next Atomic Task",
]
PIN_ROW_RE = re.compile(r"^\|\s*`?([^|`\s]+)`?\s*\|\s*`?([0-9a-fA-F]{64})`?\s*\|")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_handoff(packet: Path, root: Path) -> Dict[str, object]:
    text = packet.read_text(encoding="utf-8", errors="replace")
    findings: List[Dict[str, str]] = []

    for sec in REQUIRED_SECTIONS:
        if sec not in text:
            findings.append({"severity": "BLOCKER-SCHEMA", "detail": f"Missing required section: {sec}"})

    pinned_count = 0
    for idx, line in enumerate(text.splitlines(), start=1):
        m = PIN_ROW_RE.match(line.strip())
        if not m:
            continue
        pinned_count += 1
        rel, expected_hash = m.group(1), m.group(2).lower()
        target = root / rel
        if not target.is_file():
            findings.append({"severity": "MISSING-ARTIFACT", "detail": f"Line {idx}: pinned file not found: {rel}"})
            continue
        actual_hash = sha256_file(target)
        if actual_hash != expected_hash:
            findings.append({
                "severity": "STALE-HANDOFF",
                "detail": f"Line {idx}: SHA-256 mismatch on {rel} (expected {expected_hash[:12]}..., actual {actual_hash[:12]}...)",
            })

    if pinned_count == 0:
        findings.append({"severity": "BLOCKER-SCHEMA", "detail": "No SHA-256 pinned file rows found in `## Pinned Files`."})

    return {
        "status": "PASS" if not findings else "FAIL",
        "pinned_files_checked": pinned_count,
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Verify manuscript handoff packet sections and file SHA-256 hashes.")
    parser.add_argument("packet", help="Path to HANDOFF.md")
    parser.add_argument("--root", default=".", help="Workspace root directory for resolving pinned paths")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check (default)")
    args = parser.parse_args(argv)

    packet = Path(args.packet)
    root = Path(args.root)
    if not packet.is_file() or not root.is_dir():
        print("ERROR: Handoff packet file and root directory must exist.", file=sys.stderr)
        return 2

    report = verify_handoff(packet, root)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"STATUS: {report['status']} | pinned={report['pinned_files_checked']} | findings={report['finding_count']}")
        for f in report["findings"]:
            print(f"  [{f['severity']}] {f['detail']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
