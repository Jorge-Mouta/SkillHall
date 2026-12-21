#!/usr/bin/env python3
"""Deterministic, offline, read-only Kubernetes YAML/JSON manifest auditor.

Python 3.10+ stdlib only. Never modifies files or connects to a cluster.

Checks:
  - securityContext.privileged: true (CRITICAL)
  - hostNetwork: true, hostPID: true, or hostIPC: true (CRITICAL)
  - securityContext.runAsUser: 0 (CRITICAL)
  - securityContext.allowPrivilegeEscalation: true (CRITICAL)
  - Container image using :latest or missing tag/digest (CRITICAL)
  - Missing securityContext.runAsNonRoot: true (MODERATE)
  - Missing resources.limits or resources.requests (cpu/memory) (MODERATE)
  - Missing livenessProbe or readinessProbe on Deployments/StatefulSets (MODERATE)
  - automountServiceAccountToken not explicitly set to false (MINOR)
  - securityContext.readOnlyRootFilesystem not explicitly set to true (MINOR)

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
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
POD_KINDS: Set[str] = {
    "Pod",
    "Deployment",
    "StatefulSet",
    "DaemonSet",
    "ReplicaSet",
    "Job",
    "CronJob",
}
PROBE_KINDS: Set[str] = {"Deployment", "StatefulSet"}
YAML_DOC_SEP_RE = re.compile(r"^---\s*(?:#.*)?$")
YAML_DOC_END_RE = re.compile(r"^\.\.\.\s*(?:#.*)?$")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    workload: str
    container: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Kubernetes YAML/JSON manifest auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target directory or Kubernetes .yaml/.yml/.json manifest path (default: current directory).",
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


# ---------------------------------------------------------------------------
# Minimal stdlib YAML subset parser (multi-document, block maps/lists, flow
# sequences/mappings, block scalars, comments, quotes).
# ---------------------------------------------------------------------------

def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and line[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
        elif in_double:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_double = False
        else:
            if ch == "'":
                in_single = True
            elif ch == '"':
                in_double = True
            elif ch == "#" and (i == 0 or line[i - 1].isspace()):
                return line[:i].rstrip()
        i += 1
    return line.rstrip()


def _split_top_level(text: str, sep: str) -> List[str]:
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    in_single = False
    in_double = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_single:
            buf.append(ch)
            if ch == "'":
                in_single = False
        elif in_double:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_double = False
        else:
            if ch == "'":
                in_single = True
                buf.append(ch)
            elif ch == '"':
                in_double = True
                buf.append(ch)
            elif ch in "[{":
                depth += 1
                buf.append(ch)
            elif ch in "]}":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == sep and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            else:
                buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _split_key_val(text: str) -> Optional[Tuple[str, str]]:
    in_single = False
    in_double = False
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_single:
            if ch == "'":
                in_single = False
        elif in_double:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_double = False
        else:
            if ch == "'":
                in_single = True
            elif ch == '"':
                in_double = True
            elif ch in "[{":
                depth += 1
            elif ch in "]}":
                depth = max(0, depth - 1)
            elif ch == ":" and depth == 0:
                if i + 1 == n or text[i + 1].isspace():
                    key = text[:i].strip()
                    val = text[i + 1 :].strip()
                    if (len(key) >= 2 and key[0] == '"' and key[-1] == '"') or (
                        len(key) >= 2 and key[0] == "'" and key[-1] == "'"
                    ):
                        key = key[1:-1]
                    return key, val
        i += 1
    return None


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "" or val in ("null", "Null", "NULL", "~"):
        return None
    if val in ("true", "True", "TRUE"):
        return True
    if val in ("false", "False", "FALSE"):
        return False
    if val.startswith('"') and val.endswith('"') and len(val) >= 2:
        inner = val[1:-1]
        inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    if val.startswith("'") and val.endswith("'") and len(val) >= 2:
        return val[1:-1].replace("''", "'")
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(p) for p in _split_top_level(inner, ",")]
    if val.startswith("{") and val.endswith("}"):
        inner = val[1:-1].strip()
        if not inner:
            return {}
        out: Dict[str, Any] = {}
        for item in _split_top_level(inner, ","):
            kv = _split_key_val(item)
            if kv is not None:
                out[kv[0]] = _parse_scalar(kv[1])
        return out
    if re.fullmatch(r"-?\d+", val):
        try:
            return int(val)
        except ValueError:
            return val
    if re.fullmatch(r"-?\d+\.\d+", val):
        try:
            return float(val)
        except ValueError:
            return val
    return val


def _parse_yaml_block(lines: List[Tuple[int, str]], idx: int, min_indent: int) -> Tuple[Any, int]:
    n = len(lines)
    if idx >= n or lines[idx][0] < min_indent:
        return None, idx

    first_indent, first_text = lines[idx]
    if first_text.startswith("- ") or first_text == "-":
        return _parse_yaml_list(lines, idx, first_indent)
    return _parse_yaml_map(lines, idx, first_indent)


def _skip_block_scalar(lines: List[Tuple[int, str]], idx: int, parent_indent: int) -> Tuple[str, int]:
    n = len(lines)
    collected: List[str] = []
    while idx < n and lines[idx][0] > parent_indent:
        collected.append(lines[idx][1])
        idx += 1
    return "\n".join(collected), idx


def _parse_yaml_map(lines: List[Tuple[int, str]], idx: int, map_indent: int) -> Tuple[Dict[str, Any], int]:
    result: Dict[str, Any] = {}
    n = len(lines)
    while idx < n:
        indent, text = lines[idx]
        if indent < map_indent:
            break
        if indent > map_indent:
            idx += 1
            continue
        if text.startswith("- ") or text == "-":
            break
        kv = _split_key_val(text)
        if kv is None:
            idx += 1
            continue
        key, val_str = kv
        idx += 1
        if val_str in ("|", "|-", "|+", ">", ">-", ">+"):
            scalar_val, idx = _skip_block_scalar(lines, idx, map_indent)
            result[key] = scalar_val
        elif val_str == "":
            if idx < n and (
                lines[idx][0] > map_indent
                or (
                    lines[idx][0] == map_indent
                    and (lines[idx][1].startswith("- ") or lines[idx][1] == "-")
                )
            ):
                child, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                result[key] = child
            else:
                result[key] = None
        else:
            result[key] = _parse_scalar(val_str)
    return result, idx


def _parse_yaml_list(lines: List[Tuple[int, str]], idx: int, list_indent: int) -> Tuple[List[Any], int]:
    items: List[Any] = []
    n = len(lines)
    while idx < n:
        indent, text = lines[idx]
        if indent < list_indent:
            break
        if indent > list_indent or not (text.startswith("- ") or text == "-"):
            break
        after_dash = "" if text == "-" else text[2:].lstrip()
        extra_indent = indent + 2
        idx += 1

        if after_dash == "":
            if idx < n and lines[idx][0] > list_indent:
                child, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                items.append(child)
            else:
                items.append(None)
            continue

        kv = _split_key_val(after_dash)
        if kv is not None:
            item_map: Dict[str, Any] = {}
            k, v_str = kv
            if v_str in ("|", "|-", "|+", ">", ">-", ">+"):
                scalar_val, idx = _skip_block_scalar(lines, idx, indent)
                item_map[k] = scalar_val
            elif v_str == "":
                if idx < n and lines[idx][0] > extra_indent:
                    child, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    item_map[k] = child
                elif idx < n and lines[idx][0] == extra_indent and (
                    lines[idx][1].startswith("- ") or lines[idx][1] == "-"
                ):
                    child, idx = _parse_yaml_list(lines, idx, extra_indent)
                    item_map[k] = child
                else:
                    item_map[k] = None
            else:
                item_map[k] = _parse_scalar(v_str)

            # Parse continuation keys belonging to this list-item mapping
            if idx < n and lines[idx][0] > list_indent:
                cont_indent = lines[idx][0]
                if not (lines[idx][1].startswith("- ") or lines[idx][1] == "-"):
                    cont_map, idx = _parse_yaml_map(lines, idx, cont_indent)
                    item_map.update(cont_map)
            items.append(item_map)
        else:
            items.append(_parse_scalar(after_dash))
    return items, idx


def parse_yaml_documents(text: str) -> List[Any]:
    docs_raw: List[List[Tuple[int, str]]] = []
    cur: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        if YAML_DOC_SEP_RE.match(raw_line):
            if cur:
                docs_raw.append(cur)
                cur = []
            continue
        if YAML_DOC_END_RE.match(raw_line):
            if cur:
                docs_raw.append(cur)
                cur = []
            continue
        stripped_comment = _strip_yaml_comment(raw_line)
        if not stripped_comment.strip():
            continue
        indent = len(stripped_comment) - len(stripped_comment.lstrip(" "))
        cur.append((indent, stripped_comment.strip()))
    if cur:
        docs_raw.append(cur)

    parsed: List[Any] = []
    for doc_lines in docs_raw:
        if not doc_lines:
            continue
        obj, _ = _parse_yaml_block(doc_lines, 0, doc_lines[0][0])
        if obj is not None:
            parsed.append(obj)
    return parsed


# ---------------------------------------------------------------------------
# Kubernetes manifest checks
# ---------------------------------------------------------------------------

def is_unpinned_image(image: str) -> Tuple[bool, str]:
    img = image.strip()
    if not img:
        return True, "empty image reference"
    if "{{" in img or "}}" in img:
        return False, "template"
    if "@sha256:" in img:
        return False, "digest"
    last_segment = img.rsplit("/", 1)[-1]
    if ":" not in last_segment:
        return True, f"image '{img}' omits an explicit tag or @sha256 digest"
    tag = last_segment.split(":", 1)[1]
    if not tag or tag.lower() == "latest":
        return True, f"image '{img}' uses mutable ':latest' or empty tag"
    return False, "pinned"


def extract_pod_spec(doc: Dict[str, Any]) -> Tuple[str, str, Optional[Dict[str, Any]]]:
    kind = str(doc.get("kind", ""))
    meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
    name = str(meta.get("name", "<unnamed>"))
    workload = f"{kind}/{name}"
    spec = doc.get("spec")
    if not isinstance(spec, dict):
        return kind, workload, None
    if kind == "Pod":
        return kind, workload, spec
    if kind == "CronJob":
        jt = spec.get("jobTemplate")
        if isinstance(jt, dict) and isinstance(jt.get("spec"), dict):
            tpl = jt["spec"].get("template")
            if isinstance(tpl, dict) and isinstance(tpl.get("spec"), dict):
                return kind, workload, tpl["spec"]
        return kind, workload, None
    tpl = spec.get("template")
    if isinstance(tpl, dict) and isinstance(tpl.get("spec"), dict):
        return kind, workload, tpl["spec"]
    return kind, workload, None


def audit_document(doc: Any, rel_path: str, findings: List[Finding]) -> bool:
    """Audit a single parsed K8s document. Returns True if it was a K8s workload manifest."""
    if not isinstance(doc, dict):
        return False
    kind = doc.get("kind")
    if not isinstance(kind, str) or kind not in POD_KINDS:
        return False
    kind, workload, pod_spec = extract_pod_spec(doc)
    if not isinstance(pod_spec, dict):
        return False

    pod_sc = pod_spec.get("securityContext") if isinstance(pod_spec.get("securityContext"), dict) else {}
    pod_run_as_user = pod_sc.get("runAsUser")
    pod_run_as_non_root = pod_sc.get("runAsNonRoot")

    for host_flag in ("hostNetwork", "hostPID", "hostIPC"):
        if pod_spec.get(host_flag) is True:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="HOST_NAMESPACE_ENABLED",
                    path=rel_path,
                    workload=workload,
                    container="<pod>",
                    message=f"Pod enables {host_flag}: true, bypassing namespace isolation.",
                    suggestion=f"Remove {host_flag}: true or set it to false.",
                )
            )

    if pod_spec.get("automountServiceAccountToken") is not False:
        findings.append(
            Finding(
                severity="MINOR",
                code="AUTOMOUNT_SA_TOKEN_DEFAULT",
                path=rel_path,
                workload=workload,
                container="<pod>",
                message="automountServiceAccountToken is not explicitly set to false.",
                suggestion="Set automountServiceAccountToken: false unless the workload calls the Kubernetes API.",
            )
        )

    pod_is_root = pod_run_as_user == 0 or str(pod_run_as_user) == "0"
    if pod_is_root:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="RUN_AS_ROOT",
                path=rel_path,
                workload=workload,
                container="<pod>",
                message="Pod securityContext sets runAsUser: 0 (root).",
                suggestion="Set a non-zero UID (e.g., runAsUser: 10001) and runAsNonRoot: true.",
            )
        )

    container_groups: List[Tuple[bool, List[Any]]] = []
    if isinstance(pod_spec.get("initContainers"), list):
        container_groups.append((True, pod_spec["initContainers"]))
    if isinstance(pod_spec.get("containers"), list):
        container_groups.append((False, pod_spec["containers"]))

    for is_init, clist in container_groups:
        for entry in clist:
            if not isinstance(entry, dict):
                continue
            cname = str(entry.get("name", "<unnamed>"))
            sc = entry.get("securityContext") if isinstance(entry.get("securityContext"), dict) else {}

            image_raw = entry.get("image")
            if isinstance(image_raw, str):
                bad, reason = is_unpinned_image(image_raw)
                if bad:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="UNPINNED_IMAGE_TAG",
                            path=rel_path,
                            workload=workload,
                            container=cname,
                            message=f"Container {reason}.",
                            suggestion="Pin an explicit immutable version tag or @sha256: digest.",
                        )
                    )
                elif reason == "template":
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="UNRENDERED_TEMPLATE_VALUE",
                            path=rel_path,
                            workload=workload,
                            container=cname,
                            message=f"Container image '{image_raw}' contains an unrendered template expression.",
                            suggestion="Render Helm/template values before running the pre-deploy audit.",
                        )
                    )
            else:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNPINNED_IMAGE_TAG",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message="Container omits an image reference.",
                        suggestion="Specify an explicit pinned image tag or @sha256: digest.",
                    )
                )

            if sc.get("privileged") is True:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="PRIVILEGED_CONTAINER",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message="Container enables securityContext.privileged: true.",
                        suggestion="Set privileged: false and drop unnecessary Linux capabilities.",
                    )
                )

            if sc.get("allowPrivilegeEscalation") is True:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ALLOW_PRIVILEGE_ESCALATION",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message="Container enables securityContext.allowPrivilegeEscalation: true.",
                        suggestion="Set allowPrivilegeEscalation: false.",
                    )
                )

            c_run_as_user = sc.get("runAsUser")
            c_is_root = c_run_as_user == 0 or str(c_run_as_user) == "0"
            if c_is_root:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="RUN_AS_ROOT",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message="Container securityContext sets runAsUser: 0 (root).",
                        suggestion="Set a non-zero UID (e.g., runAsUser: 10001) and runAsNonRoot: true.",
                    )
                )
            elif not pod_is_root:
                c_non_root = sc.get("runAsNonRoot")
                effective_non_root = c_non_root if c_non_root is not None else pod_run_as_non_root
                if effective_non_root is not True:
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="MISSING_RUN_AS_NON_ROOT",
                            path=rel_path,
                            workload=workload,
                            container=cname,
                            message="Container lacks runAsNonRoot: true at pod or container level.",
                            suggestion="Set securityContext.runAsNonRoot: true.",
                        )
                    )

            if sc.get("readOnlyRootFilesystem") is not True:
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="WRITABLE_ROOT_FILESYSTEM",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message="Container does not set securityContext.readOnlyRootFilesystem: true.",
                        suggestion="Set readOnlyRootFilesystem: true and mount emptyDir for writable paths.",
                    )
                )

            resources = entry.get("resources") if isinstance(entry.get("resources"), dict) else {}
            limits = resources.get("limits") if isinstance(resources.get("limits"), dict) else {}
            requests = resources.get("requests") if isinstance(resources.get("requests"), dict) else {}
            missing_limits = [k for k in ("cpu", "memory") if k not in limits or limits[k] is None]
            missing_requests = [k for k in ("cpu", "memory") if k not in requests or requests[k] is None]
            if missing_limits:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_RESOURCE_LIMITS",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message=f"Container is missing resources.limits for: {', '.join(missing_limits)}.",
                        suggestion="Define explicit cpu and memory values under resources.limits.",
                    )
                )
            if missing_requests:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_RESOURCE_REQUESTS",
                        path=rel_path,
                        workload=workload,
                        container=cname,
                        message=f"Container is missing resources.requests for: {', '.join(missing_requests)}.",
                        suggestion="Define explicit cpu and memory values under resources.requests.",
                    )
                )

            if not is_init and kind in PROBE_KINDS:
                if not isinstance(entry.get("livenessProbe"), dict):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="MISSING_LIVENESS_PROBE",
                            path=rel_path,
                            workload=workload,
                            container=cname,
                            message=f"{kind} container is missing livenessProbe.",
                            suggestion="Configure a livenessProbe (httpGet, tcpSocket, grpc, or exec).",
                        )
                    )
                if not isinstance(entry.get("readinessProbe"), dict):
                    findings.append(
                        Finding(
                            severity="MODERATE",
                            code="MISSING_READINESS_PROBE",
                            path=rel_path,
                            workload=workload,
                            container=cname,
                            message=f"{kind} container is missing readinessProbe.",
                            suggestion="Configure a readinessProbe to gate traffic until healthy.",
                        )
                    )

    return True


def discover_manifests(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    found: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            fpath = root_path / fname
            if fpath.suffix.lower() in (".yaml", ".yml", ".json"):
                found.append(fpath)
    return found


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

    files = discover_manifests(target)
    findings: List[Finding] = []
    audited_manifests = 0

    for fpath in files:
        rel = format_rel(fpath, target)
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNREADABLE_FILE",
                    path=rel,
                    workload="<file>",
                    container="<file>",
                    message=f"Unable to read manifest: {exc}",
                    suggestion="Ensure file permissions allow read access.",
                )
            )
            continue

        docs: List[Any] = []
        if fpath.suffix.lower() == ".json":
            try:
                loaded = json.loads(text)
            except json.JSONDecodeError as exc:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="INVALID_JSON",
                        path=rel,
                        workload="<file>",
                        container="<file>",
                        message=f"Invalid JSON manifest: {exc}",
                        suggestion="Fix JSON syntax before deploying.",
                    )
                )
                continue
            if isinstance(loaded, dict) and loaded.get("kind") == "List" and isinstance(loaded.get("items"), list):
                docs.extend(loaded["items"])
            elif isinstance(loaded, list):
                docs.extend(loaded)
            else:
                docs.append(loaded)
        else:
            docs = parse_yaml_documents(text)

        file_had_workload = False
        for doc in docs:
            if audit_document(doc, rel, findings):
                file_had_workload = True
        if file_had_workload:
            audited_manifests += 1

    findings.sort(
        key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.path, f.workload, f.container, f.code)
    )
    counts = {
        "manifests": audited_manifests,
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "minor": sum(1 for f in findings if f.severity == "MINOR"),
    }

    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-HARDENING"
    else:
        verdict = "READY"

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
            f"(manifests={counts['manifests']}, critical={counts['critical']}, "
            f"moderate={counts['moderate']}, minor={counts['minor']})"
        )
        for f in findings:
            print(
                f"  [{f.severity}] {f.code} {f.path} ({f.workload} / {f.container}): "
                f"{f.message} -> {f.suggestion}"
            )

    if args.dry_run or counts["critical"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
