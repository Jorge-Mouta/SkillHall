#!/usr/bin/env python3
"""Deterministic, offline, read-only CI flakiness auditor.

Python 3.10+ stdlib only. Zero network, subprocess, eval/exec, or os imports.

Scans CI logs (.log, .txt), test scripts (.py, .js, .ts), and CI YAML (.yml, .yaml):
  - Flaky log signatures: EADDRINUSE, Rate limit exceeded, 429 Too Many Requests,
    deadlock detected (CRITICAL); ETIMEDOUT, ConnectionRefusedError, TimeoutError (MODERATE)
  - Hardcoded non-ephemeral test ports in test files (MODERATE)
  - Fixed shared /tmp/ file paths without unique temp dirs in test files (MODERATE)
  - Wall-clock datetime.now() / Date.now() comparisons without frozen clock (MODERATE)
  - Unseeded random. / Math.random() in test files (MODERATE)
  - continue-on-error: true masking failures in CI YAML (CRITICAL)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
}

LOG_EXTENSIONS: Set[str] = {".log", ".txt"}
TEST_SCRIPT_EXTENSIONS: Set[str] = {".py", ".js", ".ts"}
YAML_EXTENSIONS: Set[str] = {".yml", ".yaml"}
ALL_EXTENSIONS: Set[str] = LOG_EXTENSIONS | TEST_SCRIPT_EXTENSIONS | YAML_EXTENSIONS

MAX_FILE_BYTES = 2_097_152
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

LOG_SIGNATURES: Tuple[Tuple[str, str, str, str, str], ...] = (
    (
        r"\bEADDRINUSE\b",
        "CRITICAL",
        "FLAKY_LOG_PORT_IN_USE",
        "port-collision",
        "Bind ephemeral port 0 per worker instead of a hardcoded port.",
    ),
    (
        r"(?i)\bRate limit exceeded\b",
        "CRITICAL",
        "FLAKY_LOG_RATE_LIMIT",
        "external-network",
        "Cache/stub upstream calls or mirror immutable fixtures to avoid live rate limits.",
    ),
    (
        r"(?i)\b429\s+Too Many Requests\b",
        "CRITICAL",
        "FLAKY_LOG_RATE_LIMIT",
        "external-network",
        "Eliminate live third-party dependency in tests or add local fixture replay.",
    ),
    (
        r"(?i)\bdeadlock detected\b",
        "CRITICAL",
        "FLAKY_LOG_DEADLOCK",
        "timing-race",
        "Isolate DB/resource locks per test and enforce consistent lock ordering.",
    ),
    (
        r"\bETIMEDOUT\b",
        "MODERATE",
        "FLAKY_LOG_TIMEOUT",
        "timing-race",
        "Replace blind retries/sleeps with explicit readiness polling and bounded stubs.",
    ),
    (
        r"\bConnectionRefusedError\b",
        "MODERATE",
        "FLAKY_LOG_CONNECTION_REFUSED",
        "timing-race",
        "Wait for the local service readiness probe before starting client assertions.",
    ),
    (
        r"\bTimeoutError\b",
        "MODERATE",
        "FLAKY_LOG_TIMEOUT",
        "timing-race",
        "Synchronize on explicit completion events and verify service startup latency.",
    ),
)

HARDCODED_PORT_RE = re.compile(
    r"(?i)(?:127\.0\.0\.1|localhost):([1-9]\d{1,4})\b|\bport\s*[:=]\s*([1-9]\d{1,4})\b"
)
SHARED_TMP_RE = re.compile(
    r"(?P<path>/tmp/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*)"
)
WALL_CLOCK_RE = re.compile(r"\b(?:datetime\.now\s*\(|Date\.now\s*\()")
RANDOM_PY_RE = re.compile(r"\brandom\.[a-zA-Z_]\w*\s*\(")
RANDOM_JS_RE = re.compile(r"\bMath\.random\s*\(")
CONTINUE_ON_ERROR_RE = re.compile(r"(?i)^\s*continue-on-error\s*:\s*['\"]?true['\"]?\s*(?:#.*)?$")

CLOCK_FREEZE_HINT_RE = re.compile(
    r"(?i)(freezegun|freeze_time|time_machine|useFakeTimers|setSystemTime|fake_clock|clock_mock)"
)
PY_SEED_HINT_RE = re.compile(r"\brandom\.seed\s*\(|\brandom\.Random\s*\([^)\s]")
JS_SEED_HINT_RE = re.compile(r"(?i)(seedrandom|faker\.seed|srand|seededRandom)")
TMP_SAFE_HINT_RE = re.compile(
    r"(?i)(mkdtemp|tempfile|tmp_path|TemporaryDirectory|tmpdir|uuid|\$\{|%s|format\()"
)
TEST_DIR_NAMES: Set[str] = {"test", "tests", "__tests__", "spec", "specs", "e2e"}


@dataclass
class Finding:
    severity: str
    code: str
    flake_class: str
    path: str
    line: int
    evidence: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only CI flakiness auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target file or directory containing CI logs, tests, or pipeline YAML.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without exiting non-zero on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def iter_files(root: Path) -> Iterable[Path]:
    stack: List[Path] = [root]
    while stack:
        current = stack.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in SKIP_DIRS:
                    stack.append(entry)
            elif entry.is_file() and entry.suffix.lower() in ALL_EXTENSIONS:
                yield entry


def is_test_file(path: Path, single_file_mode: bool) -> bool:
    if single_file_mode:
        return True
    name = path.name.lower()
    if name.startswith("test_") or "_test." in name or ".test." in name or ".spec." in name:
        return True
    lower_parts = {p.lower() for p in path.parts[:-1]}
    return bool(lower_parts & TEST_DIR_NAMES)


def read_text_safe(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def strip_comment(line: str, ext: str) -> str:
    stripped = line.lstrip()
    if ext == ".py" and stripped.startswith("#"):
        return ""
    if ext in (".js", ".ts") and (stripped.startswith("//") or stripped.startswith("*")):
        return ""
    if ext in YAML_EXTENSIONS and stripped.startswith("#"):
        return ""
    return line


def audit_log(text: str, rel: str, findings: List[Finding]) -> None:
    seen_codes_lines: Set[Tuple[str, int]] = set()
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        snippet = raw_line.strip()[:160]
        if not snippet:
            continue
        for pattern, severity, code, flake_class, suggestion in LOG_SIGNATURES:
            if re.search(pattern, raw_line):
                key = (code, lineno)
                if key not in seen_codes_lines:
                    seen_codes_lines.add(key)
                    findings.append(
                        Finding(
                            severity=severity,
                            code=code,
                            flake_class=flake_class,
                            path=rel,
                            line=lineno,
                            evidence=snippet,
                            suggestion=suggestion,
                        )
                    )


def audit_test_script(text: str, rel: str, ext: str, findings: List[Finding]) -> None:
    has_clock_freeze = bool(CLOCK_FREEZE_HINT_RE.search(text))
    has_py_seed = bool(PY_SEED_HINT_RE.search(text))
    has_js_seed = bool(JS_SEED_HINT_RE.search(text))

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = strip_comment(raw_line, ext)
        if not line.strip():
            continue
        snippet = raw_line.strip()[:160]

        port_match = HARDCODED_PORT_RE.search(line)
        if port_match:
            port_val = port_match.group(1) or port_match.group(2)
            if port_val and port_val != "0":
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HARDCODED_TEST_PORT",
                        flake_class="port-collision",
                        path=rel,
                        line=lineno,
                        evidence=snippet,
                        suggestion="Bind ephemeral port 0 and read the assigned port dynamically.",
                    )
                )

        tmp_match = SHARED_TMP_RE.search(line)
        if tmp_match and not TMP_SAFE_HINT_RE.search(line):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SHARED_TMP_PATH",
                    flake_class="filesystem-collision",
                    path=rel,
                    line=lineno,
                    evidence=snippet,
                    suggestion="Use a unique per-test temp directory (e.g. tmp_path, TemporaryDirectory, mkdtemp).",
                )
            )

        if WALL_CLOCK_RE.search(line) and not has_clock_freeze:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="WALL_CLOCK_COMPARISON",
                    flake_class="clock-timezone",
                    path=rel,
                    line=lineno,
                    evidence=snippet,
                    suggestion="Inject or freeze the clock in UTC instead of calling wall-clock time directly.",
                )
            )

        if ext == ".py" and RANDOM_PY_RE.search(line) and not has_py_seed:
            if "random.seed" not in line:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="UNSEEDED_RANDOMNESS",
                        flake_class="unseeded-randomness",
                        path=rel,
                        line=lineno,
                        evidence=snippet,
                        suggestion="Use a seeded RNG instance and log the seed on test failure.",
                    )
                )

        if ext in (".js", ".ts") and RANDOM_JS_RE.search(line) and not has_js_seed:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNSEEDED_RANDOMNESS",
                    flake_class="unseeded-randomness",
                    path=rel,
                    line=lineno,
                    evidence=snippet,
                    suggestion="Replace Math.random() with a deterministic seeded generator in tests.",
                )
            )


def audit_yaml(text: str, rel: str, findings: List[Finding]) -> None:
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = strip_comment(raw_line, ".yml")
        if not line.strip():
            continue
        if CONTINUE_ON_ERROR_RE.match(line):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="CI_CONTINUE_ON_ERROR",
                    flake_class="ci-masking",
                    path=rel,
                    line=lineno,
                    evidence=raw_line.strip()[:160],
                    suggestion="Remove continue-on-error: true; fix the flake or apply bounded test-level quarantine.",
                )
            )


def format_text(payload: Dict[str, object]) -> str:
    summary = payload["summary"]
    assert isinstance(summary, dict)
    lines = [
        f"CI Flakiness Audit: {payload['target']}",
        (
            f"Verdict: {summary['verdict']} | "
            f"files={summary['files_scanned']} | "
            f"critical={summary['critical']} | "
            f"moderate={summary['moderate']} | "
            f"minor={summary['minor']} | "
            f"dry_run={payload['dry_run']}"
        ),
    ]
    findings = payload["findings"]
    assert isinstance(findings, list)
    for item in findings:
        assert isinstance(item, dict)
        lines.append(
            f"[{item['severity']}] {item['code']} ({item['flake_class']}) "
            f"{item['path']}:{item['line']} - {item['evidence']} | Fix: {item['suggestion']}"
        )
    if not findings:
        lines.append("No flaky CI signatures or nondeterministic test patterns found.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    if not target.exists():
        sys.stderr.write(f"Error: target path does not exist: {target}\n")
        return 2

    single_file = target.is_file()
    files = [target] if single_file else list(iter_files(target))
    base_dir = target.parent if single_file else target

    findings: List[Finding] = []
    files_scanned = 0

    for file_path in files:
        ext = file_path.suffix.lower()
        if ext not in ALL_EXTENSIONS:
            continue
        text = read_text_safe(file_path)
        if text is None:
            continue
        files_scanned += 1
        try:
            rel = file_path.relative_to(base_dir).as_posix()
        except ValueError:
            rel = file_path.name

        if ext in LOG_EXTENSIONS:
            audit_log(text, rel, findings)
        elif ext in YAML_EXTENSIONS:
            audit_yaml(text, rel, findings)
        elif ext in TEST_SCRIPT_EXTENSIONS and is_test_file(file_path, single_file):
            audit_test_script(text, rel, ext, findings)

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.path, f.line, f.code))
    critical = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in findings if f.severity == "MODERATE")
    minor = sum(1 for f in findings if f.severity == "MINOR")
    verdict = "BLOCKED" if critical > 0 else ("FLAKY" if (moderate + minor) > 0 else "CLEAN")

    payload = {
        "target": str(target),
        "dry_run": bool(args.dry_run),
        "status": "PASS" if (args.dry_run or critical == 0) else "FAIL",
        "summary": {
            "verdict": verdict,
            "files_scanned": files_scanned,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        sys.stdout.write(format_text(payload) + "\n")

    if args.dry_run or critical == 0:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
