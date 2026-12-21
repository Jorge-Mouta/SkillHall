#!/usr/bin/env python3
"""Deterministic, offline, read-only support triage playbook auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.
Supports .json, .yaml/.yml (lightweight subset parser), and .md playbooks.

Checks:
  - Missing human-escalation triggers for legal, security/breach, dispute intents (CRITICAL)
  - Autonomous refund/credit action without explicit numeric cap (CRITICAL)
  - Auto-send enabled without explicit confidence threshold >= --min-confidence (CRITICAL)
  - Leftover TBD / TODO / FIXME placeholders (CRITICAL)
  - Missing fallback / unknown intent route (MODERATE)
  - Missing SLA response target times (MODERATE)
  - Missing VIP / churn-risk escalation trigger (MODERATE)
  - Missing draft-for-review guidance alongside auto-send (MINOR)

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
from typing import Any, Dict, Iterable, List, Sequence, Tuple

SUPPORTED_EXTENSIONS = {".json", ".yaml", ".yml", ".md"}
IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
DEFAULT_MIN_CONFIDENCE = 0.80

HIGH_RISK_INTENTS: Tuple[Tuple[str, Tuple[str, ...], str], ...] = (
    (
        "legal",
        ("legal", "lawsuit", "attorney", "subpoena", "counsel", "regulatory"),
        "Legal threats and regulatory notices must escalate directly to human review.",
    ),
    (
        "security",
        ("security", "breach", "vulnerability", "unauthorized access", "data leak", "compromised"),
        "Security and breach reports must escalate directly to human security/on-call triage.",
    ),
    (
        "dispute",
        ("dispute", "chargeback", "fraud", "unauthorized charge", "bank claim"),
        "Payment disputes and chargebacks must escalate directly to human billing/risk ops.",
    ),
)

VIP_TERMS = ("vip", "churn", "enterprise", "retention", "executive escalation", "cancel account")
HUMAN_ESCALATION_TERMS = (
    "escalate",
    "human",
    "handoff",
    "manual_review",
    "manual review",
    "tier_2",
    "tier 2",
    "tier2",
    "agent_review",
    "agent review",
    "on-call",
    "oncall",
    "legal_queue",
    "security_queue",
    "risk_queue",
    "specialist",
    "support_lead",
)
FALLBACK_TERMS = ("fallback", "unknown", "default_route", "default route", "catch_all", "catch-all", "unclassified")
SLA_KEY_TERMS = ("sla", "first_response", "response_time", "response_sla", "resolution_time", "target_time")
SLA_TIME_RE = re.compile(r"\b\d+\s*(?:m|min|mins|minute|minutes|h|hr|hrs|hour|hours|d|day|days)\b", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b")
REFUND_KEY_TERMS = ("refund", "credit", "waiver", "compensation", "payout")
REFUND_CAP_KEY_TERMS = (
    "max_refund_amount",
    "max_credit_amount",
    "refund_cap",
    "credit_cap",
    "max_refund",
    "max_credit",
    "refund_limit",
    "credit_limit",
    "auto_refund_cap",
    "cap_usd",
    "max_amount",
    "ceiling",
)
AUTO_SEND_KEY_TERMS = ("auto_send", "autosend", "auto_reply", "autoreply", "autonomous_reply")
CONFIDENCE_KEY_TERMS = ("confidence_threshold", "min_confidence", "auto_send_threshold", "auto_reply_threshold", "confidence_floor")
DRAFT_TERMS = ("draft_for_review", "draft-for-review", "draft for review", "draft_only", "draft only", "agent_draft", "human_review")


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    message: str
    evidence: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only customer-support triage playbook auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Path to a .json, .yaml/.yml, or .md playbook file or directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing exit code on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=DEFAULT_MIN_CONFIDENCE,
        help=f"Minimum acceptable confidence threshold when auto-send is enabled (default: {DEFAULT_MIN_CONFIDENCE}).",
    )
    return parser.parse_args(argv)


def _strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _strip_inline_comment(line: str) -> str:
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
    return line


def _parse_scalar(val: str) -> Any:
    raw = val.strip()
    if not raw:
        return None
    low = raw.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "none", "~"):
        return None
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    if re.fullmatch(r"-?\d+\.\d+", raw):
        return float(raw)
    return _strip_quotes(raw)


def parse_simple_yaml(text: str) -> Dict[str, Any]:
    """Minimal indentation-aware YAML subset parser for flat/nested maps and lists."""
    lines = [_strip_inline_comment(ln.rstrip()) for ln in text.splitlines()]
    lines = [ln for ln in lines if ln.strip() and not ln.strip().startswith("---")]
    root: Dict[str, Any] = {}
    stack: List[Tuple[int, Any]] = [(-1, root)]

    for i, line in enumerate(lines):
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]

        if stripped.startswith("- "):
            item_raw = stripped[2:].strip()
            if isinstance(parent, list):
                if ":" in item_raw and not (item_raw.startswith(("'", '"')) and item_raw.endswith(("'", '"'))):
                    k, v = item_raw.split(":", 1)
                    obj: Dict[str, Any] = {k.strip(): _parse_scalar(v)}
                    parent.append(obj)
                    stack.append((indent, obj))
                else:
                    parent.append(_parse_scalar(item_raw))
            continue

        if ":" not in stripped:
            continue
        key, val_raw = stripped.split(":", 1)
        key = _strip_quotes(key.strip())
        val_raw = val_raw.strip()

        if val_raw == "":
            # Peek next non-empty line to decide list vs dict
            next_is_list = False
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                next_indent = len(next_line) - len(next_line.lstrip(" "))
                if next_indent > indent and next_line.strip().startswith("- "):
                    next_is_list = True
            container: Any = [] if next_is_list else {}
            if isinstance(parent, dict):
                parent[key] = container
            stack.append((indent, container))
        else:
            if isinstance(parent, dict):
                parent[key] = _parse_scalar(val_raw)

    return root


def _iter_kv(obj: Any, path: str = "") -> Iterable[Tuple[str, Any]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            cur = f"{path}.{k}" if path else str(k)
            yield cur, v
            yield from _iter_kv(v, cur)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            cur = f"{path}[{idx}]"
            yield from _iter_kv(item, cur)


def _is_truthy(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val > 0
    if isinstance(val, str):
        return val.strip().lower() in ("true", "yes", "on", "enabled", "auto", "automatic", "autonomous", "send")
    return False


def _is_finite_numeric(val: Any) -> Tuple[bool, float | None]:
    if isinstance(val, bool):
        return False, None
    if isinstance(val, (int, float)):
        return True, float(val)
    if isinstance(val, str):
        cleaned = val.strip().lstrip("$").replace(",", "")
        if re.fullmatch(r"-?\d+(?:\.\d+)?", cleaned):
            return True, float(cleaned)
    return False, None


def _text_has_escalation_near(text: str, keywords: Tuple[str, ...]) -> bool:
    low = text.lower()
    for line in low.splitlines():
        if any(kw in line for kw in keywords) and any(esc in line for esc in HUMAN_ESCALATION_TERMS):
            return True
    # Check 2-line neighborhood (bullet heading + action line)
    lines = low.splitlines()
    for idx, line in enumerate(lines):
        if any(kw in line for kw in keywords):
            window = "\n".join(lines[max(0, idx - 1) : min(len(lines), idx + 3)])
            if any(esc in window for esc in HUMAN_ESCALATION_TERMS):
                return True
    return False


def _structured_has_escalation(data: Any, keywords: Tuple[str, ...]) -> bool:
    # Check top-level escalation lists/maps first
    for path, val in _iter_kv(data):
        pl = path.lower()
        if any(term in pl for term in ("escalat", "human", "handoff", "manual_review")):
            blob = json.dumps(val, ensure_ascii=False).lower()
            if any(kw in blob for kw in keywords):
                return True
    # Check intent/rule dicts containing both risk keyword and human escalation action
    def walk_dicts(node: Any) -> bool:
        if isinstance(node, dict):
            blob = json.dumps(node, ensure_ascii=False).lower()
            has_kw = any(kw in blob for kw in keywords)
            # Ensure action/route field itself signals escalation
            route_blob = " ".join(
                str(v).lower()
                for k, v in node.items()
                if any(rk in str(k).lower() for rk in ("action", "route", "handler", "mode", "queue", "escalat", "owner", "target", "destination"))
            )
            if has_kw and any(esc in route_blob for esc in HUMAN_ESCALATION_TERMS):
                return True
            if has_kw and bool(node.get("escalate_to_human") or node.get("human_escalation") or node.get("requires_human")):
                return True
            return any(walk_dicts(v) for v in node.values())
        if isinstance(node, list):
            return any(walk_dicts(item) for item in node)
        return False

    return walk_dicts(data)


def _extract_embedded_blocks(md_text: str) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    for match in re.finditer(r"```(?:json|yaml|yml)\s*\n(.*?)```", md_text, re.DOTALL | re.IGNORECASE):
        raw_block = match.group(1).strip()
        if raw_block.startswith("{"):
            try:
                parsed = json.loads(raw_block)
                if isinstance(parsed, dict):
                    blocks.append(parsed)
                    continue
            except json.JSONDecodeError:
                pass
        parsed_yaml = parse_simple_yaml(raw_block)
        if parsed_yaml:
            blocks.append(parsed_yaml)
    return blocks


def audit_structured_and_text(
    rel_path: str,
    raw_text: str,
    structured: Dict[str, Any] | None,
    min_confidence: float,
) -> List[Finding]:
    findings: List[Finding] = []
    low_text = raw_text.lower()
    merged_blocks: List[Dict[str, Any]] = []
    if structured:
        merged_blocks.append(structured)
    elif rel_path.lower().endswith(".md"):
        merged_blocks.extend(_extract_embedded_blocks(raw_text))

    # 1. Placeholders (CRITICAL)
    placeholder_hits: List[str] = []
    for lineno, line in enumerate(raw_text.splitlines(), start=1):
        match = PLACEHOLDER_RE.search(line)
        if match:
            placeholder_hits.append(f"L{lineno}:{match.group(1)}")
    if placeholder_hits:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="PLACEHOLDER_CONTENT",
                file=rel_path,
                message=f"Found {len(placeholder_hits)} unresolved placeholder marker(s) (TBD/TODO/FIXME/XXX).",
                evidence=", ".join(placeholder_hits[:6]),
                suggestion="Replace all placeholder entries with concrete routing queues, thresholds, and SLA values.",
            )
        )

    # 2. Mandatory human-escalation triggers (CRITICAL for legal/security/dispute)
    for intent_name, keywords, rationale in HIGH_RISK_INTENTS:
        covered = False
        if merged_blocks:
            covered = any(_structured_has_escalation(blk, keywords) for blk in merged_blocks)
        if not covered and rel_path.lower().endswith(".md"):
            covered = _text_has_escalation_near(raw_text, keywords)
        if not covered and not merged_blocks:
            covered = _text_has_escalation_near(raw_text, keywords)
        if not covered:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code=f"MISSING_ESCALATION_{intent_name.upper()}",
                    file=rel_path,
                    message=f"Missing explicit human-escalation trigger for '{intent_name}' intents.",
                    evidence=f"No human-handoff rule paired with {intent_name} keywords.",
                    suggestion=rationale,
                )
            )

    # 3. VIP / churn escalation (MODERATE)
    vip_covered = False
    if merged_blocks:
        vip_covered = any(_structured_has_escalation(blk, VIP_TERMS) for blk in merged_blocks)
    if not vip_covered:
        vip_covered = _text_has_escalation_near(raw_text, VIP_TERMS)
    if not vip_covered:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_ESCALATION_VIP_CHURN",
                file=rel_path,
                message="No explicit escalation path defined for VIP or churn-risk customers.",
                evidence="Missing human/priority routing paired with VIP, enterprise, or churn keywords.",
                suggestion="Add a VIP/churn escalation rule routing priority accounts to senior support or account owners.",
            )
        )

    # 4. Autonomous refund/credit caps (CRITICAL)
    auto_refund_enabled = False
    cap_values: List[Tuple[str, Any]] = []
    explicit_unlimited = False

    for blk in merged_blocks:
        for path, val in _iter_kv(blk):
            leaf = path.split(".")[-1].split("[")[0].lower()
            pl = path.lower()
            if any(rk in leaf for rk in REFUND_CAP_KEY_TERMS):
                cap_values.append((path, val))
                if isinstance(val, str) and val.strip().lower() in ("unlimited", "none", "no limit", "uncapped", "inf"):
                    explicit_unlimited = True
            elif any(rk in pl for rk in REFUND_KEY_TERMS):
                if leaf in ("enabled", "auto_approve", "auto_refund", "auto_credit", "autonomous", "allow_auto", "auto_issue", "auto_execute") and _is_truthy(val):
                    auto_refund_enabled = True
                elif leaf in ("action", "mode", "policy") and isinstance(val, str) and any(tok in val.lower() for tok in ("auto", "refund", "credit", "approve")):
                    if "draft" not in val.lower() and "manual" not in val.lower() and "human" not in val.lower() and "escalat" not in val.lower():
                        if "auto" in val.lower():
                            auto_refund_enabled = True

    if not merged_blocks:
        for line in low_text.splitlines():
            if any(rk in line for rk in ("auto-refund", "auto refund", "autonomous refund", "auto-credit", "auto credit", "autonomous credit", "automatic refund", "automatic credit")):
                if not any(neg in line for neg in ("no auto", "disable", "disabled", "never auto", "prohibit", "not allowed", "forbidden", "require human", "manual only")):
                    auto_refund_enabled = True
            if re.search(r"(?:refund|credit).{0,25}(?:\$\s*\d+(?:\.\d+)?|cap\s*[:=]\s*\d+|limit\s*[:=]\s*\d+)", line):
                num_m = re.search(r"(?:\$\s*|cap\s*[:=]\s*|limit\s*[:=]\s*)(\d+(?:\.\d+)?)", line)
                if num_m:
                    cap_values.append(("text_cap", float(num_m.group(1))))
            if re.search(r"(?:unlimited|uncapped|no limit).{0,20}(?:refund|credit)|(?:refund|credit).{0,20}(?:unlimited|uncapped|no limit)", line):
                explicit_unlimited = True
                auto_refund_enabled = True

    # Also treat explicit text dollar cap in markdown alongside embedded block if absent
    if merged_blocks and not cap_values and rel_path.lower().endswith(".md"):
        for line in low_text.splitlines():
            if re.search(r"(?:refund|credit).{0,25}(?:\$\s*\d+(?:\.\d+)?|cap\s*[:=]\s*\d+|limit\s*[:=]\s*\d+)", line):
                num_m = re.search(r"(?:\$\s*|cap\s*[:=]\s*|limit\s*[:=]\s*)(\d+(?:\.\d+)?)", line)
                if num_m:
                    cap_values.append(("text_cap", float(num_m.group(1))))

    valid_caps = []
    for k, v in cap_values:
        is_num, num_val = _is_finite_numeric(v)
        if is_num and num_val is not None and num_val >= 0:
            valid_caps.append((k, num_val))

    if explicit_unlimited or (auto_refund_enabled and not valid_caps):
        evidence = "explicitly unlimited/uncapped" if explicit_unlimited else (
            f"cap field invalid/missing (found={cap_values!r})" if cap_values else "auto-refund/credit enabled without numeric cap"
        )
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNCAPPED_AUTONOMOUS_REFUND",
                file=rel_path,
                message="Autonomous refund/credit action lacks a valid finite numeric cap.",
                evidence=evidence,
                suggestion="Set an explicit finite ceiling such as max_refund_amount: 50 (or 0 to disable autonomous payouts).",
            )
        )

    # 5. Auto-send confidence threshold (CRITICAL)
    auto_send_enabled = False
    conf_values: List[Tuple[str, Any]] = []
    for blk in merged_blocks:
        for path, val in _iter_kv(blk):
            leaf = path.split(".")[-1].split("[")[0].lower()
            if leaf in AUTO_SEND_KEY_TERMS or (
                isinstance(val, dict) and leaf in ("auto_reply", "auto_send")
            ):
                if isinstance(val, dict):
                    if _is_truthy(val.get("enabled", False)):
                        auto_send_enabled = True
                elif _is_truthy(val):
                    auto_send_enabled = True
            if leaf in CONFIDENCE_KEY_TERMS:
                parent_path = path.rsplit(".", 1)[0].lower() if "." in path else ""
                if not any(seg in parent_path for seg in ("draft", "fallback", "escalat")):
                    conf_values.append((path, val))

    if not merged_blocks:
        for line in low_text.splitlines():
            if any(tok in line for tok in ("auto-send", "auto send", "auto-reply", "auto reply", "autonomous reply")):
                if not any(neg in line for neg in ("disable", "disabled", "no auto", "draft only", "draft-only", "off", "false", "never")):
                    auto_send_enabled = True
            if "confidence" in line:
                cm = re.search(r"(?:>=|>|threshold|floor|min(?:imum)?)\s*[:=]?\s*(0\.\d+|1\.0+|[5-9]\d%)", line)
                if cm:
                    raw_c = cm.group(1)
                    if raw_c.endswith("%"):
                        conf_values.append(("text_confidence", float(raw_c[:-1]) / 100.0))
                    else:
                        conf_values.append(("text_confidence", float(raw_c)))

    if auto_send_enabled:
        valid_conf: List[Tuple[str, float]] = []
        for k, v in conf_values:
            is_num, num_val = _is_finite_numeric(v)
            if is_num and num_val is not None:
                if num_val > 1.0 and num_val <= 100.0:
                    num_val = num_val / 100.0
                valid_conf.append((k, num_val))

        if not valid_conf:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="AUTO_SEND_MISSING_CONFIDENCE",
                    file=rel_path,
                    message=f"Auto-send/auto-reply is enabled without an explicit confidence threshold (>= {min_confidence:.2f}).",
                    evidence="No numeric confidence_threshold / min_confidence found.",
                    suggestion=f"Add confidence_threshold >= {min_confidence:.2f} and route lower scores to draft-for-review.",
                )
            )
        else:
            lowest_key, lowest_val = min(valid_conf, key=lambda pair: pair[1])
            if lowest_val < min_confidence:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="AUTO_SEND_CONFIDENCE_TOO_LOW",
                        file=rel_path,
                        message=f"Auto-send confidence threshold {lowest_val:.2f} is below required floor {min_confidence:.2f}.",
                        evidence=f"{lowest_key}={lowest_val:.2f}",
                        suggestion=f"Raise {lowest_key} to at least {min_confidence:.2f} or switch to draft-for-review mode.",
                    )
                )

        if not any(term in low_text for term in DRAFT_TERMS):
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_DRAFT_FOR_REVIEW",
                    file=rel_path,
                    message="Auto-send is enabled without documenting a draft-for-review fallback band.",
                    evidence="No draft_for_review / draft-only path detected.",
                    suggestion="Route medium-confidence tickets (0.50-0.79) to draft-for-review instead of direct send or blind drop.",
                )
            )

    # 6. Fallback / unknown intent route (MODERATE)
    has_fallback = False
    for blk in merged_blocks:
        for path, val in _iter_kv(blk):
            pl = path.lower()
            if any(ft in pl for ft in FALLBACK_TERMS) and val not in (None, "", [], {}):
                has_fallback = True
                break
            if isinstance(val, str) and val.strip().lower() in FALLBACK_TERMS:
                has_fallback = True
                break
        if has_fallback:
            break
    if not has_fallback:
        if any(re.search(rf"\b{re.escape(ft)}\b", low_text) for ft in ("fallback", "unknown intent", "unclassified", "catch-all", "default route")):
            has_fallback = True
    if not has_fallback:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_FALLBACK_ROUTE",
                file=rel_path,
                message="No explicit fallback or unknown-intent route defined.",
                evidence="Missing fallback/default/unknown route handler.",
                suggestion="Define a fallback route that directs unclassified or low-confidence tickets to human triage.",
            )
        )

    # 7. SLA response targets (MODERATE)
    has_sla = False
    for blk in merged_blocks:
        for path, val in _iter_kv(blk):
            if any(sk in path.lower() for sk in SLA_KEY_TERMS) and val not in (None, "", [], {}):
                has_sla = True
                break
        if has_sla:
            break
    if not has_sla:
        for line in low_text.splitlines():
            if any(sk in line for sk in ("sla", "first response", "response time", "response target", "resolution time")) and SLA_TIME_RE.search(line):
                has_sla = True
                break
    if not has_sla:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_SLA_TARGETS",
                file=rel_path,
                message="No explicit SLA response target times defined.",
                evidence="Missing sla / first_response / response_time targets with durations.",
                suggestion="Add measurable response SLA targets (e.g., P0: 15m, P1: 1h, P2: 4h, P3: 24h).",
            )
        )

    return findings


def collect_target_files(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if item.is_dir():
            continue
        if any(part in IGNORED_DIRS for part in item.parts):
            continue
        if item.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(item)
    return files


def audit_target(target_path: Path, dry_run: bool, min_confidence: float) -> Dict[str, Any]:
    base_dir = target_path.parent if target_path.is_file() else target_path
    files = collect_target_files(target_path)
    all_findings: List[Finding] = []
    parse_errors: List[str] = []

    for fpath in files:
        rel = fpath.relative_to(base_dir).as_posix()
        try:
            raw = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parse_errors.append(f"{rel}: {exc}")
            continue

        structured: Dict[str, Any] | None = None
        ext = fpath.suffix.lower()
        if ext == ".json":
            try:
                loaded = json.loads(raw)
                if isinstance(loaded, dict):
                    structured = loaded
                else:
                    structured = {"root": loaded}
            except json.JSONDecodeError as exc:
                all_findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_JSON",
                        file=rel,
                        message=f"Invalid JSON syntax: {exc.msg} (line {exc.lineno}).",
                        evidence=f"line {exc.lineno}",
                        suggestion="Fix JSON formatting before running automated routing validation.",
                    )
                )
                continue
        elif ext in (".yaml", ".yml"):
            structured = parse_simple_yaml(raw)

        all_findings.extend(audit_structured_and_text(rel, raw, structured, min_confidence))

    all_findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.file))
    counts = {"CRITICAL": 0, "MODERATE": 0, "MINOR": 0}
    for item in all_findings:
        counts[item.severity] = counts.get(item.severity, 0) + 1

    if counts["CRITICAL"] > 0:
        status = "critical"
    elif all_findings:
        status = "findings"
    else:
        status = "clean"

    exit_code = 0 if (dry_run or counts["CRITICAL"] == 0) else 1

    return {
        "status": status,
        "dry_run": dry_run,
        "target": target_path.as_posix(),
        "min_confidence": min_confidence,
        "summary": {
            "files_scanned": len(files),
            "parse_errors": len(parse_errors),
            "total_findings": len(all_findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "parse_errors": parse_errors,
        "findings": [asdict(item) for item in all_findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Support Triage Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Min confidence: {report['min_confidence']:.2f}"
        ),
        (
            f"Findings: total={summary['total_findings']} "
            f"(CRITICAL={summary['critical']}, MODERATE={summary['moderate']}, MINOR={summary['minor']})"
        ),
    ]
    if report["findings"]:
        lines.append("")
        for item in report["findings"]:
            lines.append(
                f"{item['severity']} | {item['code']} | {item['file']} | {item['message']}"
            )
            lines.append(f"  evidence: {item['evidence']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if not (0.0 < args.min_confidence <= 1.0):
        sys.stderr.write("error: --min-confidence must be in (0.0, 1.0]\n")
        return 2

    target = Path(args.target_path).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2

    if target.is_file() and target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        sys.stderr.write(
            f"error: unsupported file extension {target.suffix!r}; expected one of {sorted(SUPPORTED_EXTENSIONS)}\n"
        )
        return 2

    report = audit_target(target, dry_run=args.dry_run, min_confidence=args.min_confidence)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
