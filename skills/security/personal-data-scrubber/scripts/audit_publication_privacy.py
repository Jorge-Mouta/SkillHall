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


import re


def audit(data, base):
    findings = []
    approved = set(records(data, "approved_identities"))
    for index, commit in enumerate(records(data, "commits")):
        if commit["author"] not in approved or commit["committer"] not in approved:
            findings.append(finding(["commits", index], "unapproved-identity"))
    for key in ("files", "assets"):
        for index, item in enumerate(records(data, key)):
            location = [key, index]
            content = item["text"]
            if content is None:
                findings.append(finding(location, "uninspected-content"))
                content = ""
            value = (item["path"] + " " + content).replace(chr(92), "/")
            if re.search(r"(?i)(?:[A-Z]:/Users/|/home/|/Users/)[^/\s]+", value):
                findings.append(finding(location, "personal-home-path"))
            if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", value):
                findings.append(finding(location, "email-review"))
    for index, item in enumerate(records(data, "user_data")):
        if not isinstance(item["real_user_data"], bool):
            raise ValueError("Invalid data classification")
        consent = item["consent"]
        if item["real_user_data"] and (not consent or consent.get("artifact") != item["artifact"] or consent.get("destination") != item["destination"] or not consent.get("record")):
            findings.append(finding(["user_data", index], "missing-specific-consent"))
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
