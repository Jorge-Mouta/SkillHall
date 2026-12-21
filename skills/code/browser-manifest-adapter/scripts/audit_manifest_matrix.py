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
    if not records(data, "targets"):
        return [finding(None, "empty-evidence")]
    for index, target in enumerate(records(data, "targets")):
        browser = target["browser"].lower()
        manifest = target["manifest"]
        version = manifest["manifest_version"]
        if browser not in {"chrome", "edge", "firefox"} or version not in ({2, 3} if browser == "firefox" else {3}):
            findings.append(finding(index, "unsupported-manifest"))
        if target["install_mode"] not in {"temporary", "unpacked", "signed", "store"}:
            findings.append(finding(index, "unknown-install-mode"))
        if version == 2 and not target.get("mv2_rationale"):
            findings.append(finding(index, "missing-mv2-rationale"))
        declared = set(manifest.get("host_permissions", []) if version == 3 else manifest.get("permissions", []))
        for script in manifest.get("content_scripts", []):
            declared.update(script.get("matches", []))
        required = set(records(target, "required_hosts"))
        grants = target["observed_grants"]
        for pattern in declared | required | set(grants or []):
            if pattern in {"<all_urls>", "*://*/*"} or "://*" in pattern:
                findings.append(finding(index, "broad-host"))
        if not required <= declared:
            findings.append(finding(index, "missing-host-declaration"))
        if grants is None or not required <= set(grants):
            findings.append(finding(index, "grant-unverified", "warning"))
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
