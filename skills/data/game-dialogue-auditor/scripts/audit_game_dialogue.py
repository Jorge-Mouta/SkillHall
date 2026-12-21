#!/usr/bin/env python3
"""Deterministic, offline, read-only game dialogue and quest graph auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Checks:
  - Duplicate node IDs in node lists or dict-keyed mappings (CRITICAL)
  - Dangling next/target/goto transitions to unknown node IDs (CRITICAL)
  - Unintentional soft-lock dead-end nodes without terminal flag or edges (CRITICAL)
  - Placeholder dialogue lines (TBD, TODO, FIXME, Lorem, [PLACEHOLDER]) (CRITICAL)
  - Unreachable orphan nodes disconnected from entry/start node (MODERATE)
  - Undefined quest state flags referenced in conditions (MODERATE)
  - Missing speaker or dialogue text/key fields (MODERATE)
  - Inconsistent missing localization keys when graph uses loc keys (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, or unparseable JSON target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

IGNORED_DIRS: Set[str] = {".git", "__pycache__", "node_modules", ".venv", "venv"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}

ENTRY_KEYS = ("start", "entry", "root", "start_node", "entry_node")
CONTAINER_KEYS = ("nodes", "dialogue", "states")
DIRECT_EDGE_KEYS = ("next", "target", "goto", "on_success", "on_fail", "true_next", "false_next")
BRANCH_LIST_KEYS = ("choices", "options", "branches", "transitions")
TERMINAL_TYPES = {"end", "exit", "terminal", "finish"}
CONTROL_TYPES = {"branch", "jump", "redirect", "condition", "event", "end", "exit", "terminal", "finish"}
TEXT_KEYS = ("text", "line", "body")
LOC_KEYS = ("loc_key", "string_id", "text_key")
SET_FLAG_KEYS = ("set_flag", "sets_flag")
READ_FLAG_KEYS = ("requires_flag", "require_flag", "condition_flag", "if_flag")

PLACEHOLDER_RE = re.compile(
    r"(?i)(?:\[\s*placeholder\s*\]|\bplaceholder\b|\btbd\b|\btodo\b|\bfixme\b|\blorem(?:\s+ipsum)?\b)"
)


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    node_id: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only game dialogue and quest graph auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to a dialogue .json file or directory containing .json dialogue files.",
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
        help="Output format: json or text (default: json).",
    )
    parser.add_argument(
        "--entry",
        default="",
        help="Optional explicit entry/start node ID override.",
    )
    parser.add_argument(
        "--flags",
        default="",
        help="Comma-separated quest flags declared externally outside the audited file.",
    )
    return parser.parse_args(argv)


def collect_json_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*.json")):
        if any(part in IGNORED_DIRS for part in item.parts):
            continue
        if item.is_file():
            files.append(item)
    return files


def load_json_tracking_dups(path: Path) -> Tuple[Any, List[Tuple[str, str]]]:
    """Parse JSON and capture duplicate object keys inside any nodes/dialogue/states dict."""
    raw = path.read_text(encoding="utf-8-sig")
    dup_node_keys: List[Tuple[str, str]] = []

    def pairs_hook(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        seen: Set[str] = set()
        for k, v in pairs:
            if k in seen and isinstance(v, dict):
                dup_node_keys.append((k, "duplicate key in JSON object"))
            seen.add(k)
            obj[k] = v
        return obj

    data = json.loads(raw, object_pairs_hook=pairs_hook)
    return data, dup_node_keys


def extract_flag_names(value: Any) -> List[str]:
    result: List[str] = []
    if isinstance(value, str) and value.strip():
        result.append(value.strip())
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                result.append(item.strip())
            elif isinstance(item, dict):
                for fk in ("flag", "set_flag", "name"):
                    fv = item.get(fk)
                    if isinstance(fv, str) and fv.strip():
                        result.append(fv.strip())
    elif isinstance(value, dict):
        for fk in ("flag", "set_flag", "name"):
            fv = value.get(fk)
            if isinstance(fv, str) and fv.strip():
                result.append(fv.strip())
    return result


def extract_edges(node: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return list of (target_node_id, edge_source)."""
    edges: List[Tuple[str, str]] = []
    for key in DIRECT_EDGE_KEYS:
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            edges.append((val.strip(), key))
        elif isinstance(val, list):
            for entry in val:
                if isinstance(entry, str) and entry.strip():
                    edges.append((entry.strip(), key))

    for list_key in BRANCH_LIST_KEYS:
        items = node.get(list_key)
        if not isinstance(items, list):
            continue
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            for key in ("next", "target", "goto"):
                val = item.get(key)
                if isinstance(val, str) and val.strip():
                    edges.append((val.strip(), f"{list_key}[{idx}].{key}"))
    return edges


