#!/usr/bin/env python3
"""Deterministic API contract compatibility checker (OpenAPI 3.x JSON, JSON Schema, JSON payloads).

Zero external dependencies (Python 3.10+ stdlib only). Offline and read-only.
Exit codes:
  0 = COMPATIBLE (or --dry-run)
  1 = BREAKING (one or more CRITICAL findings without --dry-run)
  2 = Usage, I/O, or JSON parse error
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}


@dataclass
class Finding:
    severity: str  # CRITICAL | INFO
    code: str
    location: str
    detail: str
    remediation: str


def _json_type_name(value: Any) -> str:
    """Return canonical JSON type name, checking bool before int."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _resolve_ref(doc: Dict[str, Any], schema: Any, seen: Optional[Set[str]] = None) -> Dict[str, Any]:
    """Resolve local JSON Pointer $ref safely with cycle detection."""
    if not isinstance(schema, dict):
        return {}
    if "$ref" not in schema:
        return _merge_all_of(doc, schema, seen or set())
    ref = schema["$ref"]
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return schema
    visited = set(seen or set())
    if ref in visited:
        return {}
    visited.add(ref)
    node: Any = doc
    for raw_part in ref[2:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return {}
    if isinstance(node, dict):
        merged = dict(node)
        for k, v in schema.items():
            if k != "$ref":
                merged[k] = v
        return _resolve_ref(doc, merged, visited)
    return {}


def _merge_all_of(doc: Dict[str, Any], schema: Dict[str, Any], seen: Set[str]) -> Dict[str, Any]:
    """Flatten shallow OpenAPI allOf compositions into a combined schema dict."""
    all_of = schema.get("allOf")
    if not isinstance(all_of, list):
        return schema
    merged: Dict[str, Any] = {k: v for k, v in schema.items() if k != "allOf"}
    props: Dict[str, Any] = dict(merged.get("properties", {})) if isinstance(merged.get("properties"), dict) else {}
    reqs: Set[str] = set(merged.get("required", [])) if isinstance(merged.get("required"), list) else set()
    for part in all_of:
        resolved = _resolve_ref(doc, part, seen)
        if not isinstance(resolved, dict):
            continue
        if "type" in resolved and "type" not in merged:
            merged["type"] = resolved["type"]
        if isinstance(resolved.get("properties"), dict):
            props.update(resolved["properties"])
        if isinstance(resolved.get("required"), list):
            reqs.update(str(r) for r in resolved["required"])
        if "enum" in resolved and "enum" not in merged:
            merged["enum"] = resolved["enum"]
        if "nullable" in resolved and "nullable" not in merged:
            merged["nullable"] = resolved["nullable"]
    if props:
        merged["properties"] = props
    if reqs:
        merged["required"] = sorted(reqs)
    return merged


def _schema_types(schema: Dict[str, Any]) -> Tuple[Set[str], bool]:
    """Extract normalized type set and nullable flag from OpenAPI 3.0/3.1 or JSON Schema."""
    raw_type = schema.get("type")
    nullable = bool(schema.get("nullable", False))
    types: Set[str] = set()
    if isinstance(raw_type, str):
        if raw_type == "null":
            nullable = True
        else:
            types.add(raw_type)
    elif isinstance(raw_type, list):
        for t in raw_type:
            if t == "null":
                nullable = True
            elif isinstance(t, str):
                types.add(t)
    if not types:
        if isinstance(schema.get("properties"), dict):
            types.add("object")
        elif "items" in schema:
            types.add("array")
    return types, nullable


def _compare_enums(
    base_enum: Any,
    cand_enum: Any,
    location: str,
    direction: str,
    findings: List[Finding],
) -> None:
    if not isinstance(base_enum, list) or not isinstance(cand_enum, list):
        return
    base_set = {json.dumps(v, sort_keys=True) for v in base_enum}
    cand_set = {json.dumps(v, sort_keys=True) for v in cand_enum}
    removed = sorted(base_set - cand_set)
    added = sorted(cand_set - base_set)
    if removed:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="ENUM_NARROWED",
                location=location,
                detail=f"{direction} enum removed values: {', '.join(removed)}",
                remediation="Restore removed enum values or introduce a new major API version.",
            )
        )
    if added:
        findings.append(
            Finding(
                severity="INFO",
                code="ENUM_WIDENED",
                location=location,
                detail=f"{direction} enum added values: {', '.join(added)}",
                remediation="Confirm consumers handle unknown enum values gracefully." if direction == "response" else "No action required for backward compatibility.",
            )
        )


