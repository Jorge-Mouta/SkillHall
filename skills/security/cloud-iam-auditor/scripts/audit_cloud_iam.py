#!/usr/bin/env python3
"""Deterministic, offline, read-only cloud IAM policy auditor (AWS, GCP, Azure).

Python 3.10+ stdlib only. Never modifies files, accesses networks, or runs subprocesses.

Checks:
  - AWS full wildcard Allow (Action "*" + Resource "*") [CRITICAL]
  - Public principals (AWS Principal "*", GCP allUsers / allAuthenticatedUsers)
    without restrictive Condition [CRITICAL]
  - Privilege-escalation actions (iam:PassRole, iam:PutUserPolicy, iam:AttachRolePolicy,
    iam:CreatePolicyVersion, sts:AssumeRole, roles/owner, Azure roleAssignments/write)
    on wildcard resources/scopes [CRITICAL]
  - Broad service wildcards (s3:*, ec2:*, kms:*, storage.*, Microsoft.Storage/*) [MODERATE]
  - Cross-account AssumeRole trust policies missing ExternalId / SourceAccount / SourceArn
    conditions [MODERATE]
  - Malformed JSON policy documents [MODERATE]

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
from typing import Any, Dict, List, Sequence, Set, Tuple

IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

RESTRICTIVE_AWS_CONDITION_KEYS: Set[str] = {
    "aws:sourceaccount",
    "aws:sourcearn",
    "aws:principalorgid",
    "aws:sourceip",
    "aws:sourcevpc",
    "aws:sourcevpce",
    "sts:externalid",
    "aws:requesttag",
}

TRUST_GUARD_KEYS: Set[str] = {
    "sts:externalid",
    "aws:sourceaccount",
    "aws:sourcearn",
}

AWS_ESCALATION_ACTIONS: Set[str] = {
    "iam:passrole",
    "iam:putuserpolicy",
    "iam:attachrolepolicy",
    "iam:createpolicyversion",
    "iam:attachuserpolicy",
    "iam:attachgrouppolicy",
    "iam:putrolepolicy",
    "iam:putgrouppolicy",
    "iam:setdefaultpolicyversion",
    "iam:updateassumerolepolicy",
    "sts:assumerole",
}

GCP_PUBLIC_MEMBERS: Set[str] = {
    "allusers",
    "allauthenticatedusers",
}

GCP_ESCALATION_ROLES: Set[str] = {
    "roles/owner",
}

GCP_ESCALATION_PERMISSIONS: Set[str] = {
    "*",
    "resourcemanager.projects.setiampolicy",
    "iam.roles.update",
}

AZURE_ESCALATION_ACTIONS: Set[str] = {
    "microsoft.authorization/*/write",
    "microsoft.authorization/roleassignments/write",
}

AWS_SERVICE_WILDCARD_RE = re.compile(r"^[a-z0-9-]+:\*$", re.IGNORECASE)
GCP_SERVICE_WILDCARD_RE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)*\.\*$", re.IGNORECASE)
AZURE_SERVICE_WILDCARD_RE = re.compile(r"^microsoft\.[a-z0-9_]+\/\*$", re.IGNORECASE)

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}


@dataclass
class Finding:
    severity: str
    code: str
    provider: str
    path: str
    evidence: str
    remediation: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only AWS/GCP/Azure IAM JSON least-privilege auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target IAM JSON file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report inventory and findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json (default) or text.",
    )
    return parser.parse_args(argv)


def to_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def collect_json_files(target: Path) -> Tuple[List[Path], Path]:
    if target.is_file():
        return ([target] if target.suffix.lower() == ".json" else []), target.parent
    files: List[Path] = []
    for path in sorted(target.rglob("*.json")):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.is_file():
            files.append(path)
    return files, target


def rel_label(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.name


def extract_condition_keys(condition: Any) -> Set[str]:
    keys: Set[str] = set()
    if not isinstance(condition, dict):
        return keys
    for _operator, mapping in condition.items():
        if isinstance(mapping, dict):
            for key, val in mapping.items():
                if val is not None and val != "" and val != []:
                    keys.add(str(key).lower())
    return keys


def has_restrictive_aws_condition(condition: Any) -> bool:
    keys = extract_condition_keys(condition)
    return bool(keys.intersection(RESTRICTIVE_AWS_CONDITION_KEYS))


def has_trust_guard_condition(condition: Any) -> bool:
    keys = extract_condition_keys(condition)
    return bool(keys.intersection(TRUST_GUARD_KEYS))


def principal_is_public(principal: Any) -> bool:
    if principal == "*":
        return True
    if isinstance(principal, dict):
        for val in principal.values():
            for entry in to_list(val):
                if isinstance(entry, str) and entry.strip() == "*":
                    return True
    return False


def principal_has_aws_target(principal: Any) -> bool:
    if not isinstance(principal, dict):
        return False
    aws_entries = to_list(principal.get("AWS"))
    return any(isinstance(e, str) and e.strip() != "*" and e.strip() != "" for e in aws_entries)


def is_wildcard_resource(resource: str) -> bool:
    r = resource.strip()
    return r == "*" or "*" in r


def audit_aws_doc(doc: Dict[str, Any], rel: str) -> Tuple[bool, List[Finding]]:
    if "Statement" not in doc:
        return False, []
    findings: List[Finding] = []
    statements = to_list(doc.get("Statement"))
    for idx, stmt in enumerate(statements):
        if not isinstance(stmt, dict):
            continue
        sid = str(stmt.get("Sid") or f"statement[{idx}]")
        effect = str(stmt.get("Effect", "")).strip()
        if effect.lower() != "allow":
            continue

        actions = [str(a).strip() for a in to_list(stmt.get("Action")) if isinstance(a, str)]
        resources = [str(r).strip() for r in to_list(stmt.get("Resource")) if isinstance(r, str)]
        condition = stmt.get("Condition")
        principal = stmt.get("Principal")

        has_full_action_wildcard = any(a in ("*", "*:*") for a in actions)
        has_full_resource_wildcard = any(r == "*" for r in resources)
        has_any_wildcard_resource = any(is_wildcard_resource(r) for r in resources)

        # 1. Public principal without restrictive condition
        if principal is not None and principal_is_public(principal) and not has_restrictive_aws_condition(condition):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PUBLIC_PRINCIPAL",
                    provider="aws",
                    path=rel,
                    evidence=f"{sid}: Allow with public Principal '*' and no restrictive Condition",
                    remediation="Replace Principal '*' with explicit account/role ARNs or add aws:PrincipalOrgID / aws:SourceArn conditions.",
                )
            )

        # 2. Full wildcard Allow (Action "*" + Resource "*")
        if has_full_action_wildcard and has_full_resource_wildcard:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="AWS_WILDCARD_ALLOW",
                    provider="aws",
                    path=rel,
                    evidence=f"{sid}: Allow grants Action '*' on Resource '*'",
                    remediation="Replace '*' with explicit required API actions and concrete resource ARNs.",
                )
            )
        else:
            # 3. High-risk privilege-escalation actions on wildcard resources
            for action in actions:
                low_action = action.lower()
                if low_action in AWS_ESCALATION_ACTIONS and has_any_wildcard_resource:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="PRIVILEGE_ESCALATION_ACTION",
                            provider="aws",
                            path=rel,
                            evidence=f"{sid}: Allow grants '{action}' on wildcard resource(s): {resources}",
                            remediation=f"Scope '{action}' to explicit target ARNs and add restrictive Conditions (e.g., iam:PassedToService).",
                        )
                    )

            # 4. Broad service wildcards (s3:*, ec2:*, kms:*)
            for action in actions:
                if action not in ("*", "*:*") and AWS_SERVICE_WILDCARD_RE.match(action):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="BROAD_SERVICE_WILDCARD",
                            provider="aws",
                            path=rel,
                            evidence=f"{sid}: Allow uses broad service wildcard '{action}'",
                            remediation=f"Replace '{action}' with explicit read/write API actions needed by the workload.",
                        )
                    )

        # 5. Cross-account AssumeRole trust policy missing ExternalId or SourceAccount/SourceArn
        assumes_role = any(a.lower() == "sts:assumerole" for a in actions)
        if assumes_role and principal_has_aws_target(principal) and not has_trust_guard_condition(condition):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="TRUST_MISSING_EXTERNAL_ID_OR_SOURCE_ACCOUNT",
                    provider="aws",
                    path=rel,
                    evidence=f"{sid}: AssumeRole trust policy for {principal.get('AWS')} omits sts:ExternalId and aws:SourceAccount/aws:SourceArn",
                    remediation="Add a Condition block requiring StringEquals on sts:ExternalId or aws:SourceAccount (or ArnLike on aws:SourceArn).",
                )
            )

    return True, findings


def has_nonempty_gcp_condition(binding: Dict[str, Any]) -> bool:
    cond = binding.get("condition")
    return isinstance(cond, dict) and bool(str(cond.get("expression", "")).strip())


def audit_gcp_doc(doc: Dict[str, Any], rel: str) -> Tuple[bool, List[Finding]]:
    is_gcp = False
    findings: List[Finding] = []

    if isinstance(doc.get("bindings"), list):
        is_gcp = True
        for idx, binding in enumerate(doc["bindings"]):
            if not isinstance(binding, dict):
                continue
            role = str(binding.get("role", "")).strip()
            members = [str(m).strip() for m in to_list(binding.get("members")) if isinstance(m, str)]
            has_cond = has_nonempty_gcp_condition(binding)

            for member in members:
                if member.lower() in GCP_PUBLIC_MEMBERS and not has_cond:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="PUBLIC_PRINCIPAL",
                            provider="gcp",
                            path=rel,
                            evidence=f"bindings[{idx}]: role '{role}' granted to public member '{member}' without condition",
                            remediation="Remove allUsers/allAuthenticatedUsers or restrict with a concrete IAM Condition expression.",
                        )
                    )

            if role.lower() in GCP_ESCALATION_ROLES:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PRIVILEGE_ESCALATION_ACTION",
                        provider="gcp",
                        path=rel,
                        evidence=f"bindings[{idx}]: grants primitive escalation role '{role}'",
                        remediation="Replace 'roles/owner' with a least-privilege predefined or custom job-function role.",
                    )
                )

    if isinstance(doc.get("includedPermissions"), list):
        is_gcp = True
        perms = [str(p).strip() for p in doc["includedPermissions"] if isinstance(p, str)]
        for perm in perms:
            low = perm.lower()
            if low in GCP_ESCALATION_PERMISSIONS:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PRIVILEGE_ESCALATION_ACTION",
                        provider="gcp",
                        path=rel,
                        evidence=f"includedPermissions contains high-risk permission '{perm}'",
                        remediation="Remove wildcard or IAM-mutation permissions from custom role definitions unless strictly scoped.",
                    )
                )
            elif GCP_SERVICE_WILDCARD_RE.match(perm):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="BROAD_SERVICE_WILDCARD",
                        provider="gcp",
                        path=rel,
                        evidence=f"includedPermissions uses broad service wildcard '{perm}'",
                        remediation=f"Replace '{perm}' with explicit <service>.<resource>.<verb> permissions.",
                    )
                )

    return is_gcp, findings


def audit_azure_doc(doc: Dict[str, Any], rel: str) -> Tuple[bool, List[Finding]]:
    props = doc.get("properties") if isinstance(doc.get("properties"), dict) else doc
    perms = props.get("permissions") if isinstance(props, dict) else None
    if not isinstance(perms, list):
        return False, []

    is_azure = False
    findings: List[Finding] = []
    assignable = [str(s).strip() for s in to_list(props.get("assignableScopes")) if isinstance(s, str)]
    broad_scope = (not assignable) or any(s == "/" or s.lower().count("/") <= 2 for s in assignable)

    for idx, entry in enumerate(perms):
        if not isinstance(entry, dict):
            continue
        if not any(k in entry for k in ("actions", "dataActions", "notActions", "notDataActions")):
            continue
        is_azure = True
        combined_actions = [
            str(a).strip()
            for k in ("actions", "dataActions")
            for a in to_list(entry.get(k))
            if isinstance(a, str)
        ]
        for action in combined_actions:
            low = action.lower()
            if action == "*" and broad_scope:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="AZURE_WILDCARD_ALLOW",
                        provider="azure",
                        path=rel,
                        evidence=f"permissions[{idx}]: wildcard action '*' at broad assignable scope {assignable or ['<unspecified>']}",
                        remediation="Replace '*' with explicit resource provider actions and restrict assignableScopes to a resource group.",
                    )
                )
            elif low in AZURE_ESCALATION_ACTIONS and broad_scope:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PRIVILEGE_ESCALATION_ACTION",
                        provider="azure",
                        path=rel,
                        evidence=f"permissions[{idx}]: escalation action '{action}' at broad scope {assignable or ['<unspecified>']}",
                        remediation="Scope role-assignment write permissions to a dedicated resource group or remove from non-admin roles.",
                    )
                )
            elif AZURE_SERVICE_WILDCARD_RE.match(action):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="BROAD_SERVICE_WILDCARD",
                        provider="azure",
                        path=rel,
                        evidence=f"permissions[{idx}]: broad provider wildcard '{action}'",
                        remediation=f"Replace '{action}' with explicit control-plane or data-plane operations.",
                    )
                )

    return is_azure, findings


def sort_findings(findings: List[Finding]) -> List[Finding]:
    return sorted(
        findings,
        key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.provider, f.path, f.code, f.evidence),
    )


def build_report(target: Path, files: List[Path], base: Path) -> Dict[str, Any]:
    findings: List[Finding] = []
    iam_parsed = 0

    for fpath in files:
        rel = rel_label(fpath, base)
        try:
            raw = fpath.read_text(encoding="utf-8-sig")
            doc = json.loads(raw)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="INVALID_JSON",
                    provider="generic",
                    path=rel,
                    evidence=f"Unable to parse JSON policy document: {exc}",
                    remediation="Fix JSON syntax and re-run audit before approving deployment.",
                )
            )
            continue

        if not isinstance(doc, dict):
            continue

        aws_hit, aws_findings = audit_aws_doc(doc, rel)
        gcp_hit, gcp_findings = audit_gcp_doc(doc, rel)
        azure_hit, azure_findings = audit_azure_doc(doc, rel)

        if aws_hit or gcp_hit or azure_hit:
            iam_parsed += 1
            findings.extend(aws_findings)
            findings.extend(gcp_findings)
            findings.extend(azure_findings)

    sorted_findings = sort_findings(findings)
    critical = sum(1 for f in sorted_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in sorted_findings if f.severity == "MODERATE")
    minor = sum(1 for f in sorted_findings if f.severity == "MINOR")

    verdict = "NEEDS-REMEDIATION" if (critical > 0 or moderate > 0) else "PASS"
    return {
        "target": str(target),
        "verdict": verdict,
        "counts": {
            "files_scanned": len(files),
            "iam_files_parsed": iam_parsed,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in sorted_findings],
    }


def render_text(report: Dict[str, Any]) -> str:
    c = report["counts"]
    lines = [
        f"Cloud IAM Audit - {report['target']}",
        f"Verdict: {report['verdict']}",
        (
            f"Counts: files_scanned={c['files_scanned']} | iam_files_parsed={c['iam_files_parsed']} "
            f"| critical={c['critical']} | moderate={c['moderate']} | minor={c['minor']}"
        ),
    ]
    if not report["findings"]:
        lines.append("Findings: none")
    else:
        lines.append("Findings:")
        for item in report["findings"]:
            lines.append(
                f"  [{item['severity']}] {item['code']} ({item['provider']}) {item['path']}: "
                f"{item['evidence']} -> {item['remediation']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path)
    if not target.exists():
        msg = f"Target path does not exist: {target}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    files, base = collect_json_files(target)
    report = build_report(target, files, base)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))

    if args.dry_run or report["counts"]["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
