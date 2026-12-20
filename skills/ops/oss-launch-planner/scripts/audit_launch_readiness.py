#!/usr/bin/env python3
"""Deterministic, offline, read-only OSS launch-readiness auditor.

Zero external dependencies (Python 3.10+ stdlib only).
Checks README conversion essentials, placeholder/hype hygiene, and optional
static site discoverability artifacts (index.html, robots.txt, sitemap.xml,
and OpenGraph meta tags).

Exit codes:
  0 = PASS (zero CRITICAL findings) or --dry-run
  1 = FAIL (one or more CRITICAL findings)
  2 = Invalid arguments or missing repository directory
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

PLACEHOLDER_PATTERNS: List[Tuple[str, str]] = [
    (r"\bTBD\b", "TBD"),
    (r"\bTODO\b", "TODO"),
    (r"\bComing\s+soon\b", "Coming soon"),
    (r"\bLorem\s+ipsum\b", "Lorem ipsum"),
]

HYPE_PATTERNS: List[Tuple[str, str]] = [
    (r"\brevolutionary\b", "revolutionary"),
    (r"\bgame[- ]changing\b", "game-changing"),
    (r"\bsupercharge\b", "supercharge"),
    (r"\bworld[- ]class\b", "world-class"),
    (r"\b10x\s+faster\b", "10x faster"),
    (r"\bunleash\b", "unleash"),
    (r"\bnext[- ]gen\b", "next-gen"),
]

LICENSE_PATTERN = re.compile(
    r"(?i)(\blicense\b|\bspdx\b|\bmit\b|\bapache[- ]2(?:\.0)?\b|\bgpl[- ]3(?:\.0)?\b|\bagpl[- ]3(?:\.0)?\b|\bmpl[- ]2\.0\b|\bbsd[- ][23][- ]clause\b|\bisc\b)"
)
DEMO_OR_VISUAL_PATTERN = re.compile(
    r"(https?://[^\s)>\"']+|!\[[^\]]*\]\([^)]+\)|<img\s+[^>]*src\s*=)",
    re.IGNORECASE,
)
H1_PATTERN = re.compile(r"^#\s+\S", re.MULTILINE)
FENCE_PATTERN = re.compile(r"^\s*(```|~~~)")
REQUIRED_OG_TAGS = ("og:image", "og:title", "og:description")


@dataclass
class CheckResult:
    id: str
    status: str
    severity: str
    target: str
    detail: str


@dataclass
class Finding:
    id: str
    severity: str
    target: str
    message: str
    line: Optional[int] = None


class MetaTagParser(HTMLParser):
    """Collect non-empty OpenGraph meta tag values from HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.og_tags: Dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag.lower() != "meta":
            return
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs if k}
        key = attr_map.get("property", "") or attr_map.get("name", "")
        key_low = key.lower()
        content = attr_map.get("content", "")
        if key_low in REQUIRED_OG_TAGS and content:
            self.og_tags[key_low] = content


def has_fenced_block_in_first_lines(lines: Sequence[str], max_start_line: int = 80) -> bool:
    """Return True if a closed, non-empty fenced code block begins within the first N lines."""
    limit = min(len(lines), max_start_line)
    idx = 0
    while idx < limit:
        match = FENCE_PATTERN.match(lines[idx])
        if match:
            fence = match.group(1)
            close_idx = idx + 1
            has_content = False
            while close_idx < len(lines):
                if lines[close_idx].lstrip().startswith(fence):
                    if has_content:
                        return True
                    idx = close_idx
                    break
                if lines[close_idx].strip():
                    has_content = True
                close_idx += 1
        idx += 1
    return False


def scan_patterns(
    lines: Sequence[str],
    patterns: Sequence[Tuple[str, str]],
) -> List[Tuple[str, int]]:
    hits: List[Tuple[str, int]] = []
    for line_no, line in enumerate(lines, start=1):
        for pat, label in patterns:
            if re.search(pat, line, re.IGNORECASE):
                hits.append((label, line_no))
    return hits


