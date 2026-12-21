import argparse
import json
from pathlib import Path


def records(data, key):
    value = data[key]
    if not isinstance(value, list):
        raise ValueError("Expected list")
    return value


def finding(index, kind, severity="error"):
    return {"record": index, "kind": kind, "severity": severity}


def audit(data, base):
    findings = []
    if not records(data, "snapshots"):
        return [finding(None, "empty-evidence")]
    for snapshot_index, snapshot in enumerate(records(data, "snapshots")):
        record_ids, container_ids = set(), set()
        for index, record in enumerate(records(snapshot, "records")):
            location = [snapshot_index, index]
            owner = record["id"]
            candidates = records(record, "candidates")
            expected = record["expected_target"]
            selected = record["selected_target"]
            containers = records(record, "containers")
            if owner in record_ids:
                findings.append(finding(location, "duplicate-record"))
            record_ids.add(owner)
            if selected != expected:
                findings.append(finding(location, "wrong-target"))
            if selected is not None:
                matches = [item for item in candidates if item["id"] == selected]
                if len(matches) != 1 or matches[0]["owner"] != owner or selected in records(record, "decoys"):
                    findings.append(finding(location, "invalid-target-ownership"))
            if len(containers) != int(expected is not None):
                findings.append(finding(location, "wrong-container-count"))
            for container in containers:
                if container["owner"] != owner or container["id"] in container_ids:
                    findings.append(finding(location, "invalid-container-ownership"))
                container_ids.add(container["id"])
            if record.get("retained_container") is not None and record["retained_container"] not in {item["id"] for item in containers}:
                findings.append(finding(location, "lost-retained-container"))
    return findings

def main():
    parser = argparse.ArgumentParser(description="Read-only evidence audit.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--format", choices=["json"], default="json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        findings = audit(data, args.input.parent)
        status = "FAIL" if any(item["severity"] == "error" for item in findings) else "WARN" if findings else "PASS"
        code = 1 if status == "FAIL" else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        findings = [{"severity": "error", "kind": "invalid-input"}]
        status, code = "ERROR", 2
    print(json.dumps({"status": status, "findings": findings}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
