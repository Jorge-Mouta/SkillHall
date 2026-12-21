#!/usr/bin/env python3
"""Deterministic, offline, read-only RAG retrieval pipeline auditor.

Python 3.10+ stdlib only. Zero network, zero subprocess, zero dynamic execution.

Inspects JSON/JSONL chunk/index/log files and Python/JS/TS retrieval config files:
  - Missing source_id/doc_id/url citation metadata on indexed chunks (CRITICAL)
  - Missing tenant_id/namespace filter on multi-tenant configs (CRITICAL)
  - overlap >= chunk_size in chunking configs (CRITICAL)
  - Ungrounded answer on zero-hit retrieval log entries (CRITICAL)
  - Oversized chunks (> max_chunk_chars) (MODERATE)
  - Tiny fragment chunks (< min_chunk_chars) (MODERATE)
  - Duplicate chunk content hashes (MODERATE)
  - Missing score/abstention threshold (MODERATE)
  - top_k > 25 (MODERATE)
  - Missing or stale (> 90 days) index timestamp on manifests (MINOR)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments, missing path, or unreadable target
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
}

JSON_EXTENSIONS: Set[str] = {".json", ".jsonl"}
CODE_EXTENSIONS: Set[str] = {".py", ".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx"}

CITATION_KEYS: Tuple[str, ...] = ("source_id", "doc_id", "url", "source_url", "source")
TEXT_KEYS: Tuple[str, ...] = ("text", "content", "chunk_text", "page_content")
SCORE_THRESHOLD_KEYS: Tuple[str, ...] = (
    "min_score",
    "similarity_threshold",
    "score_threshold",
    "abstention_threshold",
    "min_similarity",
)
TIMESTAMP_KEYS: Tuple[str, ...] = ("indexed_at", "updated_at", "last_indexed", "built_at")
TENANT_FILTER_KEYS: Tuple[str, ...] = ("tenant_id", "namespace", "tenant")
ABSTENTION_PATTERN = re.compile(
    r"(?i)\b(cannot answer|can't answer|no relevant|no matching|insufficient context|"
    r"not found in|unable to find|don't have enough|do not have enough|abstain|no sources)\b"
)
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
STALE_DAYS_LIMIT = 90
TOP_K_CEILING = 25


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline deterministic RAG retrieval pipeline auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        help="File or directory containing RAG chunks, manifests, logs, or retrieval configs.",
    )
    parser.add_argument(
        "--max-chunk-chars",
        type=int,
        default=4000,
        help="Maximum allowed chunk length in characters (default: 4000).",
    )
    parser.add_argument(
        "--min-chunk-chars",
        type=int,
        default=120,
        help="Minimum allowed chunk length in characters (default: 120).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL defects (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format: json or text (default: json).",
    )
    return parser.parse_args(argv)


def _has_nonempty_key(mapping: Dict[str, Any], keys: Sequence[str]) -> bool:
    for key in keys:
        val = mapping.get(key)
        if isinstance(val, str) and val.strip():
            return True
        if val is not None and not isinstance(val, (str, bool, list, dict)):
            return True
    return False


def _has_tenant_filter_ref(obj: Any) -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in TENANT_FILTER_KEYS and v not in (None, "", False):
                return True
            if kl in ("filters", "filter", "where", "metadata_filter", "filter_keys", "required_filters"):
                if _has_tenant_filter_ref(v):
                    return True
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, str) and item.lower() in TENANT_FILTER_KEYS:
                return True
            if _has_tenant_filter_ref(item):
                return True
    elif isinstance(obj, str):
        low = obj.lower()
        return any(tok in low for tok in ("tenant_id", "namespace"))
    return False


def _get_chunk_text(record: Dict[str, Any]) -> Optional[str]:
    for key in TEXT_KEYS:
        val = record.get(key)
        if isinstance(val, str):
            return val
    return None


def _has_citation_metadata(record: Dict[str, Any]) -> bool:
    if _has_nonempty_key(record, CITATION_KEYS):
        return True
    meta = record.get("metadata")
    if isinstance(meta, dict) and _has_nonempty_key(meta, CITATION_KEYS):
        return True
    return False


def _normalize_chunk_hash(text: str) -> str:
    normalized = " ".join(text.lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def _parse_iso_timestamp(raw: str) -> Optional[datetime]:
    cleaned = raw.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_multi_tenant_flag(cfg: Dict[str, Any]) -> bool:
    for key in ("multi_tenant", "tenant_isolation", "per_tenant"):
        val = cfg.get(key)
        if val is True:
            return True
        if isinstance(val, str) and val.strip().lower() in ("true", "enabled", "required"):
            return True
    mode = cfg.get("mode") or cfg.get("tenancy")
    if isinstance(mode, str) and "multi" in mode.lower() and "tenant" in mode.lower():
        return True
    tenants = cfg.get("tenants")
    if isinstance(tenants, list) and len(tenants) > 0:
        return True
    return False


def _to_number(val: Any) -> Optional[float]:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    return None


def inspect_chunk_record(
    record: Dict[str, Any],
    rel_path: str,
    label: str,
    min_chunk_chars: int,
    max_chunk_chars: int,
    seen_hashes: Dict[str, str],
    findings: List[Finding],
) -> bool:
    text = _get_chunk_text(record)
    if text is None:
        return False

    chunk_ref = str(record.get("chunk_id") or record.get("id") or label)
    if not _has_citation_metadata(record):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_CITATION_METADATA",
                path=f"{rel_path}:{chunk_ref}",
                message="Indexed chunk lacks source_id, doc_id, or url citation metadata.",
                suggestion="Attach immutable source_id/doc_id/url metadata to every chunk before indexing.",
            )
        )

    stripped_len = len(text.strip())
    raw_len = len(text)
    if raw_len > max_chunk_chars:
        findings.append(
            Finding(
                severity="MODERATE",
                code="OVERSIZED_CHUNK",
                path=f"{rel_path}:{chunk_ref}",
                message=f"Chunk length {raw_len} chars exceeds max_chunk_chars={max_chunk_chars}.",
                suggestion="Split oversized chunks along structural boundaries before embedding.",
            )
        )
    elif stripped_len < min_chunk_chars:
        findings.append(
            Finding(
                severity="MODERATE",
                code="TINY_CHUNK_FRAGMENT",
                path=f"{rel_path}:{chunk_ref}",
                message=f"Chunk length {stripped_len} chars is below min_chunk_chars={min_chunk_chars}.",
                suggestion="Merge tiny fragments with neighboring context or filter boilerplate.",
            )
        )

    if stripped_len > 0:
        digest = _normalize_chunk_hash(text)
        prior = seen_hashes.get(digest)
        if prior is not None:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DUPLICATE_CHUNK_HASH",
                    path=f"{rel_path}:{chunk_ref}",
                    message=f"Normalized chunk hash {digest} duplicates {prior}.",
                    suggestion="Deduplicate identical chunks before embedding to preserve top-k diversity.",
                )
            )
        else:
            seen_hashes[digest] = f"{rel_path}:{chunk_ref}"
    return True


def inspect_config_dict(cfg: Dict[str, Any], rel_path: str, findings: List[Finding], now_utc: datetime) -> None:
    chunk_size = _to_number(cfg.get("chunk_size"))
    overlap = _to_number(cfg.get("chunk_overlap") if "chunk_overlap" in cfg else cfg.get("overlap"))
    if chunk_size is not None and overlap is not None and chunk_size > 0 and overlap >= chunk_size:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="INVALID_CHUNK_OVERLAP",
                path=rel_path,
                message=f"Chunk overlap ({overlap:g}) is greater than or equal to chunk_size ({chunk_size:g}).",
                suggestion="Set chunk overlap strictly below chunk_size (typically 10%-20% of chunk_size).",
            )
        )

    if _is_multi_tenant_flag(cfg) and not _has_tenant_filter_ref(cfg):
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_TENANT_FILTER",
                path=rel_path,
                message="Multi-tenant configuration omits required tenant_id or namespace filter.",
                suggestion="Enforce a server-derived tenant_id or namespace pre-filter on every retrieval query.",
            )
        )

    retrieval_sub = cfg.get("retrieval") if isinstance(cfg.get("retrieval"), dict) else None
    merged_retrieval = dict(cfg)
    if retrieval_sub:
        for k, v in retrieval_sub.items():
            merged_retrieval.setdefault(k, v)

    is_retrieval_cfg = any(
        key in merged_retrieval
        for key in ("top_k", "retriever", "retrieval", "vector_store", "index_name", "embedding_model")
    ) or any(key in merged_retrieval for key in SCORE_THRESHOLD_KEYS)

    if is_retrieval_cfg:
        has_threshold = any(
            _to_number(merged_retrieval.get(key)) is not None for key in SCORE_THRESHOLD_KEYS
        )
        if not has_threshold:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_SCORE_THRESHOLD",
                    path=rel_path,
                    message="Retrieval config omits min_score/similarity_threshold abstention cutoff.",
                    suggestion="Configure a calibrated min_score or similarity_threshold and abstain when zero hits remain.",
                )
            )

        top_k = _to_number(merged_retrieval.get("top_k"))
        if top_k is None and retrieval_sub is not None:
            top_k = _to_number(retrieval_sub.get("k"))
        if top_k is not None and top_k > TOP_K_CEILING:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXCESSIVE_TOP_K",
                    path=rel_path,
                    message=f"Configured top_k={top_k:g} exceeds recommended ceiling of {TOP_K_CEILING}.",
                    suggestion="Reduce top_k to <= 25 or pair with a documented second-stage reranker.",
                )
            )

    is_manifest = any(key in cfg for key in ("index_name", "chunks", "documents", "vector_store")) or any(
        key in cfg for key in TIMESTAMP_KEYS
    )
    if is_manifest:
        ts_raw: Optional[str] = None
        ts_key: Optional[str] = None
        for key in TIMESTAMP_KEYS:
            val = cfg.get(key)
            if isinstance(val, str) and val.strip():
                ts_raw = val
                ts_key = key
                break
        if ts_raw is None:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_INDEX_TIMESTAMP",
                    path=rel_path,
                    message="Index manifest omits indexed_at, updated_at, or last_indexed timestamp.",
                    suggestion="Record an ISO-8601 UTC timestamp on every index build for freshness monitoring.",
                )
            )
        else:
            parsed = _parse_iso_timestamp(ts_raw)
            if parsed is None:
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="INVALID_INDEX_TIMESTAMP",
                        path=rel_path,
                        message=f"Index timestamp {ts_key}={ts_raw!r} is not valid ISO-8601.",
                        suggestion="Write index timestamps in ISO-8601 UTC format.",
                    )
                )
            else:
                age_days = (now_utc - parsed).days
                if age_days > STALE_DAYS_LIMIT:
                    findings.append(
                        Finding(
                            severity="MINOR",
                            code="STALE_INDEX_TIMESTAMP",
                            path=rel_path,
                            message=f"Index timestamp {ts_key}={ts_raw!r} is {age_days} days old (limit: {STALE_DAYS_LIMIT}).",
                            suggestion="Verify scheduled re-indexing jobs and refresh stale index snapshots.",
                        )
                    )


def inspect_retrieval_log_entry(entry: Dict[str, Any], rel_path: str, label: str, findings: List[Finding]) -> None:
    hits_val = None
    for key in ("hits", "retrieved_chunks", "results", "sources"):
        if key in entry and isinstance(entry[key], list):
            hits_val = entry[key]
            break
    answer = entry.get("answer") or entry.get("response")
    if hits_val is not None and len(hits_val) == 0 and isinstance(answer, str) and answer.strip():
        if not ABSTENTION_PATTERN.search(answer):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNGROUNDED_ZERO_HIT_ANSWER",
                    path=f"{rel_path}:{label}",
                    message="Retrieval returned zero hits, but the logged answer did not abstain.",
                    suggestion="Enforce explicit abstention whenever retrieval returns zero qualifying chunks.",
                )
            )


def inspect_json_object(
    data: Any,
    rel_path: str,
    min_chunk_chars: int,
    max_chunk_chars: int,
    seen_hashes: Dict[str, str],
    findings: List[Finding],
    now_utc: datetime,
) -> int:
    chunks_inspected = 0
    if isinstance(data, list):
        for idx, item in enumerate(data):
            if isinstance(item, dict):
                if inspect_chunk_record(
                    item, rel_path, f"item[{idx}]", min_chunk_chars, max_chunk_chars, seen_hashes, findings
                ):
                    chunks_inspected += 1
                inspect_retrieval_log_entry(item, rel_path, f"item[{idx}]", findings)
        return chunks_inspected

    if not isinstance(data, dict):
        return 0

    if inspect_chunk_record(data, rel_path, "record", min_chunk_chars, max_chunk_chars, seen_hashes, findings):
        chunks_inspected += 1
    inspect_retrieval_log_entry(data, rel_path, "entry", findings)

    for list_key in ("chunks", "documents", "records", "items"):
        sub_list = data.get(list_key)
        if isinstance(sub_list, list):
            for idx, item in enumerate(sub_list):
                if isinstance(item, dict) and inspect_chunk_record(
                    item,
                    rel_path,
                    f"{list_key}[{idx}]",
                    min_chunk_chars,
                    max_chunk_chars,
                    seen_hashes,
                    findings,
                ):
                    chunks_inspected += 1

    for log_key in ("logs", "queries", "traces"):
        sub_logs = data.get(log_key)
        if isinstance(sub_logs, list):
            for idx, entry in enumerate(sub_logs):
                if isinstance(entry, dict):
                    inspect_retrieval_log_entry(entry, rel_path, f"{log_key}[{idx}]", findings)

    cfg_keys = (
        "chunk_size",
        "chunk_overlap",
        "overlap",
        "multi_tenant",
        "tenant_isolation",
        "per_tenant",
        "top_k",
        "retrieval",
        "vector_store",
        "index_name",
        "chunks",
        "documents",
        *SCORE_THRESHOLD_KEYS,
        *TIMESTAMP_KEYS,
    )
    if any(k in data for k in cfg_keys):
        inspect_config_dict(data, rel_path, findings, now_utc)
        for nested_key in ("chunking", "splitter", "index"):
            nested = data.get(nested_key)
            if isinstance(nested, dict):
                inspect_config_dict(nested, f"{rel_path}:{nested_key}", findings, now_utc)

    return chunks_inspected


def inspect_code_config(text: str, rel_path: str, findings: List[Finding]) -> None:
    chunk_size_match = re.search(r"""["']?chunk_size["']?\s*[:=]\s*(\d+(?:\.\d+)?)""", text)
    overlap_match = re.search(r"""["']?(?:chunk_overlap|overlap)["']?\s*[:=]\s*(\d+(?:\.\d+)?)""", text)
    if chunk_size_match and overlap_match:
        cs = float(chunk_size_match.group(1))
        ov = float(overlap_match.group(1))
        if cs > 0 and ov >= cs:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_CHUNK_OVERLAP",
                    path=rel_path,
                    message=f"Chunk overlap ({ov:g}) is greater than or equal to chunk_size ({cs:g}).",
                    suggestion="Set chunk overlap strictly below chunk_size (typically 10%-20% of chunk_size).",
                )
            )

    is_multi_tenant = bool(
        re.search(r"""(?i)["']?(?:multi_tenant|tenant_isolation|per_tenant)["']?\s*[:=]\s*(?:true|1|["']enabled["'])""", text)
    )
    has_tenant_filter = bool(re.search(r"""(?i)\b(?:tenant_id|namespace)\b""", text))
    if is_multi_tenant and not has_tenant_filter:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_TENANT_FILTER",
                path=rel_path,
                message="Multi-tenant retrieval code omits tenant_id or namespace filter reference.",
                suggestion="Add a server-derived tenant_id or namespace pre-filter to vector query calls.",
            )
        )

    is_retrieval_code = bool(
        re.search(r"""(?i)\b(?:top_k|similarity_search|retriever|query_vectors|vector_store)\b""", text)
    )
    has_threshold = bool(
        re.search(
            r"""(?i)\b(?:min_score|similarity_threshold|score_threshold|abstention_threshold|min_similarity)\b""",
            text,
        )
    )
    if is_retrieval_code and not has_threshold:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_SCORE_THRESHOLD",
                path=rel_path,
                message="Retrieval config/code omits min_score or similarity_threshold abstention cutoff.",
                suggestion="Define a calibrated similarity threshold and handle zero-hit abstention.",
            )
        )

    for match in re.finditer(r"""["']?top_k["']?\s*[:=]\s*(\d+)""", text):
        top_k_val = int(match.group(1))
        if top_k_val > TOP_K_CEILING:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="EXCESSIVE_TOP_K",
                    path=rel_path,
                    message=f"Configured top_k={top_k_val} exceeds recommended ceiling of {TOP_K_CEILING}.",
                    suggestion="Reduce top_k to <= 25 or pair with a documented second-stage reranker.",
                )
            )


