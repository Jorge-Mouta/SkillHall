"""Run static verifier fixture cases without real browser, store, or personal data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = [
    ("code/browser-manifest-adapter", "manifest-cases.json", "audit_manifest_matrix.py"),
    ("code/dynamic-host-dom-adapter", "dom-cases.json", "audit_dom_adapters.py"),
    ("ops/extension-store-publisher", "package-cases.json", "audit_store_packages.py"),
    ("security/personal-data-scrubber", "privacy-cases.json", "audit_publication_privacy.py"),
]


def run():
    count = 0
    for skill, fixture, verifier in SKILLS:
        folder = ROOT / "skills" / skill
        cases = json.loads((folder / "fixtures" / fixture).read_text(encoding="utf-8"))
        for index, case in enumerate(cases):
            with tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                data = case.get("input")
                if "archives" in case:
                    data = {"packages": []}
                    for browser, entries in case["archives"].items():
                        name = browser + ".zip"
                        with zipfile.ZipFile(base / name, "w") as archive:
                            for key, value in entries.items():
                                archive.writestr(key, json.dumps(value) if isinstance(value, dict) else value)
                        data["packages"].append({"browser": browser, "archive": name})
                evidence = base / "evidence.json"
                evidence.write_text(json.dumps(data), encoding="utf-8")
                initial = {path.name: path.read_bytes() for path in base.iterdir()}
                result = subprocess.run(
                    [sys.executable, str(folder / "scripts" / verifier), "--input", str(evidence), "--format", "json"],
                    capture_output=True, text=True, check=False,
                )
                report = json.loads(result.stdout)
                expected = case["status"]
                assert report["status"] == expected, (skill, index, report)
                assert result.returncode == {"PASS": 0, "WARN": 0, "FAIL": 1, "ERROR": 2}[expected], (skill, index)
                assert initial == {path.name: path.read_bytes() for path in base.iterdir()}
                count += 1
    print(f"{count} deterministic fixture checks passed")


if __name__ == "__main__":
    run()