def is_terminal_node(node: Dict[str, Any]) -> bool:
    if node.get("end") is True or node.get("terminal") is True or node.get("is_end") is True:
        return True
    ntype = str(node.get("type", "")).strip().lower()
    return ntype in TERMINAL_TYPES


def get_node_text(node: Dict[str, Any]) -> Optional[str]:
    for key in TEXT_KEYS:
        val = node.get(key)
        if isinstance(val, str):
            return val
    return None


def has_loc_key(node: Dict[str, Any]) -> bool:
    for key in LOC_KEYS:
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            return True
    return False


def audit_graph_file(
    path: Path,
    rel_name: str,
    entry_override: str,
    external_flags: Set[str],
) -> Tuple[int, List[Finding]]:
    findings: List[Finding] = []
    data, dup_obj_keys = load_json_tracking_dups(path)

    nodes_list: List[Tuple[str, Dict[str, Any]]] = []
    declared_entry = entry_override.strip()
    declared_flags: Set[str] = set(external_flags)

    if isinstance(data, dict):
        if not declared_entry:
            for ek in ENTRY_KEYS:
                val = data.get(ek)
                if isinstance(val, str) and val.strip():
                    declared_entry = val.strip()
                    break

        for fk in ("flags", "defined_flags", "quest_flags"):
            declared_flags.update(extract_flag_names(data.get(fk)))

        container: Any = None
        for ck in CONTAINER_KEYS:
            if ck in data:
                container = data[ck]
                break

        if isinstance(container, list):
            for idx, item in enumerate(container):
                if not isinstance(item, dict):
                    continue
                nid = str(item.get("id", "")).strip() or f"<missing-id-{idx}>"
                nodes_list.append((nid, item))
        elif isinstance(container, dict):
            for nid, item in container.items():
                if isinstance(item, dict):
                    nodes_list.append((str(nid).strip(), item))
        else:
            return 0, findings
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            nid = str(item.get("id", "")).strip() or f"<missing-id-{idx}>"
            nodes_list.append((nid, item))
    else:
        return 0, findings

    if not nodes_list and not dup_obj_keys:
        return 0, findings

    for dup_id, _ in dup_obj_keys:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="DUPLICATE_NODE_ID",
                file=rel_name,
                node_id=dup_id,
                message=f"Duplicate node ID '{dup_id}' found inside JSON object mapping.",
                suggestion="Give each node a unique ID and confirm which branch definition is canonical.",
            )
        )

    nodes_by_id: Dict[str, Dict[str, Any]] = {}
    seen_ids: Set[str] = set()
    reported_dups: Set[str] = {d for d, _ in dup_obj_keys}
    for nid, node in nodes_list:
        if nid in seen_ids and nid not in reported_dups:
            reported_dups.add(nid)
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DUPLICATE_NODE_ID",
                    file=rel_name,
                    node_id=nid,
                    message=f"Duplicate node ID '{nid}' appears multiple times in graph.",
                    suggestion="Rename the duplicate node ID and update intended inbound transitions.",
                )
            )
        seen_ids.add(nid)
        nodes_by_id.setdefault(nid, node)

    valid_ids = set(nodes_by_id.keys())
    set_flags: Set[str] = set()
    flag_reads: List[Tuple[str, str]] = []
    adjacency: Dict[str, List[str]] = {nid: [] for nid in valid_ids}

    uses_loc_keys = any(has_loc_key(node) for _, node in nodes_list)

    for nid, node in nodes_list:
        # Collect set flags
        for sk in SET_FLAG_KEYS:
            set_flags.update(extract_flag_names(node.get(sk)))
        set_flags.update(extract_flag_names(node.get("set_flags")))
        if isinstance(node.get("effects"), list):
            for eff in node["effects"]:
                if isinstance(eff, dict):
                    set_flags.update(extract_flag_names(eff.get("set_flag")))
                    set_flags.update(extract_flag_names(eff.get("flag")))

        # Collect read flags
        for rk in READ_FLAG_KEYS:
            for fl in extract_flag_names(node.get(rk)):
                flag_reads.append((nid, fl))
        if isinstance(node.get("conditions"), list):
            for cond in node["conditions"]:
                for fl in extract_flag_names(cond):
                    flag_reads.append((nid, fl))

        edges = extract_edges(node)
        valid_outgoing = 0
        for target_id, source in edges:
            if target_id not in valid_ids:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="DANGLING_TRANSITION",
                        file=rel_name,
                        node_id=nid,
                        message=f"Transition '{source}' points to non-existent node ID '{target_id}'.",
                        suggestion=f"Update '{source}' to a valid node ID or add node '{target_id}'.",
                    )
                )
            else:
                valid_outgoing += 1
                adjacency.setdefault(nid, []).append(target_id)

        # Also inspect choice-level flags and placeholder labels
        for list_key in BRANCH_LIST_KEYS:
            items = node.get(list_key)
            if not isinstance(items, list):
                continue
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                for sk in SET_FLAG_KEYS:
                    set_flags.update(extract_flag_names(item.get(sk)))
                set_flags.update(extract_flag_names(item.get("set_flags")))
                for rk in READ_FLAG_KEYS:
                    for fl in extract_flag_names(item.get(rk)):
                        flag_reads.append((f"{nid}.{list_key}[{idx}]", fl))
                for txt_key in ("label", "text", "line"):
                    lval = item.get(txt_key)
                    if isinstance(lval, str) and PLACEHOLDER_RE.search(lval):
                        findings.append(
                            Finding(
                                severity="CRITICAL",
                                code="PLACEHOLDER_TEXT",
                                file=rel_name,
                                node_id=nid,
                                message=f"Choice '{list_key}[{idx}].{txt_key}' contains placeholder text: {lval.strip()!r}.",
                                suggestion="Replace placeholder choice text with approved narrative copy.",
                            )
                        )

        # Soft-lock dead end check
        if not is_terminal_node(node) and len(edges) == 0:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SOFT_LOCK_DEAD_END",
                    file=rel_name,
                    node_id=nid,
                    message=f"Node '{nid}' is non-terminal and has zero outgoing transitions or choices.",
                    suggestion="Mark node with 'end': true if intentional, or add a valid 'next'/'choices' link.",
                )
            )

        # Text / speaker / localization checks
        node_type = str(node.get("type", "")).strip().lower()
        is_control = node_type in CONTROL_TYPES
        text_val = get_node_text(node)
        loc_present = has_loc_key(node)
        speaker_val = node.get("speaker")
        speaker_missing = not isinstance(speaker_val, str) or not speaker_val.strip()
        text_missing = (text_val is None or not text_val.strip()) and not loc_present

        if text_val is not None and PLACEHOLDER_RE.search(text_val):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="PLACEHOLDER_TEXT",
                    file=rel_name,
                    node_id=nid,
                    message=f"Dialogue line contains placeholder marker: {text_val.strip()!r}.",
                    suggestion="Replace placeholder line with approved writer dialogue before release.",
                )
            )

        if not is_control and (speaker_missing or text_missing):
            missing_parts = []
            if speaker_missing:
                missing_parts.append("speaker")
            if text_missing:
                missing_parts.append("text/loc_key")
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_SPEAKER_OR_TEXT",
                    file=rel_name,
                    node_id=nid,
                    message=f"Dialogue node '{nid}' is missing required field(s): {', '.join(missing_parts)}.",
                    suggestion="Populate missing speaker/text fields or set an explicit control node 'type'.",
                )
            )

        if uses_loc_keys and not is_control and not loc_present:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_LOC_KEY",
                    file=rel_name,
                    node_id=nid,
                    message=f"Node '{nid}' omits localization key while other nodes in this graph use loc keys.",
                    suggestion="Add a matching 'loc_key'/'string_id' entry before localization freeze.",
                )
            )

    # Undefined quest flags
    known_flags = declared_flags | set_flags
    seen_flag_issues: Set[Tuple[str, str]] = set()
    for src, fl in flag_reads:
        if fl not in known_flags and (src, fl) not in seen_flag_issues:
            seen_flag_issues.add((src, fl))
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNDEFINED_QUEST_FLAG",
                    file=rel_name,
                    node_id=src,
                    message=f"Condition references undefined quest flag '{fl}'.",
                    suggestion="Declare the flag in top-level 'flags', set it on a node, or pass via --flags.",
                )
            )

    # Reachability BFS
    entry_id = declared_entry if declared_entry else nodes_list[0][0]
    if entry_id not in valid_ids:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="DANGLING_TRANSITION",
                file=rel_name,
                node_id="<entry>",
                message=f"Declared entry node '{entry_id}' does not exist in graph.",
                suggestion="Update 'start'/'entry' (or --entry) to match an existing node ID.",
            )
        )
    else:
        visited: Set[str] = set()
        queue: deque[str] = deque([entry_id])
        while queue:
            cur = queue.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            for nxt in adjacency.get(cur, []):
                if nxt not in visited:
                    queue.append(nxt)

        for nid in sorted(valid_ids - visited):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="UNREACHABLE_ORPHAN",
                    file=rel_name,
                    node_id=nid,
                    message=f"Node '{nid}' is unreachable from entry node '{entry_id}'.",
                    suggestion="Connect this node from an active branch or confirm external trigger before removal.",
                )
            )

    return len(nodes_list), findings


