#!/usr/bin/env python3
"""Deterministic, offline, read-only Home Assistant YAML automation auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.
Always redacts discovered credential values in findings.

Checks:
  - Hardcoded passwords/tokens/API keys/webhooks without !secret (CRITICAL)
  - Broad entity_id: all targets on safety domains: lock, alarm_control_panel, cover (CRITICAL)
  - Self-trigger feedback loops without mode: single and guard condition (CRITICAL)
  - Duplicate automation IDs (CRITICAL)
  - wait_for_trigger missing timeout (MODERATE)
  - Deprecated service: syntax in automation actions (MINOR)
  - Missing alias on automation block (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/unreadable target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

IGNORED_DIRS: Set[str] = {".git", "__pycache__", "node_modules", ".venv", "venv"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
SAFETY_DOMAINS: Set[str] = {"lock", "alarm_control_panel", "cover"}

SECRET_KEY_RE = re.compile(
    r"^(?:password|passwd|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|"
    r"bearer[_-]?token|webhook[_-]?url|webhook|token|secret|authorization)$",
    re.IGNORECASE,
)

WEBHOOK_URL_RE = re.compile(
    r"(?i)https?://(?:hooks\.slack\.com/|discord(?:app)?\.com/api/webhooks/|"
    r"api\.telegram\.org/bot\S+|outlook\.office\.com/webhook/)"
)

BEARER_LITERAL_RE = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}")
ENTITY_ID_RE = re.compile(r"\b([a-z][a-z0-9_]*\.[a-z0-9_]+)\b")
DOMAIN_ACTION_RE = re.compile(r"^([a-z][a-z0-9_]*)\.[a-z0-9_]+$")

TOP_SECTION_KEYS = {"trigger", "triggers", "condition", "conditions", "action", "actions"}


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    line: int
    automation_id: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Home Assistant YAML automation auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target",
        help="Path to a .yaml/.yml file or directory containing Home Assistant YAML files.",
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
    return parser.parse_args(argv)


def collect_yaml_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if any(part in IGNORED_DIRS for part in item.parts):
            continue
        if item.is_file() and item.suffix.lower() in (".yaml", ".yml"):
            files.append(item)
    return files


def strip_yaml_comment(line: str) -> str:
    """Strip inline # comments outside single/double quotes."""
    in_quote: Optional[str] = None
    for idx, ch in enumerate(line):
        if ch in ('"', "'"):
            if in_quote == ch:
                in_quote = None
            elif in_quote is None:
                in_quote = ch
        elif ch == "#" and in_quote is None:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def unquote(val: str) -> str:
    v = val.strip()
    if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
        return v[1:-1].strip()
    return v


def is_safe_secret_value(raw_val: str) -> bool:
    v = raw_val.strip()
    if not v:
        return True
    low = v.lower()
    if low in ("null", "~", "none", "true", "false", "[]", "{}"):
        return True
    if low.startswith("!secret") or low.startswith("!input") or low.startswith("!include"):
        return True
    u = unquote(v)
    if not u:
        return True
    if u.startswith("{{") and u.endswith("}}"):
        return True
    if u.startswith("{%") or "{{" in u:
        return True
    return False


def split_automations(lines: List[str]) -> List[Tuple[int, List[Tuple[int, str]]]]:
    """Extract automation blocks as list of (start_line_no, [(lineno, stripped_comment_line), ...]).

    Handles:
      - Top-level list files (automations.yaml): items starting at min indent with '- '
      - configuration.yaml files with 'automation:' list section
      - Single-automation / blueprint files containing trigger:/triggers: and action:/actions:
    """
    numbered: List[Tuple[int, str]] = []
    for idx, raw in enumerate(lines, start=1):
        cleaned = strip_yaml_comment(raw)
        if cleaned.strip():
            numbered.append((idx, cleaned))

    if not numbered:
        return []

    def split_list_items(block: List[Tuple[int, str]]) -> List[Tuple[int, List[Tuple[int, str]]]]:
        if not block:
            return []
        first_indent = len(block[0][1]) - len(block[0][1].lstrip(" "))
        items: List[Tuple[int, List[Tuple[int, str]]]] = []
        cur_start = 0
        cur_lines: List[Tuple[int, str]] = []
        for lno, text in block:
            indent = len(text) - len(text.lstrip(" "))
            stripped = text.lstrip(" ")
            if indent == first_indent and stripped.startswith("- "):
                if cur_lines:
                    items.append((cur_start, cur_lines))
                cur_start = lno
                cur_lines = [(lno, text)]
            elif cur_lines:
                cur_lines.append((lno, text))
        if cur_lines:
            items.append((cur_start, cur_lines))
        return items

    # Case 1: top-level YAML list
    if numbered[0][1].lstrip(" ").startswith("- "):
        return split_list_items(numbered)

    # Case 2: configuration.yaml containing 'automation:' key
    blocks: List[Tuple[int, List[Tuple[int, str]]]] = []
    for i, (lno, text) in enumerate(numbered):
        indent = len(text) - len(text.lstrip(" "))
        stripped = text.lstrip(" ")
        if indent == 0 and re.match(r"^automation(?:\s+[a-zA-Z0-9_]+)?:\s*$", stripped):
            sub: List[Tuple[int, str]] = []
            for nlno, ntext in numbered[i + 1 :]:
                nindent = len(ntext) - len(ntext.lstrip(" "))
                if nindent == 0:
                    break
                sub.append((nlno, ntext))
            if sub and sub[0][1].lstrip(" ").startswith("- "):
                blocks.extend(split_list_items(sub))
    if blocks:
        return blocks

    # Case 3: single automation or blueprint file
    top_keys = set()
    for _, text in numbered:
        stripped = text.lstrip(" ")
        m = re.match(r"^([a-z_]+):", stripped)
        if m:
            top_keys.add(m.group(1))
    if ({"trigger", "triggers"} & top_keys) and ({"action", "actions"} & top_keys):
        return [(numbered[0][0], numbered)]

    return []


