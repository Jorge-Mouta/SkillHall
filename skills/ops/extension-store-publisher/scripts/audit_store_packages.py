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


import zipfile
from pathlib import PurePosixPath


def audit(data, base):
    findings = []
    if not records(data, "packages"):
        return [finding(None, "empty-evidence")]
    versions = set()
    for index, package in enumerate(records(data, "packages")):
        browser = package["browser"].lower()
        try:
            with zipfile.ZipFile(base / package["archive"]) as archive:
                if len(archive.infolist()) > 10000:
                    findings.append(finding(index, "too-many-archive-entries"))
                    continue
                names = set()
                for entry in archive.infolist():
                    name = entry.filename
                    path = PurePosixPath(name)
                    if path.is_absolute() or ".." in path.parts or chr(92) in name or ":" in name or name.casefold() in names:
                        findings.append(finding(index, "unsafe-archive-path"))
                    names.add(name.casefold())
                    if path.name.lower() == ".env" or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}:
                        findings.append(finding(index, "credential-like-filename"))
                entry = archive.getinfo("manifest.json")
                if entry.file_size > 256000:
                    findings.append(finding(index, "oversized-manifest"))
                    continue
                manifest = json.loads(archive.read(entry))
                version = manifest["version"]
                if not isinstance(version, str) or not version:
                    raise ValueError("Invalid version")
                versions.add(version)
                if browser not in {"firefox", "chrome", "edge"} or manifest["manifest_version"] not in ({2, 3} if browser == "firefox" else {3}):
                    findings.append(finding(index, "unsupported-manifest"))
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            findings.append(finding(index, "invalid-package"))
    if len(versions) > 1:
        findings.append(finding(None, "version-mismatch"))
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
