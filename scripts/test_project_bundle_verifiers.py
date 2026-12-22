"""Run synthetic cases for the project bundle expansion."""
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = [
    "ops/package-artifact-auditor",
    "data/training-serving-parity-auditor",
    "research/review-screening-auditor",
    "writing/assessment-alignment-auditor",
    "data/chart-report-binding-auditor",
]


def build_archive(case, base):
    data = case["input"]
    filename = data["archive"]
    path = base / filename
    assert path.parent.resolve() == base.resolve(), filename
    entries = {name: content.encode("utf-8") for name, content in case["archive_entries"].items()}
    if data["kind"] == "wheel":
        if case.get("auto_record"):
            metadata = [name for name in entries if name.endswith(".dist-info/METADATA")]
            assert len(metadata) == 1
            record = metadata[0].removesuffix("METADATA") + "RECORD"
            buffer = io.StringIO(newline="")
            writer = csv.writer(buffer, lineterminator="\n")
            for name, content in entries.items():
                digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode("ascii").rstrip("=")
                writer.writerow([name, "sha256=" + digest, len(content)])
            writer.writerow([record, "", ""])
            entries[record] = buffer.getvalue().encode("utf-8")
        with zipfile.ZipFile(path, "w") as archive:
            for name, content in entries.items():
                archive.writestr(name, content)
    elif data["kind"] == "npm":
        with tarfile.open(path, "w:gz") as archive:
            for name, content in entries.items():
                info = tarfile.TarInfo(name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
    else:
        raise AssertionError(data["kind"])


def main():
    count = 0
    for skill in SKILLS:
        folder = ROOT / "skills" / skill
        cases = json.loads((folder / "fixtures/cases.json").read_text(encoding="utf-8"))
        for index, case in enumerate(cases):
            with tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                if "archive_entries" in case:
                    build_archive(case, base)
                evidence = base / "evidence.json"
                evidence.write_text(json.dumps(case["input"]), encoding="utf-8")
                initial = {path.name: path.read_bytes() for path in base.iterdir()}
                result = subprocess.run(
                    [sys.executable, str(folder / "scripts/audit.py"), "--input", str(evidence), "--format", "json"],
                    capture_output=True, text=True, timeout=30, check=False,
                )
                report = json.loads(result.stdout)
                expected = case["status"]
                assert report["status"] == expected, (skill, index, report)
                assert result.returncode == {"PASS": 0, "WARN": 0, "FAIL": 1, "ERROR": 2}[expected], (skill, index, result)
                if case.get("kind"):
                    assert case["kind"] in {finding["kind"] for finding in report["findings"]}, (skill, index, report)
                assert initial == {path.name: path.read_bytes() for path in base.iterdir()}
                count += 1
    print(f"{count} deterministic project-bundle fixture checks passed")


if __name__ == "__main__":
    main()