def run_readme_checks(
    repo_dir: Path,
    checks: List[CheckResult],
    findings: List[Finding],
) -> None:
    readme_path = repo_dir / "README.md"
    if not readme_path.is_file():
        checks.append(
            CheckResult(
                id="readme_exists",
                status="FAIL",
                severity="CRITICAL",
                target="README.md",
                detail="README.md not found in repository root.",
            )
        )
        findings.append(
            Finding(
                id="readme_exists",
                severity="CRITICAL",
                target="README.md",
                message="Missing required README.md in repository root.",
            )
        )
        return

    checks.append(
        CheckResult(
            id="readme_exists",
            status="PASS",
            severity="CRITICAL",
            target="README.md",
            detail="README.md present.",
        )
    )

    try:
        text = readme_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        checks.append(
            CheckResult(
                id="readme_encoding",
                status="FAIL",
                severity="CRITICAL",
                target="README.md",
                detail="README.md is not valid UTF-8.",
            )
        )
        findings.append(
            Finding(
                id="readme_encoding",
                severity="CRITICAL",
                target="README.md",
                message="README.md must be valid UTF-8.",
            )
        )
        return

    lines = text.splitlines()

    if H1_PATTERN.search(text):
        checks.append(
            CheckResult(
                id="readme_h1",
                status="PASS",
                severity="CRITICAL",
                target="README.md",
                detail="H1 heading found.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_h1",
                status="FAIL",
                severity="CRITICAL",
                target="README.md",
                detail="No top-level H1 heading (# Title) found.",
            )
        )
        findings.append(
            Finding(
                id="readme_h1",
                severity="CRITICAL",
                target="README.md",
                message="README.md must include an H1 heading.",
            )
        )

    if has_fenced_block_in_first_lines(lines, max_start_line=80):
        checks.append(
            CheckResult(
                id="readme_quickstart_block",
                status="PASS",
                severity="MODERATE",
                target="README.md",
                detail="Fenced code block found within first 80 lines.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_quickstart_block",
                status="FAIL",
                severity="MODERATE",
                target="README.md",
                detail="No fenced quickstart/install code block found within first 80 lines.",
            )
        )
        findings.append(
            Finding(
                id="readme_quickstart_block",
                severity="MODERATE",
                target="README.md",
                message="Add a copy-paste fenced quickstart/install code block in the first 80 lines of README.md.",
            )
        )

    if DEMO_OR_VISUAL_PATTERN.search(text):
        checks.append(
            CheckResult(
                id="readme_demo_or_visual",
                status="PASS",
                severity="MODERATE",
                target="README.md",
                detail="Live URL or visual asset reference found.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_demo_or_visual",
                status="FAIL",
                severity="MODERATE",
                target="README.md",
                detail="No live demo/docs URL or visual asset found.",
            )
        )
        findings.append(
            Finding(
                id="readme_demo_or_visual",
                severity="MODERATE",
                target="README.md",
                message="Include a live demo/docs URL or visual proof asset in README.md.",
            )
        )

    if LICENSE_PATTERN.search(text):
        checks.append(
            CheckResult(
                id="readme_license",
                status="PASS",
                severity="MODERATE",
                target="README.md",
                detail="License mention found in README.md.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_license",
                status="FAIL",
                severity="MODERATE",
                target="README.md",
                detail="No license mention found in README.md.",
            )
        )
        findings.append(
            Finding(
                id="readme_license",
                severity="MODERATE",
                target="README.md",
                message="State the repository's open-source license clearly in README.md.",
            )
        )

    placeholder_hits = scan_patterns(lines, PLACEHOLDER_PATTERNS)
    if not placeholder_hits:
        checks.append(
            CheckResult(
                id="readme_placeholders",
                status="PASS",
                severity="CRITICAL",
                target="README.md",
                detail="Zero placeholder strings detected.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_placeholders",
                status="FAIL",
                severity="CRITICAL",
                target="README.md",
                detail=f"{len(placeholder_hits)} placeholder hit(s) detected.",
            )
        )
        for label, line_no in placeholder_hits:
            findings.append(
                Finding(
                    id="readme_placeholders",
                    severity="CRITICAL",
                    target="README.md",
                    message=f"Placeholder string detected: {label!r}.",
                    line=line_no,
                )
            )

    hype_hits = scan_patterns(lines, HYPE_PATTERNS)
    if not hype_hits:
        checks.append(
            CheckResult(
                id="readme_hype_buzzwords",
                status="PASS",
                severity="MODERATE",
                target="README.md",
                detail="Zero banned hype buzzwords detected.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="readme_hype_buzzwords",
                status="FAIL",
                severity="MODERATE",
                target="README.md",
                detail=f"{len(hype_hits)} hype buzzword hit(s) detected.",
            )
        )
        for label, line_no in hype_hits:
            findings.append(
                Finding(
                    id="readme_hype_buzzwords",
                    severity="MODERATE",
                    target="README.md",
                    message=f"Banned hype buzzword detected: {label!r}.",
                    line=line_no,
                )
            )