def collect_target_files(target_path: Path) -> List[Path]:
    if target_path.is_file():
        return [target_path]
    files: List[Path] = []
    for item in sorted(target_path.rglob("*")):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.parts):
            continue
        if item.suffix.lower() in JSON_EXTENSIONS or item.suffix.lower() in CODE_EXTENSIONS:
            files.append(item)
    return files


def audit_target(
    target_path: Path,
    min_chunk_chars: int,
    max_chunk_chars: int,
    dry_run: bool,
) -> Dict[str, Any]:
    root = target_path.parent if target_path.is_file() else target_path
    files = collect_target_files(target_path)
    findings: List[Finding] = []
    seen_hashes: Dict[str, str] = {}
    chunks_inspected = 0
    now_utc = datetime.now(timezone.utc)

    for fpath in files:
        rel_path = fpath.relative_to(root).as_posix()
        ext = fpath.suffix.lower()
        try:
            raw = fpath.read_text(encoding="utf-8-sig")
        except OSError as exc:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="UNREADABLE_FILE",
                    path=rel_path,
                    message=f"Failed to read file: {exc}",
                    suggestion="Ensure file permissions and UTF-8 encoding are valid.",
                )
            )
            continue

        if ext == ".json":
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as exc:
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="INVALID_JSON",
                        path=rel_path,
                        message=f"Invalid JSON syntax: {exc}",
                        suggestion="Fix malformed JSON before auditing retrieval integrity.",
                    )
                )
                continue
            chunks_inspected += inspect_json_object(
                parsed, rel_path, min_chunk_chars, max_chunk_chars, seen_hashes, findings, now_utc
            )
        elif ext == ".jsonl":
            for lineno, line in enumerate(raw.splitlines(), start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    entry = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    findings.append(
                        Finding(
                            severity="CRITICAL",
                            code="INVALID_JSONL",
                            path=f"{rel_path}:{lineno}",
                            message=f"Invalid JSONL entry: {exc}",
                            suggestion="Ensure every non-empty JSONL line is valid JSON.",
                        )
                    )
                    continue
                chunks_inspected += inspect_json_object(
                    entry, f"{rel_path}:L{lineno}", min_chunk_chars, max_chunk_chars, seen_hashes, findings, now_utc
                )
        elif ext in CODE_EXTENSIONS:
            inspect_code_config(raw, rel_path, findings)

    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 99), f.code, f.path))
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
    return {
        "status": status,
        "dry_run": dry_run,
        "target": target_path.as_posix(),
        "min_chunk_chars": min_chunk_chars,
        "max_chunk_chars": max_chunk_chars,
        "summary": {
            "files_scanned": len(files),
            "chunks_inspected": chunks_inspected,
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"RAG Retrieval Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files: {summary['files_scanned']} | Chunks: {summary['chunks_inspected']} | "
            f"Bounds: [{report['min_chunk_chars']}, {report['max_chunk_chars']}]"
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
            lines.append(f"{item['severity']} | {item['code']} | {item['path']} | {item['message']}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.min_chunk_chars < 0 or args.max_chunk_chars <= args.min_chunk_chars:
        sys.stderr.write("error: require 0 <= --min-chunk-chars < --max-chunk-chars\n")
        return 2

    target_path = Path(args.target_path).resolve()
    if not target_path.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2

    report = audit_target(
        target_path=target_path,
        min_chunk_chars=args.min_chunk_chars,
        max_chunk_chars=args.max_chunk_chars,
        dry_run=args.dry_run,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