def normalize_auto_lines(block: List[Tuple[int, str]]) -> List[Tuple[int, int, str]]:
    """Return list of (lineno, relative_indent, content) with list dash stripped on first item."""
    if not block:
        return []
    base_indent = len(block[0][1]) - len(block[0][1].lstrip(" "))
    out: List[Tuple[int, int, str]] = []
    for idx, (lno, text) in enumerate(block):
        indent = len(text) - len(text.lstrip(" "))
        stripped = text.lstrip(" ")
        if idx == 0 and stripped.startswith("- "):
            after_dash = stripped[2:]
            dash_offset = len(stripped) - len(after_dash.lstrip(" "))
            out.append((lno, max(0, indent - base_indent) + dash_offset, after_dash.lstrip(" ")))
        else:
            rel = max(0, indent - base_indent)
            out.append((lno, rel, stripped))
    return out


def extract_key_val(content: str) -> Optional[Tuple[str, str]]:
    cleaned = content[2:].lstrip(" ") if content.startswith("- ") else content
    if ":" not in cleaned:
        return None
    k, v = cleaned.split(":", 1)
    key = k.strip()
    if not re.match(r"^[A-Za-z0-9_.\-]+$", key):
        return None
    return key, v.strip()


def scan_file_secrets(lines: List[str], rel_name: str) -> List[Finding]:
    findings: List[Finding] = []
    for lno, raw in enumerate(lines, start=1):
        cleaned = strip_yaml_comment(raw)
        if not cleaned.strip():
            continue
        stripped = cleaned.lstrip(" ")
        kv = extract_key_val(stripped)
        if kv:
            key, val = kv
            if SECRET_KEY_RE.match(key) and not is_safe_secret_value(val):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="HARDCODED_SECRET",
                        file=rel_name,
                        line=lno,
                        automation_id="<file>",
                        message=f"Key '{key}' contains a hardcoded literal value instead of !secret (value redacted).",
                        suggestion="Move the literal to secrets.yaml, reference it with '!secret <name>', and rotate it.",
                    )
                )
                continue
        if "!secret" not in stripped.lower():
            if WEBHOOK_URL_RE.search(stripped):
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="HARDCODED_SECRET",
                        file=rel_name,
                        line=lno,
                        automation_id="<file>",
                        message="Hardcoded webhook URL found without !secret indirection (value redacted).",
                        suggestion="Store the webhook URL under !secret and rotate the exposed webhook.",
                    )
                )
            elif BEARER_LITERAL_RE.search(stripped) and "{{" not in stripped:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="HARDCODED_SECRET",
                        file=rel_name,
                        line=lno,
                        automation_id="<file>",
                        message="Hardcoded Bearer authorization token found without !secret (value redacted).",
                        suggestion="Move the bearer token to !secret and rotate it.",
                    )
                )
    return findings


def entity_targets_from_val(val: str) -> List[str]:
    v = val.strip()
    if not v:
        return []
    if v.startswith("[") and v.endswith("]"):
        parts = [unquote(p) for p in v[1:-1].split(",")]
        return [p for p in parts if p]
    return [unquote(v)]