def _compare_schemas(
    base_doc: Dict[str, Any],
    cand_doc: Dict[str, Any],
    base_raw: Any,
    cand_raw: Any,
    location: str,
    direction: str,  # "request" | "response" | "schema"
    findings: List[Finding],
    depth: int = 0,
) -> None:
    if depth > 12:
        return
    base = _resolve_ref(base_doc, base_raw)
    cand = _resolve_ref(cand_doc, cand_raw)
    if not base and not cand:
        return

    base_types, base_null = _schema_types(base)
    cand_types, cand_null = _schema_types(cand)
    if base_types and cand_types and base_types != cand_types:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TYPE_CHANGED",
                location=location,
                detail=f"{direction} type changed from {sorted(base_types)} to {sorted(cand_types)}",
                remediation="Keep the existing type on this version or introduce a new versioned field/endpoint.",
            )
        )
        return

    if direction == "response" and not base_null and cand_null:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TYPE_CHANGED",
                location=location,
                detail="response field became nullable",
                remediation="Avoid emitting null for previously non-null response fields without a major version bump.",
            )
        )
    elif direction == "request" and base_null and not cand_null:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TYPE_CHANGED",
                location=location,
                detail="request field stopped accepting null",
                remediation="Continue accepting null on this version or coordinate a breaking migration.",
            )
        )

    if "enum" in base and "enum" in cand:
        _compare_enums(base.get("enum"), cand.get("enum"), location, direction, findings)
    elif "enum" not in base and "enum" in cand:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="ENUM_NARROWED",
                location=location,
                detail=f"{direction} introduced enum constraint restricting previously open values",
                remediation="Document as a breaking constraint change or move to a new major version.",
            )
        )

    base_props = base.get("properties") if isinstance(base.get("properties"), dict) else {}
    cand_props = cand.get("properties") if isinstance(cand.get("properties"), dict) else {}
    base_req = set(str(x) for x in base.get("required", [])) if isinstance(base.get("required"), list) else set()
    cand_req = set(str(x) for x in cand.get("required", [])) if isinstance(cand.get("required"), list) else set()

    if base_props or cand_props or base_req or cand_req:
        for prop_name in sorted(base_props):
            prop_loc = f"{location}.{prop_name}"
            if prop_name not in cand_props:
                code = "REQUEST_FIELD_REMOVED" if direction == "request" else "RESPONSE_FIELD_REMOVED"
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code=code,
                        location=prop_loc,
                        detail=f"{direction} field '{prop_name}' was removed",
                        remediation="Keep the legacy field (expand-and-contract) and deprecate before removal.",
                    )
                )
            else:
                _compare_schemas(
                    base_doc,
                    cand_doc,
                    base_props[prop_name],
                    cand_props[prop_name],
                    prop_loc,
                    direction,
                    findings,
                    depth + 1,
                )

        for prop_name in sorted(cand_props):
            if prop_name in base_props:
                continue
            prop_loc = f"{location}.{prop_name}"
            if direction in ("request", "schema") and prop_name in cand_req:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="REQUIRED_REQUEST_FIELD_ADDED",
                        location=prop_loc,
                        detail=f"new required {direction} field '{prop_name}' added",
                        remediation="Make the new field optional with a safe default or release under a new major version.",
                    )
                )
            else:
                findings.append(
                    Finding(
                        severity="INFO",
                        code="ADDITIVE_FIELD",
                        location=prop_loc,
                        detail=f"additive {direction} field '{prop_name}' added",
                        remediation="Verify no strict consumers reject unknown fields.",
                    )
                )

        for req_name in sorted(cand_req - base_req):
            if req_name in base_props:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="REQUIRED_REQUEST_FIELD_ADDED" if direction != "response" else "RESPONSE_FIELD_BECAME_REQUIRED",
                        location=f"{location}.{req_name}",
                        detail=f"existing field '{req_name}' became required in {direction}",
                        remediation="Keep the field optional on the current version or bump the major version.",
                    )
                )

    if "items" in base and "items" in cand:
        _compare_schemas(
            base_doc,
            cand_doc,
            base["items"],
            cand["items"],
            f"{location}[]",
            direction,
            findings,
            depth + 1,
        )


