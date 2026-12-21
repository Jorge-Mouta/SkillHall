#!/usr/bin/env python3
"""Deterministic offline dependency risk reviewer for package manifests and lockfiles.

Zero external dependencies (Python 3.10+ stdlib only).
Zero network access, zero dynamic execution, zero environment variable reads.

Scans:
  - package.json (versions, direct URLs, lifecycle scripts, lockfile presence,
                  duplicate/conflicting deps, license)
  - requirements*.txt (versions, direct URLs, duplicates/conflicts)
  - pyproject.toml (PEP 621 & Poetry dependencies, direct URLs, duplicates, license)

Exit codes:
  0 = --dry-run set OR zero CRITICAL findings
  1 = One or more CRITICAL findings without --dry-run
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

IGNORED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "_site",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

JS_LOCKFILES = (
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lockb",
    "bun.lock",
)

JS_DEP_SECTIONS = (
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
)

RISKY_LIFECYCLE_HOOKS = (
    "preinstall",
    "install",
    "postinstall",
    "prepare",
)

RISKY_SCRIPT_REGEX = re.compile(
    r"(?i)(?:\bcurl\b|\bwget\b|\bbash\b|\bsh\b|\bzsh\b|\bpowershell\b|\bpwsh\b|"
    r"\beval\b|\binvoke-expression\b|\biex\b|\bnode\s+-e\b|\bpython3?\s+-c\b)"
)

FLOATING_VERSION_SET = {"", "*", "x", "X", "latest", "next", "canary"}
COMMIT_SHA_REGEX = re.compile(r"[#@][0-9a-fA-F]{40}(?:[/?#&;\s]|$)")
URL_DEP_REGEX = re.compile(
    r"(?i)^(?:git\+|git://|https?://|github:|gitlab:|bitbucket:|hg\+|svn\+|bzr\+)"
)
PYTHON_REQ_FILE_REGEX = re.compile(r"^requirements.*\.txt$", re.IGNORECASE)
COPYLEFT_LICENSE_REGEX = re.compile(r"(?i)\b(?:A?GPL|LGPL)(?:[- ]?\d(?:\.\d)?(?:\+|-only|-or-later)?)?\b")
LOCAL_JS_SCHEME_PREFIXES = ("file:", "link:", "workspace:", "portal:")
PIP_LINE_SPLIT_REGEX = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?\s*(.*)$")


@dataclass
class Finding:
    severity: str
    code: str
    manifest: str
    target: str
    evidence: str
    action: str


def normalize_py_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def has_pinned_sha(spec: str) -> bool:
    return COMMIT_SHA_REGEX.search(spec) is not None


def is_copyleft_license(license_value: str) -> bool:
    return COPYLEFT_LICENSE_REGEX.search(license_value) is not None


def has_js_lockfile(manifest_dir: Path, stop_root: Path) -> bool:
    cur = manifest_dir.resolve()
    root = stop_root.resolve()
    while True:
        for lock_name in JS_LOCKFILES:
            if (cur / lock_name).is_file():
                return True
        if cur == root or cur.parent == cur:
            break
        cur = cur.parent
    return False


def rel_display(path: Path, base: Path) -> str:
    try:
        if base.is_file():
            return path.name
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def audit_package_json(path: Path, base: Path, findings: List[Finding]) -> None:
    rel = rel_display(path, base)
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        findings.append(
            Finding(
                "MODERATE",
                "INVALID_MANIFEST_JSON",
                rel,
                path.name,
                f"JSON parse error: {exc}",
                "Fix invalid JSON syntax before dependency review.",
            )
        )
        return

    if not isinstance(data, dict):
        return

    seen_deps: Dict[str, List[Tuple[str, str]]] = {}
    for section in JS_DEP_SECTIONS:
        deps = data.get(section)
        if not isinstance(deps, dict):
            continue
        for pkg, raw_spec in deps.items():
            if not isinstance(raw_spec, str):
                continue
            spec = raw_spec.strip()
            seen_deps.setdefault(pkg, []).append((section, spec))

            if spec.startswith(LOCAL_JS_SCHEME_PREFIXES):
                continue

            if URL_DEP_REGEX.search(spec):
                if not has_pinned_sha(spec):
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "UNPINNED_URL_DEPENDENCY",
                            rel,
                            f"{section}.{pkg}",
                            f"Direct URL dependency without 40-char commit SHA: {spec}",
                            "Pin to a full 40-character commit SHA or switch to an immutable registry version.",
                        )
                    )
                continue

            if spec.lower() in FLOATING_VERSION_SET or re.match(r"^\*(?:\.\*)*$", spec):
                findings.append(
                    Finding(
                        "CRITICAL",
                        "FLOATING_VERSION",
                        rel,
                        f"{section}.{pkg}",
                        f"Floating or wildcard version specifier: {spec!r}",
                        "Replace with an exact version (e.g. 1.2.3) and commit the lockfile.",
                    )
                )

    for pkg, entries in seen_deps.items():
        distinct_specs = sorted({spec for _, spec in entries})
        if len(distinct_specs) > 1:
            detail = ", ".join(f"{sec}={spec}" for sec, spec in entries)
            findings.append(
                Finding(
                    "MODERATE",
                    "DUPLICATE_CONFLICTING_DEP",
                    rel,
                    pkg,
                    f"Conflicting declarations across sections: {detail}",
                    "Align version specifiers and keep each package in a single appropriate section.",
                )
            )

    scripts = data.get("scripts")
    if isinstance(scripts, dict):
        for hook in RISKY_LIFECYCLE_HOOKS:
            cmd = scripts.get(hook)
            if not isinstance(cmd, str):
                continue
            match = RISKY_SCRIPT_REGEX.search(cmd)
            if match:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "RISKY_LIFECYCLE_SCRIPT",
                        rel,
                        f"scripts.{hook}",
                        f"Lifecycle hook invokes risky shell/downloader/eval token ({match.group(0)}): {cmd}",
                        "Remove or review script statically; do not run install with scripts enabled until approved.",
                    )
                )

    stop_root = base.parent if base.is_file() else base
    if not has_js_lockfile(path.parent, stop_root):
        findings.append(
            Finding(
                "MODERATE",
                "MISSING_LOCKFILE",
                rel,
                "lockfile",
                f"No lockfile found alongside {rel} (checked: {', '.join(JS_LOCKFILES)}).",
                "Generate and commit a lockfile to ensure reproducible transitive installs.",
            )
        )

    lic = data.get("license")
    if lic is None or (isinstance(lic, str) and lic.strip().upper() in ("", "UNLICENSED")):
        findings.append(
            Finding(
                "INFO",
                "LICENSE_MISSING",
                rel,
                "license",
                f"Missing or unlicensed field ({lic!r}).",
                "Declare an explicit SPDX license identifier or document private/internal status.",
            )
        )
    elif isinstance(lic, str) and is_copyleft_license(lic):
        findings.append(
            Finding(
                "MODERATE",
                "COPYLEFT_LICENSE",
                rel,
                "license",
                f"Copyleft license declared: {lic}",
                "Verify distribution compatibility and obtain legal/policy sign-off if required.",
            )
        )
    elif isinstance(lic, dict):
        lic_type = str(lic.get("type", "")).strip()
        if not lic_type:
            findings.append(
                Finding(
                    "INFO",
                    "LICENSE_MISSING",
                    rel,
                    "license",
                    "License object missing 'type' identifier.",
                    "Declare a standard SPDX license string.",
                )
            )
        elif is_copyleft_license(lic_type):
            findings.append(
                Finding(
                    "MODERATE",
                    "COPYLEFT_LICENSE",
                    rel,
                    "license",
                    f"Copyleft license declared: {lic_type}",
                    "Verify distribution compatibility and obtain legal/policy sign-off if required.",
                )
            )


def check_python_dep_spec(
    rel: str,
    raw_entry: str,
    source_label: str,
    seen: Dict[str, Set[str]],
    findings: List[Finding],
) -> None:
    entry = raw_entry.split(";", 1)[0].strip()
    if not entry:
        return

    # PEP 508 direct URL syntax: "pkg @ git+https://..."
    if " @ " in entry:
        pkg_part, url_part = entry.split(" @ ", 1)
        pkg = normalize_py_name(pkg_part.split("[", 1)[0])
        url = url_part.strip()
        seen.setdefault(pkg, set()).add(url)
        if URL_DEP_REGEX.search(url) and not has_pinned_sha(url):
            findings.append(
                Finding(
                    "CRITICAL",
                    "UNPINNED_URL_DEPENDENCY",
                    rel,
                    f"{source_label}:{pkg}",
                    f"Direct URL dependency without 40-char commit SHA: {entry}",
                    "Pin VCS URL to a full 40-character commit SHA or use an exact registry release.",
                )
            )
        return

    # Bare URL line in requirements.txt
    if URL_DEP_REGEX.search(entry):
        if not has_pinned_sha(entry):
            findings.append(
                Finding(
                    "CRITICAL",
                    "UNPINNED_URL_DEPENDENCY",
                    rel,
                    source_label,
                    f"Direct URL requirement without 40-char commit SHA: {entry}",
                    "Pin URL to a full 40-character commit SHA or publish an exact registry version.",
                )
            )
        return

    match = PIP_LINE_SPLIT_REGEX.match(entry)
    if not match:
        return
    pkg_raw, rest = match.group(1), match.group(2).strip()
    pkg = normalize_py_name(pkg_raw)
    seen.setdefault(pkg, set()).add(rest or "<bare>")

    if not rest:
        findings.append(
            Finding(
                "MODERATE",
                "UNPINNED_PYTHON_REQ",
                rel,
                f"{source_label}:{pkg}",
                f"Bare unpinned requirement without '==': {entry}",
                "Pin to an exact version using '==' for reproducible builds.",
            )
        )
        return

    if "*" in rest:
        findings.append(
            Finding(
                "CRITICAL",
                "FLOATING_VERSION",
                rel,
                f"{source_label}:{pkg}",
                f"Wildcard version specifier: {entry}",
                "Replace wildcard specifier with an exact version pin ('==x.y.z').",
            )
        )
        return

    has_exact = re.search(r"==(?!=)\s*[^\s,*]+", rest) is not None
    if not has_exact:
        findings.append(
            Finding(
                "MODERATE",
                "UNPINNED_PYTHON_REQ",
                rel,
                f"{source_label}:{pkg}",
                f"Non-exact Python version constraint: {entry}",
                "Pin to an exact version using '==' or maintain a committed lockfile.",
            )
        )


def audit_requirements_txt(path: Path, base: Path, findings: List[Finding]) -> None:
    rel = rel_display(path, base)
    seen: Dict[str, Set[str]] = {}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line_no, raw in enumerate(lines, start=1):
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        check_python_dep_spec(rel, line, f"L{line_no}", seen, findings)

    for pkg, specs in sorted(seen.items()):
        if len(specs) > 1:
            findings.append(
                Finding(
                    "MODERATE",
                    "DUPLICATE_CONFLICTING_DEP",
                    rel,
                    pkg,
                    f"Conflicting constraints in {rel}: {', '.join(sorted(specs))}",
                    "Deduplicate package entries to a single consistent version constraint.",
                )
            )


def _strip_toml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return line[:idx]
    return line


def _extract_quoted_strings(text: str) -> List[str]:
    return [m.group(1) or m.group(2) for m in re.finditer(r'"([^"]*)"|\'([^\']*)\'', text)]


def _parse_pyproject_subset(text: str) -> Tuple[Optional[str], List[Tuple[str, str]], List[Tuple[str, str, str]]]:
    """Stdlib-only TOML subset parser compatible with Python 3.10+.
    Returns (license_str, pep621_deps[(section, spec)], poetry_deps[(section, pkg, raw_val)]).
    """
    license_str: Optional[str] = None
    pep621_deps: List[Tuple[str, str]] = []
    poetry_deps: List[Tuple[str, str, str]] = []

    section = ""
    pending_key: Optional[str] = None
    pending_buf: List[str] = []

    def finish_array(sec: str, key: str, content: str) -> None:
        if sec == "project" and key == "dependencies":
            for item in _extract_quoted_strings(content):
                pep621_deps.append(("project.dependencies", item))
        elif sec == "project.optional-dependencies":
            for item in _extract_quoted_strings(content):
                pep621_deps.append((f"project.optional-dependencies.{key}", item))

    for raw_line in text.splitlines():
        line = _strip_toml_comment(raw_line).strip()
        if not line:
            continue

        if pending_key is not None:
            pending_buf.append(line)
            if "]" in line:
                joined = " ".join(pending_buf)
                bracket_body = joined[joined.find("[") + 1 : joined.rfind("]")]
                finish_array(section, pending_key, bracket_body)
                pending_key = None
                pending_buf = []
            continue

        sec_match = re.match(r"^\[([^\[\]]+)\]$", line)
        if sec_match:
            section = sec_match.group(1).strip()
            continue

        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip().strip('"').strip("'")
        val = val.strip()

        if section == "project" and key == "license":
            quoted = _extract_quoted_strings(val)
            text_m = re.search(r'(?i)\btext\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', val)
            if text_m:
                license_str = (text_m.group(1) or text_m.group(2) or "").strip()
            elif quoted and not re.search(r"\bfile\s*=", val):
                license_str = quoted[0].strip()
            elif val.startswith("{"):
                license_str = ""
        elif section == "tool.poetry" and key == "license":
            quoted = _extract_quoted_strings(val)
            if quoted:
                license_str = quoted[0].strip()

        if (section == "project" and key == "dependencies") or section == "project.optional-dependencies":
            if val.startswith("["):
                if "]" in val:
                    bracket_body = val[val.find("[") + 1 : val.rfind("]")]
                    finish_array(section, key, bracket_body)
                else:
                    pending_key = key
                    pending_buf = [val]
            continue

        if section == "tool.poetry.dependencies" or (
            section.startswith("tool.poetry.group.") and section.endswith(".dependencies")
        ):
            if key.lower() == "python":
                continue
            poetry_deps.append((section, key, val))

    return license_str, pep621_deps, poetry_deps


def audit_pyproject_toml(path: Path, base: Path, findings: List[Finding]) -> None:
    rel = rel_display(path, base)
    text = path.read_text(encoding="utf-8", errors="replace")
    lic, pep621_deps, poetry_deps = _parse_pyproject_subset(text)
    seen: Dict[str, Set[str]] = {}

    for source_label, spec in pep621_deps:
        check_python_dep_spec(rel, spec, source_label, seen, findings)

    for source_label, pkg_raw, raw_val in poetry_deps:
        pkg = normalize_py_name(pkg_raw)
        if raw_val.startswith("{"):
            git_m = re.search(r'(?i)\bgit\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', raw_val)
            url_m = re.search(r'(?i)\burl\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', raw_val)
            rev_m = re.search(r'(?i)\brev\s*=\s*(?:"([0-9a-fA-F]{40})"|\'([0-9a-fA-F]{40})\')', raw_val)
            ver_m = re.search(r'(?i)\bversion\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', raw_val)
            if git_m or url_m:
                url_val = (git_m.group(1) or git_m.group(2)) if git_m else (url_m.group(1) or url_m.group(2))
                seen.setdefault(pkg, set()).add(url_val)
                if not rev_m and not has_pinned_sha(url_val):
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "UNPINNED_URL_DEPENDENCY",
                            rel,
                            f"{source_label}.{pkg_raw}",
                            f"Direct Poetry git/URL dependency without 40-char rev SHA: {url_val}",
                            "Pin dependency with rev = '<40-char-sha>' or switch to a registry release.",
                        )
                    )
            elif ver_m:
                ver_val = (ver_m.group(1) or ver_m.group(2) or "").strip()
                seen.setdefault(pkg, set()).add(ver_val)
                if ver_val in FLOATING_VERSION_SET or "*" in ver_val:
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "FLOATING_VERSION",
                            rel,
                            f"{source_label}.{pkg_raw}",
                            f"Floating Poetry version specifier: {ver_val!r}",
                            "Pin to an exact version string.",
                        )
                    )
                elif ver_val.startswith(("^", "~", ">", "<")):
                    findings.append(
                        Finding(
                            "MODERATE",
                            "UNPINNED_PYTHON_REQ",
                            rel,
                            f"{source_label}.{pkg_raw}",
                            f"Non-exact Poetry version range: {ver_val!r}",
                            "Pin exact version or ensure poetry.lock is committed.",
                        )
                    )
        else:
            quoted = _extract_quoted_strings(raw_val)
            if not quoted:
                continue
            ver_val = quoted[0].strip()
            seen.setdefault(pkg, set()).add(ver_val)
            if ver_val in FLOATING_VERSION_SET or "*" in ver_val:
                findings.append(
                    Finding(
                        "CRITICAL",
                        "FLOATING_VERSION",
                        rel,
                        f"{source_label}.{pkg_raw}",
                        f"Floating Poetry version specifier: {ver_val!r}",
                        "Pin to an exact version string.",
                    )
                )
            elif ver_val.startswith(("^", "~", ">", "<")):
                findings.append(
                    Finding(
                        "MODERATE",
                        "UNPINNED_PYTHON_REQ",
                        rel,
                        f"{source_label}.{pkg_raw}",
                        f"Non-exact Poetry version range: {ver_val!r}",
                        "Pin exact version or ensure poetry.lock is committed.",
                    )
                )

    for pkg, specs in sorted(seen.items()):
        if len(specs) > 1:
            findings.append(
                Finding(
                    "MODERATE",
                    "DUPLICATE_CONFLICTING_DEP",
                    rel,
                    pkg,
                    f"Conflicting constraints across sections: {', '.join(sorted(specs))}",
                    "Reconcile duplicate package declarations in pyproject.toml.",
                )
            )

    if lic is None:
        findings.append(
            Finding(
                "INFO",
                "LICENSE_MISSING",
                rel,
                "license",
                "No project license declared in pyproject.toml.",
                "Declare an explicit SPDX license identifier or document private/internal status.",
            )
        )
    elif lic and is_copyleft_license(lic):
        findings.append(
            Finding(
                "MODERATE",
                "COPYLEFT_LICENSE",
                rel,
                "license",
                f"Copyleft license declared: {lic}",
                "Verify distribution compatibility and obtain legal/policy sign-off if required.",
            )
        )


def collect_manifests(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    found: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        rel_parts = item.relative_to(target).parts
        if any(part in IGNORED_DIRS for part in rel_parts[:-1]):
            continue
        name = item.name
        if name == "package.json" or name == "pyproject.toml" or PYTHON_REQ_FILE_REGEX.match(name):
            found.append(item)
    return found


def render_text(target: Path, manifests: List[Path], findings: List[Finding], counts: Dict[str, int], dry_run: bool) -> str:
    lines = [
        f"Dependency Risk Review: {target.as_posix()}",
        f"Mode: {'dry-run' if dry_run else 'strict'} | Manifests: {len(manifests)} | "
        f"CRITICAL: {counts['critical']} | MODERATE: {counts['moderate']} | INFO: {counts['info']}",
    ]
    if not findings:
        lines.append("No dependency risk findings detected.")
    else:
        for f in findings:
            lines.append(f"[{f.severity}] {f.code} {f.manifest} ({f.target}): {f.evidence}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offline dependency risk reviewer for package manifests.")
    parser.add_argument("target", help="Target directory or manifest file to audit.")
    parser.add_argument("--dry-run", action="store_true", help="Advisory mode; always exit 0 even on CRITICAL findings.")
    parser.add_argument("--format", choices=("json", "text"), default="json", help="Output format (default: json).")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.exists():
        print(f"Error: target path does not exist: {target}", file=sys.stderr)
        return 2

    manifests = collect_manifests(target)
    findings: List[Finding] = []
    for manifest in manifests:
        if manifest.name == "package.json":
            audit_package_json(manifest, target, findings)
        elif manifest.name == "pyproject.toml":
            audit_pyproject_toml(manifest, target, findings)
        elif PYTHON_REQ_FILE_REGEX.match(manifest.name):
            audit_requirements_txt(manifest, target, findings)

    counts = {
        "manifests": len(manifests),
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "info": sum(1 for f in findings if f.severity == "INFO"),
    }
    verdict = "BLOCKED" if counts["critical"] > 0 else ("CHANGES-REQUIRED" if counts["moderate"] > 0 else "APPROVED")

    if args.format == "text":
        print(render_text(target, manifests, findings, counts, args.dry_run))
    else:
        payload = {
            "target": target.as_posix(),
            "mode": "dry-run" if args.dry_run else "strict",
            "verdict": verdict,
            "summary": counts,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))

    if args.dry_run:
        return 0
    return 1 if counts["critical"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
