#!/usr/bin/env python3
"""Run the deterministic checker fixtures for the two writing skills."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PACKAGES = (
    ("anti-slop-editor", "check_claim_preservation.py", "preservation-cases.json"),
    ("claim-evidence-linker", "check_evidence_map.py", "evidence-map-cases.json"),
)


def run_checker(script, input_path):
    result = subprocess.run(
        [sys.executable, str(script), "--input", str(input_path), "--format", "json", "--dry-run"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


def verify_package(name, script_name, cases_name):
    package = ROOT / "skills" / "writing" / name
    script = package / "scripts" / script_name
    cases = json.loads((package / "fixtures" / cases_name).read_text(encoding="utf-8"))["cases"]
    with tempfile.TemporaryDirectory(prefix="skillhall-draft-check-") as temp_dir:
        input_path = Path(temp_dir) / "input.json"
        for case in cases:
            input_path.write_text(json.dumps(case["input"], ensure_ascii=False), encoding="utf-8")
            original = input_path.read_bytes()
            code, report = run_checker(script, input_path)
            expected = case["expected"]
            if report["status"] != expected or code != (0 if expected == "PASS" else 1):
                raise AssertionError(f"{name}/{case['id']}: expected {expected}, got {code}, {report}")
            if input_path.read_bytes() != original:
                raise AssertionError(f"{name}/{case['id']}: checker modified its input")
        input_path.write_text("{invalid JSON", encoding="utf-8")
        code, report = run_checker(script, input_path)
        if code != 2 or report["status"] != "ERROR":
            raise AssertionError(f"{name}: expected malformed JSON to fail with exit 2, got {code}, {report}")
    print(f"{name}: {len(cases) + 1}/{len(cases) + 1} checker fixtures passed")


if __name__ == "__main__":
    for package_spec in PACKAGES:
        verify_package(*package_spec)
