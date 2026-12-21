#!/usr/bin/env python3
"""Deterministic, offline, read-only Terraform HCL (.tf) and plan JSON auditor.

Python 3.10+ stdlib only. Never modifies files, invokes cloud APIs, or runs terraform.

Checks:
  - Stateful resource delete/replace in plan JSON resource_changes (CRITICAL)
  - Open 0.0.0.0/0 or ::/0 ingress on sensitive ports 22/3389/5432/3306/6379/27017 or all protocols (CRITICAL)
  - publicly_accessible = true or acl = "public-read" / "public-read-write" (CRITICAL)
  - encrypted = false or storage_encrypted = false (CRITICAL)
  - Hardcoded literal password/secret/access_key assignments (CRITICAL)
  - prevent_destroy = false on stateful resources (MODERATE)
  - Missing state locking on s3 backend or local backend usage (MODERATE)
  - Missing remote backend in terraform {} block when resources exist (MODERATE)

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
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    ".terraform",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

STATEFUL_TYPE_TOKENS: Tuple[str, ...] = (
    "db_instance",
    "rds_cluster",
    "s3_bucket",
    "storage_bucket",
    "sql_database",
    "dynamodb_table",
    "ebs_volume",
    "managed_disk",
)

SENSITIVE_PORTS: Tuple[int, ...] = (22, 3389, 5432, 3306, 6379, 27017)
OPEN_CIDRS: Set[str] = {"0.0.0.0/0", "::/0"}
PUBLIC_ACLS: Set[str] = {"public-read", "public-read-write"}
CREDENTIAL_KEYS: Set[str] = {
    "password",
    "master_password",
    "admin_password",
    "db_password",
    "secret_key",
    "access_key",
}
INGRESS_RESOURCE_TOKENS: Tuple[str, ...] = (
    "security_group",
    "firewall",
    "network_security_rule",
    "ingress_rule",
)

HCL_RESOURCE_RE = re.compile(r'^\s*resource\s+"([^"]+)"\s+"([^"]+)"\s*\{')
HCL_BLOCK_START_RE = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_-]*)(?:\s+"([^"]*)")?\s*\{')
HCL_ASSIGN_RE = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$')
HCL_STR_LIST_RE = re.compile(r'"([^"]*)"')
INTERP_ONLY_RE = re.compile(r"^\$\{[^{}]+\}$")
SAFE_REF_PREFIXES: Tuple[str, ...] = (
    "var.",
    "local.",
    "data.",
    "module.",
    "random_password.",
    "random_string.",
    "aws_secretsmanager_secret_version.",
    "google_secret_manager_secret_version.",
    "azurerm_key_vault_secret.",
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    resource: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Terraform .tf HCL and plan JSON safety auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target directory, .tf file, or terraform show -json plan export (default: current directory).",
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


def is_stateful_type(resource_type: str) -> bool:
    low = resource_type.lower()
    return any(tok in low for tok in STATEFUL_TYPE_TOKENS)


def is_ingress_resource(resource_type: str) -> bool:
    low = resource_type.lower()
    return any(tok in low for tok in INGRESS_RESOURCE_TOKENS)


def port_range_hits_sensitive(from_port: Any, to_port: Any, protocol: Any = None) -> List[int]:
    proto_str = str(protocol).strip().lower() if protocol is not None else ""
    if proto_str in ("-1", "all"):
        return list(SENSITIVE_PORTS)
    try:
        fp = int(from_port)
        tp = int(to_port)
    except (TypeError, ValueError):
        return []
    if fp == 0 and tp == 0 and proto_str in ("", "-1", "all"):
        return list(SENSITIVE_PORTS)
    lo, hi = min(fp, tp), max(fp, tp)
    return [p for p in SENSITIVE_PORTS if lo <= p <= hi]


def parse_port_spec_hits(ports: Any, protocol: Any = None) -> List[int]:
    proto_str = str(protocol).strip().lower() if protocol is not None else ""
    if proto_str in ("-1", "all"):
        return list(SENSITIVE_PORTS)
    hits: List[int] = []
    if not isinstance(ports, list):
        return hits
    for item in ports:
        s = str(item).strip()
        if s in ("*", "all", "0-65535"):
            return list(SENSITIVE_PORTS)
        if "-" in s:
            parts = s.split("-", 1)
            hits.extend(port_range_hits_sensitive(parts[0], parts[1], "tcp"))
        else:
            hits.extend(port_range_hits_sensitive(s, s, "tcp"))
    return sorted(set(hits))


def strip_hcl_comments(line: str, in_block_comment: bool) -> Tuple[str, bool]:
    out: List[str] = []
    i = 0
    n = len(line)
    in_quote = False
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            break
        if ch == "/" and nxt == "/":
            break
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block_comment


def count_braces_outside_quotes(text: str) -> Tuple[int, int]:
    opens = 0
    closes = 0
    in_quote = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_quote:
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == '"':
                in_quote = False
        else:
            if ch == '"':
                in_quote = True
            elif ch == "{":
                opens += 1
            elif ch == "}":
                closes += 1
        i += 1
    return opens, closes


def strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        return val[1:-1]
    return val


def is_hardcoded_hcl_secret(raw_value: str) -> bool:
    val = raw_value.strip()
    if not val or val == "null":
        return False
    if val.startswith('"') and val.endswith('"') and len(val) >= 2:
        inner = val[1:-1].strip()
        if not inner:
            return False
        if INTERP_ONLY_RE.match(inner):
            return False
        return True
    if val.startswith(SAFE_REF_PREFIXES):
        return False
    return False


def is_hardcoded_json_secret(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    stripped = val.strip()
    if not stripped:
        return False
    if stripped.lower() in ("(known after apply)", "null", "sensitive"):
        return False
    return True


def _check_hcl_ingress_block(
    rel_path: str,
    resource_addr: str,
    block_line: int,
    attrs: Dict[str, Tuple[int, str]],
    findings: List[Finding],
) -> None:
    cidr_values: List[str] = []
    for key in ("cidr_blocks", "ipv6_cidr_blocks", "source_ranges"):
        if key in attrs:
            cidr_values.extend(HCL_STR_LIST_RE.findall(attrs[key][1]))
    for key in ("cidr_ipv4", "cidr_ipv6"):
        if key in attrs:
            cidr_values.append(strip_quotes(attrs[key][1]))
    open_hits = sorted(set(cidr_values).intersection(OPEN_CIDRS))
    if not open_hits:
        return

    protocol = strip_quotes(attrs["protocol"][1]) if "protocol" in attrs else None
    if not protocol and "ip_protocol" in attrs:
        protocol = strip_quotes(attrs["ip_protocol"][1])

    from_port = strip_quotes(attrs["from_port"][1]) if "from_port" in attrs else None
    to_port = strip_quotes(attrs["to_port"][1]) if "to_port" in attrs else None

    sensitive_hits: List[int] = []
    if from_port is not None or to_port is not None or (protocol and protocol.lower() in ("-1", "all")):
        sensitive_hits = port_range_hits_sensitive(from_port, to_port, protocol)
    elif "ports" in attrs:
        ports_list = HCL_STR_LIST_RE.findall(attrs["ports"][1])
        sensitive_hits = parse_port_spec_hits(ports_list, protocol)
    elif "destination_port_range" in attrs:
        dpr = strip_quotes(attrs["destination_port_range"][1])
        sensitive_hits = parse_port_spec_hits([dpr], protocol)

    if sensitive_hits:
        ports_label = ",".join(str(p) for p in sensitive_hits)
        findings.append(
            Finding(
                severity="CRITICAL",
                code="OPEN_INGRESS_SENSITIVE_PORT",
                path=rel_path,
                line=block_line,
                resource=resource_addr,
                message=f"Ingress allows {','.join(open_hits)} on sensitive port(s): {ports_label}.",
                suggestion="Restrict CIDR blocks to approved VPN, bastion, or private subnet ranges.",
            )
        )


def audit_hcl_file(path: Path, rel_path: str, findings: List[Finding]) -> Tuple[bool, bool, bool]:
    """Audit a single .tf file. Returns (has_resources, has_terraform_block, has_backend_block)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="UNREADABLE_FILE",
                path=rel_path,
                line=1,
                resource=rel_path,
                message=f"Unable to read file: {exc}",
                suggestion="Ensure file permissions allow read access.",
            )
        )
        return False, False, False

    has_resources = False
    has_terraform_block = False
    has_backend_block = False

    # Stack frames: (kind, name, start_line, depth_after_open, attrs_dict)
    stack: List[Tuple[str, str, int, int, Dict[str, Tuple[int, str]]]] = []
    depth = 0
    in_block_comment = False

    # Accumulate multiline list values inside active block
    multiline_key: Optional[str] = None
    multiline_line = 0
    multiline_buf: List[str] = []

    def current_resource() -> Tuple[str, str]:
        for kind, name, _, _, _ in stack:
            if kind == "resource":
                # name encoded as "type.label"
                parts = name.split(".", 1)
                return parts[0], name
        return "", rel_path

    def flush_attr(key: str, line_no: int, val: str) -> None:
        if stack:
            stack[-1][4][key] = (line_no, val)
        res_type, res_addr = current_resource()
        low_key = key.lower()
        clean_val = strip_quotes(val).lower()

        if low_key == "publicly_accessible" and clean_val == "true":
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PUBLIC_EXPOSURE",
                    path=rel_path,
                    line=line_no,
                    resource=res_addr,
                    message="Database or resource sets publicly_accessible = true.",
                    suggestion="Set publicly_accessible = false and place resource in private subnets.",
                )
            )
        elif low_key == "acl" and clean_val in PUBLIC_ACLS:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PUBLIC_EXPOSURE",
                    path=rel_path,
                    line=line_no,
                    resource=res_addr,
                    message=f'Storage bucket sets public acl = "{clean_val}".',
                    suggestion='Set acl = "private" and enable bucket public access blocks.',
                )
            )
        elif low_key in ("encrypted", "storage_encrypted") and clean_val == "false":
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNENCRYPTED_STORAGE",
                    path=rel_path,
                    line=line_no,
                    resource=res_addr,
                    message=f"Storage or database sets {low_key} = false.",
                    suggestion=f"Set {low_key} = true and attach a KMS encryption key.",
                )
            )
        elif low_key == "prevent_destroy" and clean_val == "false" and is_stateful_type(res_type):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="PREVENT_DESTROY_DISABLED",
                    path=rel_path,
                    line=line_no,
                    resource=res_addr,
                    message="Stateful resource explicitly sets prevent_destroy = false.",
                    suggestion="Set prevent_destroy = true inside the lifecycle block.",
                )
            )
        elif low_key in CREDENTIAL_KEYS and is_hardcoded_hcl_secret(val):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="HARDCODED_CREDENTIAL",
                    path=rel_path,
                    line=line_no,
                    resource=res_addr,
                    message=f"Hardcoded literal credential assigned to {key}.",
                    suggestion="Replace with a variable, secret manager data source, or random_password reference and rotate the exposed credential.",
                )
            )

    def on_block_close(frame: Tuple[str, str, int, int, Dict[str, Tuple[int, str]]]) -> None:
        kind, name, start_line, _, attrs = frame
        res_type, res_addr = current_resource()
        if kind == "ingress" or kind == "allow":
            _check_hcl_ingress_block(rel_path, res_addr, start_line, attrs, findings)
        elif kind == "resource":
            parts = name.split(".", 1)
            rtype = parts[0]
            if is_ingress_resource(rtype):
                _check_hcl_ingress_block(rel_path, name, start_line, attrs, findings)
        elif kind == "backend":
            backend_name = name.lower()
            if backend_name == "local":
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_STATE_LOCKING",
                        path=rel_path,
                        line=start_line,
                        resource="terraform.backend.local",
                        message="Terraform uses local backend without remote state locking.",
                        suggestion="Use an encrypted remote backend (s3, gcs, azurerm) with state locking enabled.",
                    )
                )
            elif backend_name == "s3":
                has_ddb = "dynamodb_table" in attrs and bool(strip_quotes(attrs["dynamodb_table"][1]))
                has_lockfile = (
                    "use_lockfile" in attrs and strip_quotes(attrs["use_lockfile"][1]).lower() == "true"
                )
                if not has_ddb and not has_lockfile:
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="MISSING_STATE_LOCKING",
                            path=rel_path,
                            line=start_line,
                            resource="terraform.backend.s3",
                            message="S3 backend is missing dynamodb_table or use_lockfile = true state locking.",
                            suggestion="Add use_lockfile = true or configure dynamodb_table for state locking.",
                        )
                    )

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        cleaned, in_block_comment = strip_hcl_comments(raw_line, in_block_comment)
        stripped = cleaned.strip()
        if not stripped:
            continue

        if multiline_key is not None:
            multiline_buf.append(stripped)
            if "]" in stripped:
                combined = " ".join(multiline_buf)
                key = multiline_key
                mline = multiline_line
                multiline_key = None
                multiline_buf = []
                flush_attr(key, mline, combined)
            continue

        res_match = HCL_RESOURCE_RE.match(cleaned)
        if res_match:
            has_resources = True
            opens, closes = count_braces_outside_quotes(cleaned)
            depth += opens
            rtype, rlabel = res_match.group(1), res_match.group(2)
            frame = ("resource", f"{rtype}.{rlabel}", line_no, depth, {})
            stack.append(frame)
            depth -= closes
            while stack and depth < stack[-1][3]:
                popped = stack.pop()
                on_block_close(popped)
            continue

        blk_match = HCL_BLOCK_START_RE.match(cleaned)
        if blk_match and "=" not in cleaned.split("{", 1)[0]:
            bkind = blk_match.group(1).lower()
            bname = blk_match.group(2) or ""
            opens, closes = count_braces_outside_quotes(cleaned)
            depth += opens
            if bkind == "terraform":
                has_terraform_block = True
            elif bkind == "backend":
                has_backend_block = True
            frame = (bkind, bname, line_no, depth, {})
            stack.append(frame)
            depth -= closes
            while stack and depth < stack[-1][3]:
                popped = stack.pop()
                on_block_close(popped)
            continue

        assign_match = HCL_ASSIGN_RE.match(cleaned)
        if assign_match:
            akey = assign_match.group(1)
            aval = assign_match.group(2)
            if aval.startswith("[") and "]" not in aval:
                multiline_key = akey
                multiline_line = line_no
                multiline_buf = [aval]
                continue
            flush_attr(akey, line_no, aval)

        opens, closes = count_braces_outside_quotes(cleaned)
        depth = max(0, depth + opens - closes)
        while stack and depth < stack[-1][3]:
            popped = stack.pop()
            on_block_close(popped)

    while stack:
        on_block_close(stack.pop())

    return has_resources, has_terraform_block, has_backend_block


