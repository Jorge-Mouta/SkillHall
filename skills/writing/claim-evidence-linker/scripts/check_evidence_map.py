#!/usr/bin/env python3
"""Read-only structural and exact-anchor checks for a claim-evidence map."""

import argparse
import json
import re
from pathlib import Path


STATUSES = {"SUPPORTED", "OVERBROAD", "UNSUPPORTED", "UNVERIFIED"}
CLAIM_FIELDS = {"id", "location", "claim", "status", "source_anchor", "excerpt", "reason"}


def check(data):
    if not isinstance(data, dict):
        return ["Expected an object with draft, sources and claims fields."]
    draft = data.get("draft")
    sources = data.get("sources")
    claims = data.get("claims")
    if not isinstance(draft, dict) or not draft or any(not k.strip() or not isinstance(v, str) or not v.strip() for k, v in draft.items()):
        return ["draft must map non-empty locations to original text."]
    if not isinstance(sources, dict) or any(v is not None and not isinstance(v, str) for v in sources.values()):
        return ["sources must map anchors to text or null."]
    if not isinstance(claims, list):
        return ["claims must be a list."]

    issues = []
    seen = set()
    for index, item in enumerate(claims, start=1):
        if not isinstance(item, dict) or not CLAIM_FIELDS.issubset(item):
            issues.append(f"Claim record {index} must contain all required fields.")
            continue
        claim_id = item.get("id")
        if not isinstance(claim_id, str) or not re.fullmatch(r"C\d{3,}", claim_id) or claim_id in seen:
            issues.append(f"Claim record {index} has an invalid or duplicate ID.")
            continue
        seen.add(claim_id)
        loc = item.get("location")
        quote = item.get("claim")
        anchor = item.get("source_anchor")
        excerpt = item.get("excerpt")
        status = item.get("status")
        reason = item.get("reason")
        if not isinstance(loc, str) or loc not in draft or not isinstance(quote, str) or not quote.strip() or quote not in draft[loc]:
            issues.append(f"{claim_id}: claim quote is missing from its draft location.")
        if not isinstance(status, str) or status not in STATUSES:
            issues.append(f"{claim_id}: invalid evidence status.")
            continue
        if not isinstance(reason, str) or not reason.strip():
            issues.append(f"{claim_id}: missing evidence reason.")
        if anchor is not None and (not isinstance(anchor, str) or not anchor.strip()):
            issues.append(f"{claim_id}: source_anchor must be non-empty text or null.")
            continue
        if excerpt is not None and (not isinstance(excerpt, str) or not excerpt.strip()):
            issues.append(f"{claim_id}: excerpt must be non-empty text or null.")
            continue
        if status in {"SUPPORTED", "OVERBROAD"} and (anchor is None or excerpt is None):
            issues.append(f"{claim_id}: {status} requires an inspected anchor and excerpt.")
        if status == "UNSUPPORTED" and (anchor is not None or excerpt is not None):
            issues.append(f"{claim_id}: UNSUPPORTED requires no candidate evidence anchor or excerpt.")
        if status == "UNVERIFIED" and anchor is None:
            issues.append(f"{claim_id}: UNVERIFIED requires a candidate evidence anchor.")
        if excerpt is not None and (anchor is None or not isinstance(sources.get(anchor), str) or excerpt not in sources[anchor]):
            issues.append(f"{claim_id}: source excerpt is missing from its inspected anchor.")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--format", choices=("json",), default="json")
    parser.add_argument("--dry-run", action="store_true", help="Run the same read-only checks.")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "ERROR", "issues": [str(exc)]}, ensure_ascii=False))
        return 2
    issues = check(data)
    print(json.dumps({"status": "FAIL" if issues else "PASS", "issues": issues}, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