def _extract_json_schema(content_map: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(content_map, dict):
        return None
    if "application/json" in content_map and isinstance(content_map["application/json"], dict):
        sch = content_map["application/json"].get("schema")
        if isinstance(sch, dict):
            return sch
    for media_type in sorted(content_map):
        if "json" in media_type.lower() and isinstance(content_map[media_type], dict):
            sch = content_map[media_type].get("schema")
            if isinstance(sch, dict):
                return sch
    return None


def _param_key(param: Dict[str, Any]) -> Tuple[str, str]:
    return (str(param.get("in", "")), str(param.get("name", "")))


def _compare_parameters(
    base_doc: Dict[str, Any],
    cand_doc: Dict[str, Any],
    base_params: List[Any],
    cand_params: List[Any],
    op_loc: str,
    findings: List[Finding],
) -> None:
    b_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for p in base_params:
        rp = _resolve_ref(base_doc, p)
        if rp.get("name"):
            b_map[_param_key(rp)] = rp
    c_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for p in cand_params:
        rp = _resolve_ref(cand_doc, p)
        if rp.get("name"):
            c_map[_param_key(rp)] = rp

    for key in sorted(b_map):
        p_loc = f"{op_loc} param({key[0]}:{key[1]})"
        if key not in c_map:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="REQUEST_PARAM_REMOVED",
                    location=p_loc,
                    detail=f"parameter '{key[1]}' in '{key[0]}' was removed",
                    remediation="Preserve the existing parameter during deprecation or bump major version.",
                )
            )
            continue
        bp, cp = b_map[key], c_map[key]
        if not bool(bp.get("required", False)) and bool(cp.get("required", False)):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="REQUIRED_REQUEST_FIELD_ADDED",
                    location=p_loc,
                    detail=f"existing parameter '{key[1]}' in '{key[0]}' became required",
                    remediation="Keep the parameter optional with a default value on this version.",
                )
            )
        if "schema" in bp and "schema" in cp:
            _compare_schemas(base_doc, cand_doc, bp["schema"], cp["schema"], p_loc, "request", findings)

    for key in sorted(c_map):
        if key in b_map:
            continue
        cp = c_map[key]
        p_loc = f"{op_loc} param({key[0]}:{key[1]})"
        if bool(cp.get("required", False)):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="REQUIRED_REQUEST_FIELD_ADDED",
                    location=p_loc,
                    detail=f"new required parameter '{key[1]}' in '{key[0]}' added",
                    remediation="Make the new parameter optional with a default or release under a new major version.",
                )
            )
        else:
            findings.append(
                Finding(
                    severity="INFO",
                    code="ADDITIVE_PARAM",
                    location=p_loc,
                    detail=f"new optional parameter '{key[1]}' in '{key[0]}' added",
                    remediation="No action required for backward compatibility.",
                )
            )