def _check_plan_ingress_obj(
    rel_path: str,
    addr: str,
    obj: Dict[str, Any],
    findings: List[Finding],
) -> None:
    cidrs: List[str] = []
    for key in ("cidr_blocks", "ipv6_cidr_blocks", "source_ranges"):
        raw = obj.get(key)
        if isinstance(raw, list):
            cidrs.extend(str(c).strip() for c in raw)
    for key in ("cidr_ipv4", "cidr_ipv6"):
        raw = obj.get(key)
        if isinstance(raw, str):
            cidrs.append(raw.strip())
    open_hits = sorted(set(cidrs).intersection(OPEN_CIDRS))
    if not open_hits:
        return

    protocol = obj.get("protocol", obj.get("ip_protocol"))
    hits: List[int] = []
    if "from_port" in obj or "to_port" in obj or str(protocol).lower() in ("-1", "all"):
        hits = port_range_hits_sensitive(obj.get("from_port"), obj.get("to_port"), protocol)
    elif isinstance(obj.get("ports"), list):
        hits = parse_port_spec_hits(obj.get("ports"), protocol)
    elif isinstance(obj.get("destination_port_range"), str):
        hits = parse_port_spec_hits([obj["destination_port_range"]], protocol)

    if hits:
        ports_label = ",".join(str(p) for p in hits)
        findings.append(
            Finding(
                severity="CRITICAL",
                code="OPEN_INGRESS_SENSITIVE_PORT",
                path=rel_path,
                line=1,
                resource=addr,
                message=f"Planned ingress allows {','.join(open_hits)} on sensitive port(s): {ports_label}.",
                suggestion="Restrict CIDR blocks to approved VPN, bastion, or private subnet ranges.",
            )
        )


