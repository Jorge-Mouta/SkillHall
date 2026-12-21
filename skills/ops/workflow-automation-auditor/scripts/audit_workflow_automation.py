#!/usr/bin/env python3
"""Deterministic, offline, read-only workflow automation auditor.

Python 3.10+ stdlib only. Supports n8n-style JSON exports and generic
workflow orchestration definitions in JSON or simple YAML (no PyYAML required).

Checks:
  - UNAUTHENTICATED_WEBHOOK (CRITICAL)
  - HARDCODED_CREDENTIAL_IN_PARAMS (CRITICAL)
  - UNBOUNDED_CYCLE (CRITICAL)
  - TLS_VALIDATION_DISABLED (CRITICAL)
  - MISSING_ERROR_HANDLER (MODERATE)
  - HTTP_NODE_MISSING_TIMEOUT (MODERATE)
  - HTTP_NODE_MISSING_RETRY (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing target, or parse error
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

SUPPORTED_EXTENSIONS: Set[str] = {".json", ".yaml", ".yml"}

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "_site",
}

SEVERITY_RANK: Dict[str, int] = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

SENSITIVE_PARAM_KEYS: Set[str] = {
    "api_key",
    "apikey",
    "x-api-key",
    "token",
    "access_token",
    "accesstoken",
    "auth_token",
    "authtoken",
    "password",
    "passwd",
    "client_secret",
    "clientsecret",
    "secret",
    "webhook_secret",
    "private_key",
    "authorization",
}

KNOWN_SECRET_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{12,}"), "hardcoded Bearer token"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "API key prefix sk-"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "token prefix ghp_"),
    (re.compile(r"\bxox[bp]-[A-Za-z0-9\-]{10,}"), "token prefix xox*"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "access key prefix AKIA"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"), "API key prefix AIza"),
)

TLS_TRUE_DISABLE_KEYS: Set[str] = {
    "allowunauthorizedcerts",
    "ignoresslerrors",
    "ignoressl",
    "insecure",
}

TLS_FALSE_DISABLE_KEYS: Set[str] = {
    "rejectunauthorized",
    "verifyssl",
    "verify",
}

LOOP_GUARD_TYPE_HINTS: Tuple[str, ...] = (
    "splitinbatches",
    "loop",
    "iterator",
    "maxiterations",
    "limit",
    "throttle",
)

LOOP_CAP_PARAM_KEYS: Set[str] = {
    "maxiterations",
    "max_iterations",
    "batchsize",
    "batch_size",
    "limit",
    "maxloops",
    "max_loops",
    "maxruns",
    "max_runs",
}

HTTP_TYPE_HINTS: Tuple[str, ...] = (
    "httprequest",
    "http_request",
    "http-request",
    "rest",
    "fetch",
    "axios",
)

SKIP_GENERIC_JSON_FILENAMES: Set[str] = {
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "trigger-suite.json",
    "eval-suite.json",
    "expected.json",
    "domains.json",
}


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    node: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deterministic offline workflow automation auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target workflow file or directory to audit (default: current directory).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without returning exit code 1 on CRITICAL items.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "" or val.lower() in ("null", "none", "~"):
        return None
    if val.lower() == "true":
        return True
    if val.lower() == "false":
        return False
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(part) for part in inner.split(",")]
    if val.startswith("{") and val.endswith("}"):
        try:
            return json.loads(val)
        except Exception:
            return val
    if re.fullmatch(r"-?\d+", val):
        try:
            return int(val)
        except ValueError:
            pass
    if re.fullmatch(r"-?\d+\.\d+", val):
        try:
            return float(val)
        except ValueError:
            pass
    return val


def parse_simple_yaml(text: str) -> Any:
    """Minimal stdlib YAML subset parser for workflow mappings and lists."""
    tokens: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_yaml_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((indent, cleaned.strip()))

    if not tokens:
        return {}

    def parse_block(idx: int, min_indent: int) -> Tuple[Any, int]:
        if idx >= len(tokens):
            return None, idx
        cur_indent, cur_text = tokens[idx]
        if cur_text.startswith("- ") or cur_text == "-":
            items: List[Any] = []
            while idx < len(tokens):
                ind, txt = tokens[idx]
                if ind < min_indent or ind != cur_indent or not (txt.startswith("- ") or txt == "-"):
                    break
                rest = txt[2:].strip() if txt.startswith("- ") else ""
                idx += 1
                if not rest:
                    if idx < len(tokens) and tokens[idx][0] > cur_indent:
                        sub, idx = parse_block(idx, tokens[idx][0])
                        items.append(sub)
                    else:
                        items.append(None)
                elif ":" in rest and not (rest.startswith('"') or rest.startswith("'")):
                    k, v = rest.split(":", 1)
                    entry: Dict[str, Any] = {}
                    key = k.strip().strip("'\"")
                    val_str = v.strip()
                    if val_str == "":
                        if idx < len(tokens) and tokens[idx][0] > cur_indent:
                            sub, idx = parse_block(idx, tokens[idx][0])
                            entry[key] = sub
                        else:
                            entry[key] = None
                    else:
                        entry[key] = _parse_yaml_scalar(val_str)
                    if idx < len(tokens) and tokens[idx][0] > cur_indent:
                        extra_ind = tokens[idx][0]
                        if not tokens[idx][1].startswith("- "):
                            extra_map, idx = parse_mapping(idx, extra_ind)
                            if isinstance(extra_map, dict):
                                entry.update(extra_map)
                    items.append(entry)
                else:
                    items.append(_parse_yaml_scalar(rest))
            return items, idx
        return parse_mapping(idx, cur_indent)

    def parse_mapping(idx: int, expected_indent: int) -> Tuple[Dict[str, Any], int]:
        mapping: Dict[str, Any] = {}
        while idx < len(tokens):
            ind, txt = tokens[idx]
            if ind < expected_indent or ind != expected_indent:
                break
            if txt.startswith("- ") or ":" not in txt:
                break
            k, v = txt.split(":", 1)
            key = k.strip().strip("'\"")
            val_str = v.strip()
            idx += 1
            if val_str == "":
                if idx < len(tokens) and tokens[idx][0] > expected_indent:
                    sub, idx = parse_block(idx, tokens[idx][0])
                    mapping[key] = sub
                elif idx < len(tokens) and tokens[idx][0] == expected_indent and tokens[idx][1].startswith("- "):
                    sub, idx = parse_block(idx, tokens[idx][0])
                    mapping[key] = sub
                else:
                    mapping[key] = None
            else:
                mapping[key] = _parse_yaml_scalar(val_str)
        return mapping, idx

    result, _ = parse_block(0, tokens[0][0])
    return result


def load_workflow_doc(path: Path) -> Tuple[Any, str | None]:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return None, str(exc)
    if path.suffix.lower() == ".json":
        try:
            return json.loads(raw), None
        except json.JSONDecodeError as exc:
            return None, f"JSON parse error: {exc}"
    try:
        return parse_simple_yaml(raw), None
    except Exception as exc:
        return None, f"YAML parse error: {exc}"


def is_workflow_document(doc: Any) -> bool:
    if not isinstance(doc, dict):
        return False
    nodes = doc.get("nodes") or doc.get("steps")
    return isinstance(nodes, list) and any(isinstance(n, dict) for n in nodes)


def is_expression_reference(val: str) -> bool:
    stripped = val.strip()
    if stripped.startswith(("{{", "={{", "${", "$json", "$node", "$credentials", "$vars")):
        return True
    if stripped.startswith("<") and stripped.endswith(">"):
        return True
    if stripped.upper().startswith("REDACTED"):
        return True
    return False


def mask_hint(val: str) -> str:
    clean = val.strip()
    if len(clean) <= 6:
        return "***"
    return f"{clean[:3]}...{clean[-2:]}"


def get_node_name(node: Dict[str, Any], index: int) -> str:
    for key in ("name", "id"):
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return f"node_{index}"


def get_node_params(node: Dict[str, Any]) -> Dict[str, Any]:
    for key in ("parameters", "config", "params"):
        val = node.get(key)
        if isinstance(val, dict):
            return val
    return {}


def is_webhook_trigger(node: Dict[str, Any]) -> bool:
    ntype = str(node.get("type", "")).lower()
    if "webhook" in ntype:
        return True
    if "trigger" in ntype and ("webhookId" in node or "path" in get_node_params(node)):
        return True
    return False


def is_http_node(node: Dict[str, Any]) -> bool:
    ntype = str(node.get("type", "")).lower()
    return any(hint in ntype for hint in HTTP_TYPE_HINTS)


def is_error_trigger_node(node: Dict[str, Any]) -> bool:
    ntype = str(node.get("type", "")).lower()
    return "errortrigger" in ntype or "error_trigger" in ntype or "error_handler" in ntype or "errorhandler" in ntype


def is_loop_guard_node(node: Dict[str, Any]) -> bool:
    ntype = str(node.get("type", "")).lower()
    nname = str(node.get("name", "")).lower()
    params = get_node_params(node)
    has_type_hint = any(h in ntype or h in nname for h in LOOP_GUARD_TYPE_HINTS)
    for k, v in params.items():
        if k.lower() in LOOP_CAP_PARAM_KEYS and isinstance(v, (int, float)) and v > 0:
            return True
    for k, v in node.items():
        if k.lower() in LOOP_CAP_PARAM_KEYS and isinstance(v, (int, float)) and v > 0:
            return True
    if has_type_hint and "batchSize" in params:
        bs = params.get("batchSize")
        if isinstance(bs, (int, float)) and bs > 0:
            return True
    return False


def walk_dict_for_secrets_and_tls(
    obj: Any,
    key_path: str,
    rel_path: str,
    node_name: str,
    findings: List[Finding],
    reported_secrets: Set[Tuple[str, str]],
) -> None:
    if isinstance(obj, dict):
        # Handle n8n headerParameters.parameters = [{"name": "...", "value": "..."}]
        if "name" in obj and "value" in obj and isinstance(obj["name"], str) and isinstance(obj["value"], str):
            hname = obj["name"].strip().lower()
            hval = obj["value"].strip()
            if hname in SENSITIVE_PARAM_KEYS and len(hval) >= 6 and not is_expression_reference(hval):
                marker = (node_name, f"header:{hname}")
                if marker not in reported_secrets:
                    reported_secrets.add(marker)
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="HARDCODED_CREDENTIAL_IN_PARAMS",
                            path=rel_path,
                            node=node_name,
                            message=(
                                f"Inline credential literal in header '{obj['name']}' "
                                f"(masked: {mask_hint(hval)})."
                            ),
                            suggestion="Move secret to a managed credential store and rotate the exposed token.",
                        )
                    )
        for k, v in obj.items():
            kl = str(k).lower()
            child_path = f"{key_path}.{k}" if key_path else str(k)
            if kl in TLS_TRUE_DISABLE_KEYS and v is True:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="TLS_VALIDATION_DISABLED",
                        path=rel_path,
                        node=node_name,
                        message=f"TLS certificate validation disabled via {child_path}: true.",
                        suggestion="Set to false and configure a valid CA bundle.",
                    )
                )
            elif kl in TLS_FALSE_DISABLE_KEYS and v is False:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="TLS_VALIDATION_DISABLED",
                        path=rel_path,
                        node=node_name,
                        message=f"TLS certificate validation disabled via {child_path}: false.",
                        suggestion="Re-enable TLS verification and trust the server CA certificate.",
                    )
                )

            if kl in SENSITIVE_PARAM_KEYS and isinstance(v, str):
                stripped = v.strip()
                if len(stripped) >= 6 and not is_expression_reference(stripped):
                    marker = (node_name, child_path)
                    if marker not in reported_secrets:
                        reported_secrets.add(marker)
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="HARDCODED_CREDENTIAL_IN_PARAMS",
                                path=rel_path,
                                node=node_name,
                                message=(
                                    f"Inline credential literal in parameter '{child_path}' "
                                    f"(masked: {mask_hint(stripped)})."
                                ),
                                suggestion="Move credential to vault/managed credentials and rotate the exposed value.",
                            )
                        )
            walk_dict_for_secrets_and_tls(v, child_path, rel_path, node_name, findings, reported_secrets)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            walk_dict_for_secrets_and_tls(item, f"{key_path}[{i}]", rel_path, node_name, findings, reported_secrets)
    elif isinstance(obj, str):
        if is_expression_reference(obj):
            return
        for pat, label in KNOWN_SECRET_PATTERNS:
            match = pat.search(obj)
            if match:
                marker = (node_name, label)
                if marker not in reported_secrets:
                    reported_secrets.add(marker)
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="HARDCODED_CREDENTIAL_IN_PARAMS",
                            path=rel_path,
                            node=node_name,
                            message=(
                                f"Detected {label} inside '{key_path or 'parameters'}' "
                                f"(masked: {mask_hint(match.group(0))})."
                            ),
                            suggestion="Replace inline token with a credential reference and rotate it immediately.",
                        )
                    )


def build_adjacency_graph(doc: Dict[str, Any], nodes: List[Dict[str, Any]]) -> Dict[str, Set[str]]:
    graph: Dict[str, Set[str]] = defaultdict(set)
    node_names = [get_node_name(n, i) for i, n in enumerate(nodes)]
    for name in node_names:
        graph.setdefault(name, set())

    # n8n connections format: {"Source": {"main": [[{"node": "Target", ...}]]}}
    connections = doc.get("connections")
    if isinstance(connections, dict):
        for src, outputs in connections.items():
            if isinstance(outputs, dict):
                for branch_groups in outputs.values():
                    if isinstance(branch_groups, list):
                        for branch in branch_groups:
                            if isinstance(branch, list):
                                for edge in branch:
                                    if isinstance(edge, dict) and isinstance(edge.get("node"), str):
                                        graph[src].add(edge["node"])
            elif isinstance(outputs, list):
                for target in outputs:
                    if isinstance(target, str):
                        graph[src].add(target)

    # Generic edges format: [{"from": "a", "to": "b"}]
    edges = doc.get("edges")
    if isinstance(edges, list):
        for edge in edges:
            if isinstance(edge, dict):
                src = edge.get("from") or edge.get("source")
                dst = edge.get("to") or edge.get("target")
                if isinstance(src, str) and isinstance(dst, str):
                    graph[src].add(dst)

    # Node-inline next / transitions / depends_on
    for idx, node in enumerate(nodes):
        src = node_names[idx]
        for key in ("next", "transitions"):
            nxt = node.get(key)
            if isinstance(nxt, str):
                graph[src].add(nxt)
            elif isinstance(nxt, list):
                for item in nxt:
                    if isinstance(item, str):
                        graph[src].add(item)
                    elif isinstance(item, dict) and isinstance(item.get("node"), str):
                        graph[src].add(item["node"])
        deps = node.get("depends_on")
        if isinstance(deps, list):
            for dep in deps:
                if isinstance(dep, str):
                    graph[dep].add(src)

    return graph


def find_cycles_scc(graph: Dict[str, Set[str]]) -> List[List[str]]:
    """Tarjan's algorithm returning SCCs of size > 1 or self-loops."""
    index_counter = [0]
    stack: List[str] = []
    on_stack: Set[str] = set()
    indices: Dict[str, int] = {}
    lowlinks: Dict[str, int] = {}
    sccs: List[List[str]] = []

    all_nodes = sorted(set(graph.keys()) | {dst for targets in graph.values() for dst in targets})

    def strongconnect(node: str) -> None:
        indices[node] = index_counter[0]
        lowlinks[node] = index_counter[0]
        index_counter[0] += 1
        stack.append(node)
        on_stack.add(node)

        for neighbor in sorted(graph.get(node, set())):
            if neighbor not in indices:
                strongconnect(neighbor)
                lowlinks[node] = min(lowlinks[node], lowlinks[neighbor])
            elif neighbor in on_stack:
                lowlinks[node] = min(lowlinks[node], indices[neighbor])

        if lowlinks[node] == indices[node]:
            component: List[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == node:
                    break
            if len(component) > 1 or node in graph.get(node, set()):
                sccs.append(sorted(component))

    for node in all_nodes:
        if node not in indices:
            strongconnect(node)

    return sccs


def audit_workflow(doc: Dict[str, Any], rel_path: str) -> Tuple[List[Finding], int]:
    findings: List[Finding] = []
    raw_nodes = doc.get("nodes") or doc.get("steps") or []
    nodes: List[Dict[str, Any]] = [n for n in raw_nodes if isinstance(n, dict)]
    node_map: Dict[str, Dict[str, Any]] = {}
    reported_secrets: Set[Tuple[str, str]] = set()

    has_error_trigger = False
    http_nodes_without_error = 0
    actionable_http_count = 0

    for idx, node in enumerate(nodes):
        name = get_node_name(node, idx)
        node_map[name] = node
        params = get_node_params(node)

        if is_error_trigger_node(node):
            has_error_trigger = True

        # 1. Unauthenticated webhook triggers
        if is_webhook_trigger(node):
            auth_val = params.get("authentication")
            if auth_val is None:
                auth_val = params.get("auth")
            if auth_val is None:
                auth_val = node.get("authentication")
            if auth_val is None:
                auth_val = node.get("auth")
            has_creds = bool(node.get("credentials"))
            auth_empty = auth_val is None or auth_val is False or str(auth_val).strip().lower() in ("", "none", "null", "false")
            if auth_empty and not has_creds:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNAUTHENTICATED_WEBHOOK",
                        path=rel_path,
                        node=name,
                        message=f"Webhook trigger '{name}' has no authentication configured (authentication={auth_val!r}).",
                        suggestion="Require HMAC signature, header auth token, basic auth, or JWT backed by credentials.",
                    )
                )

        # 2. Inline secrets & TLS validation checks
        walk_dict_for_secrets_and_tls(params, "", rel_path, name, findings, reported_secrets)
        if "headers" in node and isinstance(node["headers"], (dict, list)):
            walk_dict_for_secrets_and_tls(node["headers"], "headers", rel_path, name, findings, reported_secrets)

        # 3. HTTP timeouts & retries
        if is_http_node(node):
            actionable_http_count += 1
            opts = params.get("options") if isinstance(params.get("options"), dict) else {}
            timeout_val = opts.get("timeout")
            if timeout_val is None:
                timeout_val = params.get("timeout")
            if timeout_val is None:
                timeout_val = node.get("timeout")
            timeout_ok = False
            if isinstance(timeout_val, (int, float)) and timeout_val > 0:
                timeout_ok = True
            elif isinstance(timeout_val, str) and timeout_val.strip():
                timeout_ok = True
            if not timeout_ok:
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="HTTP_NODE_MISSING_TIMEOUT",
                        path=rel_path,
                        node=name,
                        message=f"HTTP node '{name}' is missing a positive finite timeout.",
                        suggestion="Set an explicit timeout (e.g., parameters.options.timeout = 15000 ms).",
                    )
                )

            has_retry = bool(
                node.get("retryOnFail") is True
                or node.get("retry")
                or params.get("retry")
                or opts.get("retry")
                or (isinstance(node.get("maxTries"), int) and node.get("maxTries", 0) > 1)
            )
            if not has_retry:
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="HTTP_NODE_MISSING_RETRY",
                        path=rel_path,
                        node=name,
                        message=f"HTTP node '{name}' does not configure bounded retry/backoff.",
                        suggestion="Enable retryOnFail with bounded maxTries and waitBetweenTries for transient failures.",
                    )
                )

            has_node_error_cfg = bool(
                node.get("continueOnFail") is True
                or node.get("onError")
                or node.get("on_error")
            )
            if not has_node_error_cfg:
                http_nodes_without_error += 1

    # 4. Graph cycle detection without loop/iteration cap
    graph = build_adjacency_graph(doc, nodes)
    for scc in find_cycles_scc(graph):
        guarded = any(
            name in node_map and is_loop_guard_node(node_map[name])
            for name in scc
        )
        if not guarded:
            cycle_label = " -> ".join(scc)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNBOUNDED_CYCLE",
                    path=rel_path,
                    node=scc[0],
                    message=f"Cyclic connection path without explicit loop/iteration guard: {cycle_label}.",
                    suggestion="Insert a loop/limit guard with an explicit maxIterations or batchSize cap.",
                )
            )

    # 5. Missing workflow-level or node-level error handler
    settings = doc.get("settings") if isinstance(doc.get("settings"), dict) else {}
    has_global_error_wf = bool(
        settings.get("errorWorkflow")
        or doc.get("errorWorkflow")
        or doc.get("error_workflow")
        or doc.get("on_error")
        or doc.get("onError")
    )
    if not has_global_error_wf and not has_error_trigger:
        if (actionable_http_count > 0 and http_nodes_without_error > 0) or len(nodes) >= 2:
            if http_nodes_without_error > 0 or not any(
                n.get("continueOnFail") is True or n.get("onError") or n.get("on_error")
                for n in nodes
            ):
                findings.append(
                    Finding(
                        severity="MODERATE",
                        code="MISSING_ERROR_HANDLER",
                        path=rel_path,
                        node="<workflow>",
                        message="Workflow lacks a configured errorWorkflow, error trigger node, or node-level onError handler.",
                        suggestion="Attach settings.errorWorkflow (or on_error fallback) to alert on failed executions.",
                    )
                )

    return findings, len(nodes)