def _compare_openapi(base_doc: Dict[str, Any], cand_doc: Dict[str, Any], findings: List[Finding]) -> None:
    base_paths = base_doc.get("paths") if isinstance(base_doc.get("paths"), dict) else {}
    cand_paths = cand_doc.get("paths") if isinstance(cand_doc.get("paths"), dict) else {}

    if not base_paths and not cand_paths:
        base_schemas = base_doc.get("components", {}).get("schemas", {}) if isinstance(base_doc.get("components"), dict) else {}
        cand_schemas = cand_doc.get("components", {}).get("schemas", {}) if isinstance(cand_doc.get("components"), dict) else {}
        if isinstance(base_schemas, dict) and isinstance(cand_schemas, dict):
            for name in sorted(base_schemas):
                if name not in cand_schemas:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="SCHEMA_REMOVED",
                            location=f"#/components/schemas/{name}",
                            detail=f"component schema '{name}' was removed",
                            remediation="Retain the schema until consumers migrate or bump major version.",
                        )
                    )
                else:
                    _compare_schemas(
                        base_doc,
                        cand_doc,
                        base_schemas[name],
                        cand_schemas[name],
                        f"#/components/schemas/{name}",
                        "schema",
                        findings,
                    )
            for name in sorted(cand_schemas):
                if name not in base_schemas:
                    findings.append(
                        Finding(
                            severity="INFO",
                            code="ADDITIVE_SCHEMA",
                            location=f"#/components/schemas/{name}",
                            detail=f"new component schema '{name}' added",
                            remediation="No action required for backward compatibility.",
                        )
                    )
        return

    for path in sorted(base_paths):
        b_item = base_paths[path] if isinstance(base_paths[path], dict) else {}
        c_item = cand_paths.get(path) if isinstance(cand_paths.get(path), dict) else None
        if c_item is None:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="ENDPOINT_REMOVED",
                    location=path,
                    detail=f"endpoint path '{path}' was removed",
                    remediation="Keep the legacy route active until deprecated and replaced in a new major version.",
                )
            )
            continue

        b_path_params = b_item.get("parameters", []) if isinstance(b_item.get("parameters"), list) else []
        c_path_params = c_item.get("parameters", []) if isinstance(c_item.get("parameters"), list) else []

        for method in sorted(m for m in b_item if m.lower() in HTTP_METHODS):
            op_loc = f"{method.upper()} {path}"
            if method not in c_item or not isinstance(c_item[method], dict):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="ENDPOINT_REMOVED",
                        location=op_loc,
                        detail=f"HTTP method '{method.upper()}' on '{path}' was removed",
                        remediation="Restore the HTTP method or deprecate and move to a new major version.",
                    )
                )
                continue
            b_op = b_item[method]
            c_op = c_item[method]

            b_params = list(b_path_params) + (b_op.get("parameters", []) if isinstance(b_op.get("parameters"), list) else [])
            c_params = list(c_path_params) + (c_op.get("parameters", []) if isinstance(c_op.get("parameters"), list) else [])
            _compare_parameters(base_doc, cand_doc, b_params, c_params, op_loc, findings)

            b_req_body = _resolve_ref(base_doc, b_op.get("requestBody")) if b_op.get("requestBody") else {}
            c_req_body = _resolve_ref(cand_doc, c_op.get("requestBody")) if c_op.get("requestBody") else {}
            b_req_schema = _extract_json_schema(b_req_body.get("content"))
            c_req_schema = _extract_json_schema(c_req_body.get("content"))
            if b_req_schema and c_req_schema:
                _compare_schemas(
                    base_doc,
                    cand_doc,
                    b_req_schema,
                    c_req_schema,
                    f"{op_loc} requestBody",
                    "request",
                    findings,
                )
            elif not b_req_schema and c_req_schema and bool(c_req_body.get("required", False)):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="REQUIRED_REQUEST_FIELD_ADDED",
                        location=f"{op_loc} requestBody",
                        detail="operation introduced a required JSON requestBody",
                        remediation="Keep requestBody optional on this version or release under a new major version.",
                    )
                )

            b_resps = b_op.get("responses") if isinstance(b_op.get("responses"), dict) else {}
            c_resps = c_op.get("responses") if isinstance(c_op.get("responses"), dict) else {}
            for status in sorted(b_resps):
                resp_loc = f"{op_loc} response[{status}]"
                if status not in c_resps:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="STATUS_CODE_REMOVED",
                            location=resp_loc,
                            detail=f"response status code '{status}' was removed",
                            remediation="Preserve documented status codes or update API major version.",
                        )
                    )
                    continue
                b_resp = _resolve_ref(base_doc, b_resps[status])
                c_resp = _resolve_ref(cand_doc, c_resps[status])
                b_resp_schema = _extract_json_schema(b_resp.get("content"))
                c_resp_schema = _extract_json_schema(c_resp.get("content"))
                if b_resp_schema and c_resp_schema:
                    _compare_schemas(
                        base_doc,
                        cand_doc,
                        b_resp_schema,
                        c_resp_schema,
                        resp_loc,
                        "response",
                        findings,
                    )

            for status in sorted(c_resps):
                if status not in b_resps:
                    findings.append(
                        Finding(
                            severity="INFO",
                            code="STATUS_CODE_ADDED",
                            location=f"{op_loc} response[{status}]",
                            detail=f"new response status code '{status}' added",
                            remediation="Document retry and error-handling behavior for clients.",
                        )
                    )

        for method in sorted(m for m in c_item if m.lower() in HTTP_METHODS):
            if method not in b_item:
                findings.append(
                    Finding(
                        severity="INFO",
                        code="ENDPOINT_ADDED",
                        location=f"{method.upper()} {path}",
                        detail=f"new HTTP method '{method.upper()}' added on '{path}'",
                        remediation="No action required for backward compatibility.",
                    )
                )

    for path in sorted(cand_paths):
        if path not in base_paths:
            findings.append(
                Finding(
                    severity="INFO",
                    code="ENDPOINT_ADDED",
                    location=path,
                    detail=f"new endpoint path '{path}' added",
                    remediation="No action required for backward compatibility.",
                )
            )


