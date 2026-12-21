#!/usr/bin/env python3
"""Deterministic, offline, read-only Dockerfile and .dockerignore hardener.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - FROM ...:latest or untagged base image (CRITICAL)
  - Missing non-root USER or explicit root/0 USER in final stage (CRITICAL)
  - Secret-named ARG/ENV (PASSWORD, SECRET, API_KEY, TOKEN) with inline literal value (CRITICAL)
  - Piped remote installer (curl/wget ... | sh/bash/ash/zsh) without checksum verification (CRITICAL)
  - ADD http:// or ADD https:// remote URL fetch (MODERATE)
  - Missing .dockerignore alongside Dockerfile (MODERATE)
  - apt-get install missing --no-install-recommends or /var/lib/apt/lists cleanup (MINOR)
  - Missing HEALTHCHECK instruction in final stage (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target path
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

SECRET_NAME_RE = re.compile(r"(PASSWORD|PASSWD|SECRET|API_?KEY|TOKEN)", re.IGNORECASE)
REMOTE_PIPE_RE = re.compile(
    r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:env\s+)?(?:/[a-z/]+/)?(?:sh|bash|ash|zsh|dash)\b",
    re.IGNORECASE,
)
CHECKSUM_RE = re.compile(
    r"\b(?:sha256sum|sha512sum|sha1sum|md5sum|gpg\s+--verify|openssl\s+dgst|shasum)\b",
    re.IGNORECASE,
)
APT_INSTALL_RE = re.compile(r"\bapt-get\s+(?:[a-zA-Z-]+\s+)*install\b", re.IGNORECASE)
APT_CLEANUP_RE = re.compile(r"rm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+/var/lib/apt/lists", re.IGNORECASE)
ADD_URL_RE = re.compile(r"^ADD\s+(?:--[a-zA-Z0-9-]+=\S+\s+)*(https?://\S+)", re.IGNORECASE)
FROM_RE = re.compile(r"^FROM\s+(.+)$", re.IGNORECASE)
USER_RE = re.compile(r"^USER\s+(\S+)", re.IGNORECASE)
HEALTHCHECK_RE = re.compile(r"^HEALTHCHECK\s+(.*)$", re.IGNORECASE)
ARG_ENV_PREFIX_RE = re.compile(r"^(ARG|ENV)\s+(.+)$", re.IGNORECASE)
VAR_TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|\S+)")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Dockerfile and .dockerignore hardening auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target directory or Dockerfile path to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    return parser.parse_args(argv)


def is_dockerfile_name(filename: str) -> bool:
    low = filename.lower()
    if low == "dockerfile" or low == "containerfile":
        return True
    if low.startswith("dockerfile.") or low.startswith("containerfile."):
        return True
    if low.endswith(".dockerfile") or low.endswith(".containerfile"):
        return True
    return False


def discover_dockerfiles(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    found: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            if is_dockerfile_name(fname):
                found.append(root_path / fname)
    return found


def parse_logical_instructions(text: str) -> List[Tuple[int, str]]:
    """Collapse backslash line continuations into (start_line_no, instruction_text) tuples."""
    instructions: List[Tuple[int, str]] = []
    lines = text.splitlines()
    buf: List[str] = []
    start_line = 0

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not buf:
            if not stripped or stripped.startswith("#"):
                continue
            start_line = idx
        else:
            if stripped.startswith("#"):
                continue
        if stripped.endswith("\\"):
            buf.append(stripped[:-1].rstrip())
        else:
            buf.append(stripped)
            combined = " ".join(part for part in buf if part).strip()
            if combined:
                instructions.append((start_line, combined))
            buf = []

    if buf:
        combined = " ".join(part for part in buf if part).strip()
        if combined:
            instructions.append((start_line, combined))
    return instructions


def parse_from_instruction(arg_str: str) -> Tuple[str, Optional[str]]:
    """Return (image_ref, optional_stage_alias) from a FROM instruction body."""
    parts = arg_str.split()
    cleaned: List[str] = []
    for token in parts:
        if token.startswith("--"):
            continue
        cleaned.append(token)
    if not cleaned:
        return "", None
    image_ref = cleaned[0]
    alias: Optional[str] = None
    if len(cleaned) >= 3 and cleaned[1].lower() == "as":
        alias = cleaned[2].lower()
    return image_ref, alias


def is_base_image_unpinned(image_ref: str, known_aliases: Set[str]) -> Tuple[bool, str]:
    ref_clean = image_ref.strip()
    low = ref_clean.lower()
    if not ref_clean:
        return True, "empty image reference"
    if low == "scratch" or low in known_aliases:
        return False, ""
    if "@sha256:" in low:
        return False, ""
    # Handle registry host with port (e.g. localhost:5000/org/app:1.2)
    last_segment = ref_clean.rsplit("/", 1)[-1]
    if ":" not in last_segment:
        return True, "untagged image reference"
    tag = last_segment.split(":", 1)[1].strip().lower()
    if not tag or tag == "latest":
        return True, f"mutable tag ':{tag or 'empty'}'"
    return False, ""


def strip_wrapping_quotes(val: str) -> str:
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def is_secret_literal_value(value: str) -> bool:
    stripped = strip_wrapping_quotes(value.strip())
    if not stripped:
        return False
    if stripped.startswith("$") and re.fullmatch(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?", stripped):
        return False
    return True


def check_arg_env_secrets(instruction: str, line_no: int, rel_path: str, findings: List[Finding]) -> None:
    match = ARG_ENV_PREFIX_RE.match(instruction)
    if not match:
        return
    directive = match.group(1).upper()
    rest = match.group(2).strip()

    pairs: List[Tuple[str, str]] = []
    if "=" in rest:
        for var_name, raw_val in VAR_TOKEN_RE.findall(rest):
            pairs.append((var_name, raw_val))
    elif directive == "ENV":
        parts = rest.split(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", parts[0]):
            pairs.append((parts[0], parts[1]))

    for var_name, raw_val in pairs:
        if SECRET_NAME_RE.search(var_name) and is_secret_literal_value(raw_val):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INLINE_SECRET_ARG_ENV",
                    path=rel_path,
                    line=line_no,
                    message=(
                        f"{directive} '{var_name}' assigns an inline literal value to a "
                        f"secret-named variable."
                    ),
                    suggestion=(
                        "Remove the literal value, rotate any exposed credential, and pass "
                        "secrets via BuildKit secret mounts or runtime injection."
                    ),
                )
            )


def is_root_user(user_spec: str) -> bool:
    user_part = user_spec.split(":", 1)[0].strip().lower()
    return user_part in {"root", "0"}


def audit_dockerfile(dockerfile_path: Path, base_root: Path) -> List[Finding]:
    findings: List[Finding] = []
    try:
        rel_path = dockerfile_path.relative_to(base_root).as_posix()
    except ValueError:
        rel_path = dockerfile_path.name

    try:
        text = dockerfile_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNREADABLE_DOCKERFILE",
                path=rel_path,
                line=0,
                message=f"Unable to read Dockerfile: {exc}",
                suggestion="Verify file permissions and UTF-8 encoding.",
            )
        )
        return findings

    dockerignore_path = dockerfile_path.parent / ".dockerignore"
    if not dockerignore_path.is_file():
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DOCKERIGNORE",
                path=rel_path,
                line=0,
                message=f"Missing .dockerignore alongside '{rel_path}'.",
                suggestion="Add a .dockerignore excluding .git, caches, tests, build artifacts, and local private files.",
            )
        )

    instructions = parse_logical_instructions(text)
    known_aliases: Set[str] = set()
    stages: List[Dict[str, object]] = []
    current_stage: Optional[Dict[str, object]] = None

    for line_no, inst in instructions:
        upper = inst.upper()

        from_match = FROM_RE.match(inst)
        if from_match:
            image_ref, alias = parse_from_instruction(from_match.group(1))
            unpinned, reason = is_base_image_unpinned(image_ref, known_aliases)
            if unpinned:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNPINNED_BASE_IMAGE",
                        path=rel_path,
                        line=line_no,
                        message=f"Base image '{image_ref}' is not pinned ({reason}).",
                        suggestion="Pin an explicit immutable version tag or '@sha256:<digest>'.",
                    )
                )
            if alias:
                known_aliases.add(alias)
            current_stage = {
                "from_line": line_no,
                "image": image_ref,
                "alias": alias,
                "last_user": None,
                "last_user_line": 0,
                "has_healthcheck": False,
                "healthcheck_none": False,
            }
            stages.append(current_stage)
            continue

        if upper.startswith("ARG ") or upper.startswith("ENV "):
            check_arg_env_secrets(inst, line_no, rel_path, findings)
            continue

        add_match = ADD_URL_RE.match(inst)
        if add_match:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="REMOTE_ADD_URL",
                    path=rel_path,
                    line=line_no,
                    message=f"ADD fetches remote URL '{add_match.group(1)}' without checksum verification.",
                    suggestion="Use an explicit download with checksum verification in RUN or COPY from a build stage.",
                )
            )
            continue

        if upper.startswith("RUN "):
            if REMOTE_PIPE_RE.search(inst) and not CHECKSUM_RE.search(inst):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNVERIFIED_PIPED_INSTALLER",
                        path=rel_path,
                        line=line_no,
                        message="RUN pipes remote download output directly into a shell without checksum verification.",
                        suggestion="Download a pinned release artifact, verify sha256sum or GPG signature, then execute.",
                    )
                )
            if APT_INSTALL_RE.search(inst):
                missing_parts: List[str] = []
                if "--no-install-recommends" not in inst.lower():
                    missing_parts.append("--no-install-recommends")
                if not APT_CLEANUP_RE.search(inst):
                    missing_parts.append("cache cleanup (rm -rf /var/lib/apt/lists/*)")
                if missing_parts:
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="APT_CACHE_OR_RECOMMENDS",
                            path=rel_path,
                            line=line_no,
                            message=f"apt-get install is missing: {', '.join(missing_parts)}.",
                            suggestion="Add --no-install-recommends and remove /var/lib/apt/lists/* in the same RUN layer.",
                        )
                    )
            continue

        user_match = USER_RE.match(inst)
        if user_match and current_stage is not None:
            current_stage["last_user"] = user_match.group(1)
            current_stage["last_user_line"] = line_no
            continue

        hc_match = HEALTHCHECK_RE.match(inst)
        if hc_match and current_stage is not None:
            hc_body = hc_match.group(1).strip().upper()
            if hc_body == "NONE":
                current_stage["healthcheck_none"] = True
                current_stage["has_healthcheck"] = False
            else:
                current_stage["has_healthcheck"] = True
                current_stage["healthcheck_none"] = False

    if stages:
        final_stage = stages[-1]
        last_user = final_stage["last_user"]
        if last_user is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_NON_ROOT_USER",
                    path=rel_path,
                    line=int(final_stage["from_line"]),
                    message="Final build stage does not declare a non-root USER instruction.",
                    suggestion="Create an unprivileged user/group and add USER <uid>:<gid> in the final stage.",
                )
            )
        elif is_root_user(str(last_user)):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ROOT_RUNTIME_USER",
                    path=rel_path,
                    line=int(final_stage["last_user_line"]),
                    message=f"Final build stage runs as privileged user '{last_user}'.",
                    suggestion="Switch the final stage USER to an unprivileged non-root account or UID.",
                )
            )
        if not bool(final_stage["has_healthcheck"]):
            note = " (disabled via HEALTHCHECK NONE)" if bool(final_stage["healthcheck_none"]) else ""
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_HEALTHCHECK",
                    path=rel_path,
                    line=int(final_stage["from_line"]),
                    message=f"Final build stage is missing an active HEALTHCHECK instruction{note}.",
                    suggestion="Add a lightweight HEALTHCHECK probe or document orchestrator-managed health checking.",
                )
            )

    return findings


def audit_target(target_path: Path, dry_run: bool) -> Dict[str, object]:
    base_root = target_path.parent if target_path.is_file() else target_path
    dockerfiles = discover_dockerfiles(target_path)
    findings: List[Finding] = []

    for df in dockerfiles:
        findings.extend(audit_dockerfile(df, base_root))

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.path, item.line, item.code))

    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "hardened"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target_path.as_posix(),
        "summary": {
            "dockerfiles_scanned": len(dockerfiles),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Container Image Hardening Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Dockerfiles: {summary['dockerfiles_scanned']}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    findings = report["findings"]
    if findings:
        lines.append("")
        for item in findings:
            loc = f"{item['path']}:{item['line']}" if item["line"] else item["path"]
            lines.append(f"{item['severity']} | {item['code']} | {loc} | {item['message']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target_path = Path(args.target_path).resolve()
    if not target_path.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2

    report = audit_target(target_path=target_path, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
