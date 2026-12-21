"""Validate a review evidence ledger without executing engine code."""
import argparse
import json
from pathlib import Path
import re

DIMENSIONS = {"state", "mathematics", "receipts", "degradation", "native", "persistence"}
STATUSES = {"pass", "fail", "unknown", "not_applicable"}


def require_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty text")
    return value


def index_records(data, key):
    rows = data[key]
    if not isinstance(rows, list):
        raise ValueError("Expected list")
    result = {}
    for row in rows:
        identity = require_text(row["id"])
        if identity in result:
            raise ValueError("Duplicate record ID")
        result[identity] = row
    return result


def normalized(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def audit(data):
    require_text(data["revision"])
    components = index_records(data, "components")
    boundaries = index_records(data, "boundaries")
    checks = index_records(data, "checks")
    findings = []

    def report(kind, record, severity="error"):
        findings.append({"kind": kind, "record": record, "severity": severity})

    if not components:
        report("empty-component-scope", None)
    if len(components) > 1 and not boundaries:
        report("missing-boundaries", None)
    for component in components.values():
        require_text(component["owner"])
    for identity, boundary in boundaries.items():
        if boundary["producer"] not in components or boundary["consumer"] not in components:
            report("unknown-boundary-endpoint", identity)

    covered_dimensions, covered_components, covered_boundaries = set(), set(), set()
    conclusions = {}
    for identity, check in checks.items():
        dimension = check["dimension"]
        component = check["component"]
        boundary_id = check.get("boundary")
        scenario = require_text(check["scenario"])
        status = check["status"]
        if dimension not in DIMENSIONS or component not in components or status not in STATUSES:
            report("invalid-check-scope", identity)
            continue
        if boundary_id is not None:
            boundary = boundaries.get(boundary_id)
            if boundary is None or component not in (boundary["producer"], boundary["consumer"]):
                report("invalid-boundary-ownership", identity)
                continue
            covered_boundaries.add(boundary_id)
        covered_dimensions.add(dimension)
        covered_components.add(component)

        expected, observed = check["expected"], check["observed"]
        if status in {"pass", "fail"}:
            source = require_text(check["source"])
            reference = require_text(check["reference"])
            if not re.search(r":\d+$", source) or source == reference or expected is None or observed is None:
                report("insufficient-independent-evidence", identity)
            else:
                equal = normalized(expected) == normalized(observed)
                if equal != (status == "pass"):
                    report("inconsistent-comparison", identity)
            if status == "fail":
                report("observed-failure", identity)
        else:
            require_text(check["rationale"])
            if status == "unknown":
                report("unknown-evidence", identity, "warning")
        key = (dimension, boundary_id or component, scenario)
        conclusion = (status, normalized(expected), normalized(observed))
        if key in conclusions and conclusions[key] != conclusion:
            report("conflicting-conclusions", identity)
        conclusions[key] = conclusion

    for dimension in sorted(DIMENSIONS - covered_dimensions):
        report("unreviewed-dimension", dimension)
    for identity in sorted(components.keys() - covered_components):
        report("unreviewed-component", identity)
    for identity in sorted(boundaries.keys() - covered_boundaries):
        report("unreviewed-boundary", identity)
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--format", choices=["json"], default="json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        findings = audit(data)
        status = "FAIL" if any(item["severity"] == "error" for item in findings) else "WARN" if findings else "PASS"
        code = 1 if status == "FAIL" else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        findings = [{"kind": "invalid-ledger", "record": None, "severity": "error"}]
        status, code = "ERROR", 2
    print(json.dumps({"status": status, "findings": findings, "scope": "ledger-consistency-only"}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