def _walk_config_module(
    rel_path: str,
    module_obj: Dict[str, Any],
    findings: List[Finding],
) -> None:
    resources = module_obj.get("resources", [])
    if isinstance(resources, list):
        for res in resources:
            if not isinstance(res, dict):
                continue
            rtype = str(res.get("type", ""))
            addr = str(res.get("address", rtype))
            if is_stateful_type(rtype) and res.get("prevent_destroy") is False:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="PREVENT_DESTROY_DISABLED",
                        path=rel_path,
                        line=1,
                        resource=addr,
                        message="Stateful resource configuration sets prevent_destroy = false.",
                        suggestion="Set prevent_destroy = true in the resource lifecycle block.",
                    )
                )
    module_calls = module_obj.get("module_calls", {})
    if isinstance(module_calls, dict):
        for call in module_calls.values():
            if isinstance(call, dict) and isinstance(call.get("module"), dict):
                _walk_config_module(rel_path, call["module"], findings)


def audit_plan_json(path: Path, rel_path: str, findings: List[Finding]) -> bool:
    """Audit a terraform show -json plan export. Returns True if parsed as a plan JSON."""
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(
            Finding(
                severity="MODERATE",
                code="INVALID_PLAN_JSON",
                path=rel_path,
                line=1,
                resource=rel_path,
                message=f"Unable to parse JSON file: {exc}",
                suggestion="Re-export the plan with terraform show -json <planfile> > plan.json.",
            )
        )
        return False

    if not isinstance(data, dict):
        return False
    if "resource_changes" not in data and "planned_values" not in data and "format_version" not in data:
        return False

    resource_changes = data.get("resource_changes", [])
    if isinstance(resource_changes, list):
        for rc in resource_changes:
            if not isinstance(rc, dict):
                continue
            addr = str(rc.get("address", "<unknown>"))
            rtype = str(rc.get("type", ""))
            change = rc.get("change", {})
            if not isinstance(change, dict):
                continue
            actions = change.get("actions", [])
            if not isinstance(actions, list):
                actions = []
            after = change.get("after")
            if not isinstance(after, dict):
                after = {}

            if "delete" in actions and is_stateful_type(rtype):
                action_desc = ",".join(str(a) for a in actions)
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="STATEFUL_RESOURCE_DELETE",
                        path=rel_path,
                        line=1,
                        resource=addr,
                        message=f"Plan schedules [{action_desc}] on stateful resource type {rtype}.",
                        suggestion="Verify snapshot/backup coverage and obtain explicit approval before applying.",
                    )
                )

            # Skip attribute checks for pure destroy actions where after is empty
            if not after:
                continue

            if after.get("publicly_accessible") is True:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PUBLIC_EXPOSURE",
                        path=rel_path,
                        line=1,
                        resource=addr,
                        message="Planned resource sets publicly_accessible = true.",
                        suggestion="Set publicly_accessible = false and use private networking.",
                    )
                )

            acl = after.get("acl")
            if isinstance(acl, str) and acl.strip().lower() in PUBLIC_ACLS:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PUBLIC_EXPOSURE",
                        path=rel_path,
                        line=1,
                        resource=addr,
                        message=f'Planned bucket sets public acl = "{acl.strip().lower()}".',
                        suggestion='Set acl = "private" and enforce bucket public access blocks.',
                    )
                )

            for enc_key in ("encrypted", "storage_encrypted"):
                if after.get(enc_key) is False:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNENCRYPTED_STORAGE",
                            path=rel_path,
                            line=1,
                            resource=addr,
                            message=f"Planned resource sets {enc_key} = false.",
                            suggestion=f"Enable {enc_key} = true with KMS encryption.",
                        )
                    )

            if is_stateful_type(rtype) and after.get("prevent_destroy") is False:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="PREVENT_DESTROY_DISABLED",
                        path=rel_path,
                        line=1,
                        resource=addr,
                        message="Planned stateful resource sets prevent_destroy = false.",
                        suggestion="Set prevent_destroy = true in the resource lifecycle block.",
                    )
                )

            for cred_key in CREDENTIAL_KEYS:
                if cred_key in after and is_hardcoded_json_secret(after[cred_key]):
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="HARDCODED_CREDENTIAL",
                            path=rel_path,
                            line=1,
                            resource=addr,
                            message=f"Planned resource contains hardcoded literal value for {cred_key}.",
                            suggestion="Use a secret manager reference or ephemeral variable and rotate the exposed credential.",
                        )
                    )

            if is_ingress_resource(rtype):
                _check_plan_ingress_obj(rel_path, addr, after, findings)
            ingress_list = after.get("ingress")
            if isinstance(ingress_list, list):
                for rule in ingress_list:
                    if isinstance(rule, dict):
                        _check_plan_ingress_obj(rel_path, addr, rule, findings)
            allow_list = after.get("allow")
            if isinstance(allow_list, list) and is_ingress_resource(rtype):
                for rule in allow_list:
                    if isinstance(rule, dict):
                        merged = dict(rule)
                        if "source_ranges" not in merged and "source_ranges" in after:
                            merged["source_ranges"] = after["source_ranges"]
                        _check_plan_ingress_obj(rel_path, addr, merged, findings)

    config = data.get("configuration")
    if isinstance(config, dict) and isinstance(config.get("root_module"), dict):
        _walk_config_module(rel_path, config["root_module"], findings)

    return True