def _compare_payloads(base: Any, cand: Any, location: str, findings: List[Finding], depth: int = 0) -> None:
    if depth > 16:
        return
    bt = _json_type_name(base)
    ct = _json_type_name(cand)
    if bt != ct:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="TYPE_CHANGED",
                location=location,
                detail=f"value type changed from '{bt}' to '{ct}'",
                remediation="Preserve the existing JSON value type or version the payload contract.",
            )
        )
        return
    if bt == "object":
        for key in sorted(base):
            child_loc = f"{location}.{key}"
            if key not in cand:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="RESPONSE_FIELD_REMOVED",
                        location=child_loc,
                        detail=f"field '{key}' was removed from payload",
                        remediation="Keep the legacy field alongside any replacement (expand-and-contract).",
                    )
                )
            else:
                _compare_payloads(base[key], cand[key], child_loc, findings, depth + 1)
        for key in sorted(cand):
            if key not in base:
                findings.append(
                    Finding(
                        severity="INFO",
                        code="ADDITIVE_FIELD",
                        location=f"{location}.{key}",
                        detail=f"additive field '{key}' added to payload",
                        remediation="Confirm tolerant readers ignore unknown keys.",
                    )
                )
    elif bt == "array":
        if base and cand:
            b_elem = base[0]
            c_elem = cand[0]
            _compare_payloads(b_elem, c_elem, f"{location}[0]", findings, depth + 1)


def _detect_mode(base_doc: Any, cand_doc: Any) -> str:
    if isinstance(base_doc, dict) and isinstance(cand_doc, dict):
        if "openapi" in base_doc or "paths" in base_doc or "openapi" in cand_doc or "paths" in cand_doc:
            return "openapi"
        if (
            "$schema" in base_doc
            or "$schema" in cand_doc
            or (isinstance(base_doc.get("properties"), dict) and isinstance(cand_doc.get("properties"), dict))
        ):
            return "json-schema"
    return "json-payload"


def _load_json(path: Path) -> Any:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return json.loads(raw.decode("utf-8"))


def _format_text(report: Dict[str, Any]) -> str:
    lines = [
        f"API Contract Check ({report['mode']})",
        f"Baseline:  {report['baseline']}",
        f"Candidate: {report['candidate']}",
        f"Verdict:   {report['verdict']} (dry_run={report['dry_run']})",
        f"Counts:    critical={report['summary']['critical']} info={report['summary']['info']}",
    ]
    if report["findings"]:
        lines.append("")
        for f in report["findings"]:
            lines.append(f"[{f['severity']}] {f['code']} @ {f['location']}: {f['detail']}")
    else:
        lines.append("No contract differences detected.")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check backward compatibility between two JSON API contracts.")
    parser.add_argument("--baseline", required=True, help="Path to baseline JSON contract or payload snapshot.")
    parser.add_argument("--candidate", required=True, help="Path to candidate JSON contract or payload snapshot.")
    parser.add_argument("--dry-run", action="store_true", help="Report findings without returning a failing exit code.")
    parser.add_argument("--format", choices=("json", "text"), default="json", help="Output format (json or text).")
    args = parser.parse_args(argv)

    base_path = Path(args.baseline)
    cand_path = Path(args.candidate)
    if not base_path.is_file() or not cand_path.is_file():
        print("Error: baseline and candidate must both be existing files.", file=sys.stderr)
        return 2

    try:
        base_doc = _load_json(base_path)
        cand_doc = _load_json(cand_path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Error: failed to read/parse JSON contract: {exc}", file=sys.stderr)
        return 2

    mode = _detect_mode(base_doc, cand_doc)
    findings: List[Finding] = []
    if mode == "openapi":
        if not isinstance(base_doc, dict) or not isinstance(cand_doc, dict):
            print("Error: OpenAPI comparison requires JSON object documents.", file=sys.stderr)
            return 2
        _compare_openapi(base_doc, cand_doc, findings)
    elif mode == "json-schema":
        if not isinstance(base_doc, dict) or not isinstance(cand_doc, dict):
            print("Error: JSON Schema comparison requires JSON object documents.", file=sys.stderr)
            return 2
        _compare_schemas(base_doc, cand_doc, base_doc, cand_doc, "$", "schema", findings)
    else:
        _compare_payloads(base_doc, cand_doc, "$", findings)

    critical_count = sum(1 for f in findings if f.severity == "CRITICAL")
    info_count = sum(1 for f in findings if f.severity == "INFO")
    verdict = "BREAKING" if critical_count > 0 else "COMPATIBLE"

    report: Dict[str, Any] = {
        "mode": mode,
        "baseline": str(base_path),
        "candidate": str(cand_path),
        "dry_run": bool(args.dry_run),
        "verdict": verdict,
        "summary": {
            "critical": critical_count,
            "info": info_count,
            "total": len(findings),
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(_format_text(report))

    if args.dry_run:
        return 0
    return 1 if critical_count > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