def format_text_report(payload: Dict[str, Any]) -> str:
    summary = payload["summary"]
    lines = [
        f"VERDICT: {payload['verdict']} (files={summary['files']}, nodes={summary['nodes']}, "
        f"critical={summary['critical']}, moderate={summary['moderate']}, minor={summary['minor']})"
    ]
    for f in payload["findings"]:
        lines.append(
            f"[{f['severity']}] {f['code']} | {f['file']}::{f['node_id']} | {f['message']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.exists():
        err = {"error": f"Target path not found: {target}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: Target path not found: {target}", file=sys.stderr)
        return 2

    files = collect_json_files(target)
    if not files:
        err = {"error": f"No .json dialogue files found at: {target}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: No .json dialogue files found at: {target}", file=sys.stderr)
        return 2

    external_flags = {f.strip() for f in args.flags.split(",") if f.strip()}
    base_dir = target if target.is_dir() else target.parent

    total_nodes = 0
    all_findings: List[Finding] = []
    for fpath in files:
        rel = fpath.relative_to(base_dir).as_posix()
        try:
            n_count, file_findings = audit_graph_file(fpath, rel, args.entry, external_flags)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            err = {"error": f"Failed to parse {rel}: {exc}"}
            if args.format == "json":
                print(json.dumps(err, indent=2))
            else:
                print(f"ERROR: Failed to parse {rel}: {exc}", file=sys.stderr)
            return 2
        total_nodes += n_count
        all_findings.extend(file_findings)

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 9), item.file, item.node_id, item.code))

    critical = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")
    verdict = "CLEAN" if not all_findings else ("BLOCKED" if critical > 0 else "NEEDS-FIX")

    payload: Dict[str, Any] = {
        "target": str(target),
        "dry_run": args.dry_run,
        "verdict": verdict,
        "summary": {
            "files": len(files),
            "nodes": total_nodes,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in all_findings],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(format_text_report(payload))

    if args.dry_run:
        return 0
    return 1 if critical > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