def discover_targets(target: Path) -> Tuple[List[Path], List[Path]]:
    if target.is_file():
        low = target.suffix.lower()
        if low == ".tf":
            return [target], []
        if low == ".json":
            return [], [target]
        return [], []
    tf_files: List[Path] = []
    json_files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            fpath = root_path / fname
            low = fpath.suffix.lower()
            if low == ".tf":
                tf_files.append(fpath)
            elif low == ".json":
                json_files.append(fpath)
    return tf_files, json_files


def format_rel(path: Path, base: Path) -> str:
    if base.is_file():
        return path.name
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.name


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path).resolve()
    if not target.exists():
        msg = f"Target path does not exist: {args.target_path}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"ERROR: {msg}", file=sys.stderr)
        return 2

    tf_files, json_files = discover_targets(target)
    findings: List[Finding] = []
    audited_files = 0

    any_resources = False
    any_tf_block = False
    any_backend = False
    dir_tf_files: Dict[Path, Tuple[bool, bool, bool]] = {}

    for tf_path in tf_files:
        rel = format_rel(tf_path, target)
        res, tfb, bkd = audit_hcl_file(tf_path, rel, findings)
        audited_files += 1
        parent = tf_path.parent
        prev = dir_tf_files.get(parent, (False, False, False))
        dir_tf_files[parent] = (prev[0] or res, prev[1] or tfb, prev[2] or bkd)
        any_resources = any_resources or res
        any_tf_block = any_tf_block or tfb
        any_backend = any_backend or bkd

    for parent, (has_res, has_tfb, has_bkd) in sorted(dir_tf_files.items()):
        if has_res and has_tfb and not has_bkd:
            rel_dir = format_rel(parent, target) if target.is_dir() else parent.name
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_REMOTE_BACKEND",
                    path=rel_dir,
                    line=1,
                    resource="terraform.backend",
                    message="Terraform configuration contains resources and a terraform {} block without a remote backend.",
                    suggestion="Configure an encrypted remote backend with state locking (e.g., s3 with use_lockfile = true or dynamodb_table).",
                )
            )

    for jp in json_files:
        rel = format_rel(jp, target)
        if audit_plan_json(jp, rel, findings):
            audited_files += 1

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.path, f.line, f.code))
    counts = {
        "files": audited_files,
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "minor": sum(1 for f in findings if f.severity == "MINOR"),
    }

    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-REMEDIATION"
    else:
        verdict = "SAFE-TO-APPLY"

    if args.format == "json":
        payload = {
            "target": str(args.target_path),
            "dry_run": args.dry_run,
            "verdict": verdict,
            "summary": counts,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"VERDICT: {verdict} "
            f"(files={counts['files']}, critical={counts['critical']}, "
            f"moderate={counts['moderate']}, minor={counts['minor']})"
        )
        for f in findings:
            print(
                f"  [{f.severity}] {f.code} {f.path}:{f.line} ({f.resource}): "
                f"{f.message} -> {f.suggestion}"
            )

    if args.dry_run or counts["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