def run_site_checks(
    site_dir: Path,
    checks: List[CheckResult],
    findings: List[Finding],
) -> None:
    label_prefix = site_dir.name or str(site_dir)
    index_path = site_dir / "index.html"
    if not index_path.is_file():
        checks.append(
            CheckResult(
                id="site_index_html",
                status="FAIL",
                severity="CRITICAL",
                target=f"{label_prefix}/index.html",
                detail="index.html not found in site directory.",
            )
        )
        findings.append(
            Finding(
                id="site_index_html",
                severity="CRITICAL",
                target=f"{label_prefix}/index.html",
                message="Missing required index.html in built static site directory.",
            )
        )
    else:
        checks.append(
            CheckResult(
                id="site_index_html",
                status="PASS",
                severity="CRITICAL",
                target=f"{label_prefix}/index.html",
                detail="index.html present.",
            )
        )
        try:
            html_text = index_path.read_text(encoding="utf-8")
            parser = MetaTagParser()
            parser.feed(html_text)
            for tag_name in REQUIRED_OG_TAGS:
                cid = f"site_{tag_name.replace(':', '_')}"
                if tag_name in parser.og_tags:
                    checks.append(
                        CheckResult(
                            id=cid,
                            status="PASS",
                            severity="MODERATE",
                            target=f"{label_prefix}/index.html",
                            detail=f"Meta tag {tag_name} present.",
                        )
                    )
                else:
                    checks.append(
                        CheckResult(
                            id=cid,
                            status="FAIL",
                            severity="MODERATE",
                            target=f"{label_prefix}/index.html",
                            detail=f"Missing or empty meta tag {tag_name}.",
                        )
                    )
                    findings.append(
                        Finding(
                            id=cid,
                            severity="MODERATE",
                            target=f"{label_prefix}/index.html",
                            message=f"Add non-empty <meta property=\"{tag_name}\" content=\"...\"> to index.html.",
                        )
                    )
        except UnicodeDecodeError:
            checks.append(
                CheckResult(
                    id="site_index_encoding",
                    status="FAIL",
                    severity="CRITICAL",
                    target=f"{label_prefix}/index.html",
                    detail="index.html is not valid UTF-8.",
                )
            )
            findings.append(
                Finding(
                    id="site_index_encoding",
                    severity="CRITICAL",
                    target=f"{label_prefix}/index.html",
                    message="index.html must be valid UTF-8.",
                )
            )

    for filename, cid in (("robots.txt", "site_robots_txt"), ("sitemap.xml", "site_sitemap_xml")):
        target_path = site_dir / filename
        rel_target = f"{label_prefix}/{filename}"
        if target_path.is_file():
            checks.append(
                CheckResult(
                    id=cid,
                    status="PASS",
                    severity="MODERATE",
                    target=rel_target,
                    detail=f"{filename} present.",
                )
            )
        else:
            checks.append(
                CheckResult(
                    id=cid,
                    status="FAIL",
                    severity="MODERATE",
                    target=rel_target,
                    detail=f"{filename} missing from static site directory.",
                )
            )
            findings.append(
                Finding(
                    id=cid,
                    severity="MODERATE",
                    target=rel_target,
                    message=f"Add {filename} to the built static site directory for discoverability.",
                )
            )


def build_planned_checks(repo_dir: Path, site_dir: Optional[Path]) -> List[Dict[str, str]]:
    plan: List[Dict[str, str]] = [
        {"id": "readme_exists", "severity": "CRITICAL", "target": str(repo_dir / "README.md")},
        {"id": "readme_h1", "severity": "CRITICAL", "target": str(repo_dir / "README.md")},
        {"id": "readme_quickstart_block", "severity": "MODERATE", "target": str(repo_dir / "README.md")},
        {"id": "readme_demo_or_visual", "severity": "MODERATE", "target": str(repo_dir / "README.md")},
        {"id": "readme_license", "severity": "MODERATE", "target": str(repo_dir / "README.md")},
        {"id": "readme_placeholders", "severity": "CRITICAL", "target": str(repo_dir / "README.md")},
        {"id": "readme_hype_buzzwords", "severity": "MODERATE", "target": str(repo_dir / "README.md")},
    ]
    if site_dir is not None and site_dir.is_dir():
        plan.extend(
            [
                {"id": "site_index_html", "severity": "CRITICAL", "target": str(site_dir / "index.html")},
                {"id": "site_og_image", "severity": "MODERATE", "target": str(site_dir / "index.html")},
                {"id": "site_og_title", "severity": "MODERATE", "target": str(site_dir / "index.html")},
                {"id": "site_og_description", "severity": "MODERATE", "target": str(site_dir / "index.html")},
                {"id": "site_robots_txt", "severity": "MODERATE", "target": str(site_dir / "robots.txt")},
                {"id": "site_sitemap_xml", "severity": "MODERATE", "target": str(site_dir / "sitemap.xml")},
            ]
        )
    return plan