def collect_target_files(target: Path, extra_ignores: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    ignored = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    results: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            if fname.lower() in SKIP_GENERIC_JSON_FILENAMES:
                continue
            fpath = root_path / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                results.append(fpath)
    return results


def run_audit(target: Path, extra_ignores: Set[str], dry_run: bool) -> Tuple[Dict[str, object], int]:
    files = collect_target_files(target, extra_ignores)
    base_root = target.parent if target.is_file() else target
    findings: List[Finding] = []
    workflows_audited = 0
    total_nodes = 0

    for fpath in files:
        doc, err = load_workflow_doc(fpath)
        if err:
            if target.is_file():
                sys.stderr.write(f"error: failed to parse {fpath}: {err}\n")
                return {}, 2
            continue
        if not is_workflow_document(doc):
            continue
        workflows_audited += 1
        rel_path = fpath.relative_to(base_root).as_posix()
        wf_findings, node_count = audit_workflow(doc, rel_path)
        total_nodes += node_count
        findings.extend(wf_findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path, item.node))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    report: Dict[str, object] = {
        "status": status,
        "dry_run": dry_run,
        "target": target.as_posix(),
        "summary": {
            "files_scanned": len(files),
            "workflows_audited": workflows_audited,
            "nodes_inspected": total_nodes,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }
    return report, exit_code


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Workflow Automation Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Workflows: {summary['workflows_audited']} | "
            f"Nodes: {summary['nodes_inspected']}"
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
            lines.append(
                f"{item['severity']} | {item['code']} | {item['path']}::{item['node']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    report, exit_code = run_audit(target=target, extra_ignores=extra_ignores, dry_run=args.dry_run)
    if exit_code == 2:
        return 2

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