def audit_automation_block(
    start_lno: int,
    raw_block: List[Tuple[int, str]],
    rel_name: str,
) -> Tuple[Optional[str], int, List[Finding]]:
    findings: List[Finding] = []
    norm = normalize_auto_lines(raw_block)
    if not norm:
        return None, start_lno, findings

    # Locate minimum indent of top-level keys inside the automation object
    key_indents = [ind for _, ind, c in norm if extract_key_val(c) is not None and not c.startswith("- ")]
    top_indent = min(key_indents) if key_indents else 0

    auto_id: Optional[str] = None
    auto_id_line = start_lno
    alias_val: Optional[str] = None
    mode_val: Optional[str] = None
    has_condition = False

    sections: Dict[str, List[Tuple[int, int, str]]] = {
        "trigger": [],
        "condition": [],
        "action": [],
    }
    cur_section: Optional[str] = None

    for lno, ind, content in norm:
        if ind == top_indent and not content.startswith("- "):
            kv = extract_key_val(content)
            if kv:
                key, val = kv
                low = key.lower()
                if low == "id":
                    auto_id = unquote(val) if val else None
                    auto_id_line = lno
                    cur_section = None
                elif low == "alias":
                    alias_val = unquote(val) if val else None
                    cur_section = None
                elif low == "mode":
                    mode_val = unquote(val).lower() if val else None
                    cur_section = None
                elif low in ("trigger", "triggers"):
                    cur_section = "trigger"
                elif low in ("condition", "conditions"):
                    has_condition = True
                    cur_section = "condition"
                    if val in ("[]", ""):
                        if val == "[]":
                            has_condition = False
                elif low in ("action", "actions"):
                    cur_section = "action"
                else:
                    cur_section = None
                continue
        if cur_section is not None:
            sections[cur_section].append((lno, ind, content))

    display_id = auto_id if auto_id else f"<line-{start_lno}>"

    if not alias_val:
        findings.append(
            Finding(
                severity="MINOR",
                code="MISSING_ALIAS",
                file=rel_name,
                line=start_lno,
                automation_id=display_id,
                message="Automation is missing a non-empty 'alias' field.",
                suggestion="Add a descriptive 'alias' for logs, traces, and UI clarity.",
            )
        )

    # Check if condition section actually has entries
    if has_condition and not sections["condition"]:
        has_condition = False

    # Collect trigger entities
    trigger_entities: Set[str] = set()
    in_trigger_entity = False
    trigger_entity_ind = 0
    for _, ind, content in sections["trigger"]:
        if in_trigger_entity:
            if ind > trigger_entity_ind and content.startswith("- "):
                ent = unquote(content[2:].strip())
                if ENTITY_ID_RE.fullmatch(ent):
                    trigger_entities.add(ent)
                continue
            in_trigger_entity = False
        kv = extract_key_val(content)
        if kv and kv[0].lower() == "entity_id":
            if kv[1]:
                for ent in entity_targets_from_val(kv[1]):
                    if ENTITY_ID_RE.fullmatch(ent):
                        trigger_entities.add(ent)
            else:
                in_trigger_entity = True
                trigger_entity_ind = ind

    # Split action section into individual steps
    action_lines = sections["action"]
    steps: List[List[Tuple[int, int, str]]] = []
    if action_lines:
        dash_indents = [ind for _, ind, c in action_lines if c.startswith("- ")]
        step_ind = min(dash_indents) if dash_indents else action_lines[0][1]
        cur_step: List[Tuple[int, int, str]] = []
        for entry in action_lines:
            lno, ind, content = entry
            if ind == step_ind and content.startswith("- "):
                if cur_step:
                    steps.append(cur_step)
                cur_step = [entry]
            elif cur_step:
                cur_step.append(entry)
            else:
                cur_step = [entry]
        if cur_step:
            steps.append(cur_step)

    action_entities: Set[str] = set()
    for step in steps:
        step_start_lno = step[0][0]
        step_domain: Optional[str] = None
        has_wait_for_trigger = False
        has_wait_timeout = False
        step_entities: List[Tuple[int, str]] = []
        in_entity_list = False
        entity_list_ind = 0

        for lno, ind, content in step:
            if in_entity_list:
                if ind > entity_list_ind and content.startswith("- "):
                    ent = unquote(content[2:].strip())
                    step_entities.append((lno, ent))
                    continue
                in_entity_list = False

            kv = extract_key_val(content)
            if not kv:
                continue
            key, val = kv
            low = key.lower()

            if low == "service":
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="DEPRECATED_SERVICE_SYNTAX",
                        file=rel_name,
                        line=lno,
                        automation_id=display_id,
                        message="Deprecated 'service:' key used inside automation action step.",
                        suggestion="Replace legacy 'service:' with modern 'action:' syntax.",
                    )
                )
                m = DOMAIN_ACTION_RE.match(unquote(val))
                if m:
                    step_domain = m.group(1)
            elif low == "action":
                m = DOMAIN_ACTION_RE.match(unquote(val))
                if m:
                    step_domain = m.group(1)
            elif low == "wait_for_trigger":
                has_wait_for_trigger = True
            elif low == "timeout" and has_wait_for_trigger:
                has_wait_timeout = True
            elif low == "entity_id":
                if val:
                    for ent in entity_targets_from_val(val):
                        step_entities.append((lno, ent))
                else:
                    in_entity_list = True
                    entity_list_ind = ind

        if has_wait_for_trigger and not has_wait_timeout:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="WAIT_WITHOUT_TIMEOUT",
                    file=rel_name,
                    line=step_start_lno,
                    automation_id=display_id,
                    message="'wait_for_trigger' step omits a 'timeout' and may hang indefinitely.",
                    suggestion="Add a bounded 'timeout' (and optional 'continue_on_timeout: false').",
                )
            )

        for lno, ent in step_entities:
            ent_low = ent.lower()
            if ent_low == "all" and step_domain in SAFETY_DOMAINS:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="UNSAFE_ALL_TARGET",
                        file=rel_name,
                        line=lno,
                        automation_id=display_id,
                        message=f"Broad 'entity_id: all' target used on safety-sensitive domain '{step_domain}'.",
                        suggestion=f"Replace 'all' with explicit, reviewed '{step_domain}.*' entity IDs.",
                    )
                )
            elif ENTITY_ID_RE.fullmatch(ent_low):
                action_entities.add(ent_low)

    # Self-trigger feedback loop check
    overlap = sorted(trigger_entities & action_entities)
    if overlap:
        is_single_explicit = mode_val == "single"
        if not (is_single_explicit and has_condition):
            reasons = []
            if not is_single_explicit:
                reasons.append(f"mode is '{mode_val or 'unset'}' instead of explicit 'single'")
            if not has_condition:
                reasons.append("missing guard 'condition'")
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SELF_TRIGGER_LOOP",
                    file=rel_name,
                    line=start_lno,
                    automation_id=display_id,
                    message=(
                        f"Self-trigger feedback loop on {', '.join(overlap)}: "
                        + " and ".join(reasons)
                        + "."
                    ),
                    suggestion="Set 'mode: single' and add a guard 'condition' (or trigger on a distinct entity).",
                )
            )

    return auto_id, auto_id_line, findings