def format_text_report(payload: Dict[str, object]) -> str:
    summary = payload["summary"]
    lines = [
        f"OSS launch readiness audit: {summary['status']}",
        f"Repo dir: {payload['repo_dir']}",
    ]
    if payload["site_dir"] is not None:
        lines.append(
            f"Site dir: {payload['site_dir']} (checked={payload['site_dir_checked']})"
        )
    if payload["dry_run"]:
        planned = payload["planned_checks"]
        lines.append(f"Dry run: {len(planned)} check(s) planned (no failure gating).")
        for item in planned:
            lines.append(f"  - [{item['severity']}] {item['id']} -> {item['target']}")
        return "\n".join(lines)

    lines.append(
        f"Summary: CRITICAL={summary['critical']} MODERATE={summary['moderate']} "
        f"PASS={summary['passed']} TOTAL={summary['total_checks']}"
    )
    findings = payload["findings"]
    if findings:
        lines.append("Findings:")
        for f in findings:
            loc = f"{f['target']}:{f['line']}" if f.get("line") else f["target"]
            lines.append(f"  - [{f['severity']}] {f['id']} ({loc}): {f['message']}")
    else:
        lines.append("Findings: none")
    return "\n".join(lines)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only deterministic audit of OSS README and static-site launch readiness."
    )
    parser.add_argument(
        "repo_dir",
        nargs="?",
        default=".",
        metavar="repo-dir",
        help="Path to the repository directory (default: .).",
    )
    parser.add_argument(
        "--site-dir",
        default=None,
        help="Optional built static site directory to inspect (for example: _site).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned checks without enforcing failure exit codes.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="text",
        help="Output format (default: text).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        args = parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    repo_dir = Path(args.repo_dir).resolve()
    if not repo_dir.exists() or not repo_dir.is_dir():
        msg = f"Repository directory not found or not a directory: {args.repo_dir}"
        if args.format == "json":
            print(json.dumps({"error": msg, "repo_dir": args.repo_dir}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    site_dir: Optional[Path] = None
    site_dir_checked = False
    if args.site_dir is not None:
        cand = Path(args.site_dir)
        if not cand.is_absolute():
            cand_rel = (repo_dir / cand).resolve()
            cand_cwd = cand.resolve()
            site_dir = cand_rel if cand_rel.exists() else cand_cwd
        else:
            site_dir = cand.resolve()
        site_dir_checked = site_dir.is_dir()

    if args.dry_run:
        planned = build_planned_checks(repo_dir, site_dir)
        payload = {
            "tool": "audit_launch_readiness",
            "repo_dir": str(repo_dir),
            "site_dir": str(site_dir) if site_dir is not None else None,
            "site_dir_checked": site_dir_checked,
            "dry_run": True,
            "summary": {
                "critical": 0,
                "moderate": 0,
                "passed": 0,
                "total_checks": len(planned),
                "status": "DRY_RUN",
            },
            "planned_checks": planned,
            "checks": [],
            "findings": [],
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(format_text_report(payload))
        return 0

    checks: List[CheckResult] = []
    findings: List[Finding] = []
    run_readme_checks(repo_dir, checks, findings)
    if site_dir is not None and site_dir_checked:
        run_site_checks(site_dir, checks, findings)

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    moderate_count = sum(1 for f in findings if f.severity == "MODERATE")
    passed_count = sum(1 for c in checks if c.status == "PASS")
    status = "FAIL" if critical_count > 0 else "PASS"

    payload = {
        "tool": "audit_launch_readiness",
        "repo_dir": str(repo_dir),
        "site_dir": str(site_dir) if site_dir is not None else None,
        "site_dir_checked": site_dir_checked,
        "dry_run": False,
        "summary": {
            "critical": critical_count,
            "moderate": moderate_count,
            "passed": passed_count,
            "total_checks": len(checks),
            "status": status,
        },
        "checks": [asdict(c) for c in checks],
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(format_text_report(payload))

    return 1 if critical_count > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