def format_text_report(payload: Dict[str, Any]) -> str:
    s = payload["summary"]
    lines = [
        f"VERDICT: {payload['verdict']} (files={s['files']}, automations={s['automations']}, "
        f"critical={s['critical']}, moderate={s['moderate']}, minor={s['minor']})"
    ]
    for f in payload["findings"]:
        lines.append(
            f"[{f['severity']}] {f['code']} | {f['file']}:{f['line']} ({f['automation_id']}) | {f['message']}"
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

    files = collect_yaml_files(target)
    if not files:
        err = {"error": f"No .yaml/.yml files found at: {target}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: No .yaml/.yml files found at: {target}", file=sys.stderr)
        return 2

    base_dir = target if target.is_dir() else target.parent
    total_autos = 0
    all_findings: List[Finding] = []
    seen_ids: Dict[str, str] = {}

    for fpath in files:
        rel = fpath.relative_to(base_dir).as_posix()
        try:
            text = fpath.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            err = {"error": f"Failed to read {rel}: {exc}"}
            if args.format == "json":
                print(json.dumps(err, indent=2))
            else:
                print(f"ERROR: Failed to read {rel}: {exc}", file=sys.stderr)
            return 2

        lines = text.splitlines()
        all_findings.extend(scan_file_secrets(lines, rel))

        blocks = split_automations(lines)
        for start_lno, block in blocks:
            total_autos += 1
            auto_id, auto_id_line, b_findings = audit_automation_block(start_lno, block, rel)
            all_findings.extend(b_findings)
            if auto_id:
                loc = f"{rel}:{auto_id_line}"
                if auto_id in seen_ids:
                    all_findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="DUPLICATE_AUTOMATION_ID",
                            file=rel,
                            line=auto_id_line,
                            automation_id=auto_id,
                            message=f"Duplicate automation id '{auto_id}' (first seen at {seen_ids[auto_id]}).",
                            suggestion="Assign a unique 'id' to each automation block.",
                        )
                    )
                else:
                    seen_ids[auto_id] = loc

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 9), item.file, item.line, item.code))

    critical = sum(1 for f in all_findings if f.severity == "CRITICAL")
    moderate = sum(1 for f in all_findings if f.severity == "MODERATE")
    minor = sum(1 for f in all_findings if f.severity == "MINOR")
    verdict = "SAFE" if not all_findings else ("BLOCKED" if critical > 0 else "NEEDS-FIX")

    payload: Dict[str, Any] = {
        "target": str(target),
        "dry_run": args.dry_run,
        "verdict": verdict,
        "summary": {
            "files": len(files),
            "automations": total_autos,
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
