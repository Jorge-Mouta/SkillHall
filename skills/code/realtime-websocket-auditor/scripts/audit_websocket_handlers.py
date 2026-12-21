#!/usr/bin/env python3
"""Deterministic, offline, read-only WebSocket and SSE handler auditor.

Python 3.10+ stdlib only. Never modifies, creates, or deletes files.

Scans .py, .js, .ts, and .tsx files containing WebSocket or SSE code for:
  - Cleartext ws:// non-localhost URLs (CRITICAL)
  - WebSocket server missing authentication check on upgrade/connect (CRITICAL)
  - WebSocket server missing Origin header validation / CSWSH guard (CRITICAL)
  - Missing maxPayload / max_size message cap (MODERATE)
  - Missing ping/pong heartbeat cleanup (MODERATE)
  - Client onclose calling immediate new WebSocket(...) without backoff (CRITICAL)
  - Missing close/disconnect listener cleanup for connection registries (MODERATE)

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
from typing import Dict, List, Sequence, Set, Tuple

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
}

SUPPORTED_EXTENSIONS: Set[str] = {".py", ".js", ".ts", ".tsx"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
MAX_FILE_BYTES = 1_048_576

WS_SSE_INDICATOR_RE = re.compile(
    r"(?i)\b(WebSocketServer|WebSocket|websockets|socket\.io|EventSource|"
    r"EventSourceResponse|text/event-stream|ws://|wss://|on_websocket|websocket_route)\b"
)

WS_SERVER_RE = re.compile(
    r"(?:new\s+WebSocketServer\s*\(|new\s+WebSocket\.Server\s*\(|"
    r"websockets\.serve\s*\(|@app\.websocket\s*\(|@router\.websocket\s*\(|"
    r"\.on\(\s*['\"]upgrade['\"]|class\s+\w*WebSocket\w*\s*\()"
)

WS_CLIENT_RE = re.compile(
    r"(?:new\s+WebSocket\s*\(|websockets\.connect\s*\(|new\s+EventSource\s*\()"
)

SSE_SERVER_RE = re.compile(
    r"(?:EventSourceResponse|text/event-stream|StreamingResponse)"
)

CLEARTEXT_WS_RE = re.compile(r"ws://([A-Za-z0-9.\-:\[\]]+)")
LOCALHOST_HOST_RE = re.compile(
    r"^(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|::1)(?::\d+)?$"
)

AUTH_CHECK_RE = re.compile(
    r"(?i)\b(verify_?token|verify_?jwt|authenticate|is_?authenticated|get_current_user|"
    r"authorization|bearer|session|cookie|ticket|check_?auth|require_?auth|"
    r"verifyClient|jwt\.decode|jwt\.verify|Depends\s*\(|close\(\s*code\s*=\s*4401|"
    r"close\(\s*4401|close\(\s*1008|401\s*Unauthorized|403\s*Forbidden)\b"
)

ORIGIN_CHECK_RE = re.compile(
    r"(?i)\b(origin|allowed_origins|ALLOWED_ORIGINS|origin_allowlist|"
    r"validate_origin|check_origin|verify_origin|verifyClient)\b"
)

MAX_PAYLOAD_RE = re.compile(
    r"(?i)\b(maxPayload|max_size|max_message_size|maxHttpBufferSize|MAX_PAYLOAD|MAX_MESSAGE_SIZE)\b"
)

HEARTBEAT_RE = re.compile(
    r"(?i)\b(ping|pong|heartbeat|keepalive|keep_alive|isAlive|ping_interval|ping_timeout)\b"
)

REGISTRY_RE = re.compile(
    r"(?i)\b(clients|connections|sockets|active_connections|subscribers|rooms)\b"
    r".{0,40}(?:\.add\s*\(|\.set\s*\(|\.append\s*\(|\[.+\]\s*=)"
)

DISCONNECT_CLEANUP_RE = re.compile(
    r"(?is)(?:on\s*\(\s*['\"](?:close|disconnect|error)['\"]|"
    r"\.onclose\b|addEventListener\s*\(\s*['\"]close['\"]|"
    r"except\s+WebSocketDisconnect|is_disconnected|finally\s*:)"
    r".{0,260}"
    r"(?:\.delete\s*\(|\.remove\s*\(|\.discard\s*\(|\.pop\s*\(|\bdel\s+|"
    r"clearInterval|clearTimeout|cancel\s*\(|close\s*\()"
)

CLOSE_EVENT_RE = re.compile(
    r"(?i)(?:on\s*\(\s*['\"](?:close|disconnect)['\"]|\.onclose\b|"
    r"addEventListener\s*\(\s*['\"]close['\"]|WebSocketDisconnect|is_disconnected)"
)

TIGHT_ONCLOSE_RE = re.compile(
    r"(?s)(?:\.onclose\s*=\s*(?:function\s*\([^)]*\)|\([^)]*\)\s*=>|\w+\s*=>)\s*\{|"
    r"\.addEventListener\(\s*['\"]close['\"]\s*,\s*(?:function\s*\([^)]*\)|\([^)]*\)\s*=>)\s*\{|"
    r"\.on\(\s*['\"]close['\"]\s*,\s*(?:function\s*\([^)]*\)|\([^)]*\)\s*=>)\s*\{)"
    r"([^}]{0,400})"
)

NEW_WS_RE = re.compile(r"\bnew\s+WebSocket\s*\(")
BACKOFF_DELAY_RE = re.compile(
    r"(?i)\b(setTimeout|backoff|Math\.pow|jitter|delay|retryDelay|reconnectDelay|sleep)\b"
)


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    line: int
    message: str
    suggestion: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only WebSocket and SSE handler auditor (Python 3.10+ stdlib)."
    )
    parser.add_argument(
        "target_path",
        nargs="?",
        default=".",
        help="Target file or directory to audit (default: current directory).",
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
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated extra directory names to skip alongside defaults.",
    )
    return parser.parse_args(argv)


def iter_source_files(target: Path, ignored_dirs: Set[str]) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    files: List[Path] = []
    for root_str, dirnames, filenames in os.walk(target, topdown=True):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        root_path = Path(root_str)
        for fname in sorted(filenames):
            fpath = root_path / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                files.append(fpath)
    return files


def line_number_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def rel_display(fpath: Path, base: Path) -> str:
    if base.is_file():
        return fpath.name
    try:
        return fpath.relative_to(base).as_posix()
    except ValueError:
        return fpath.as_posix()


def strip_comments_light(text: str) -> str:
    """Remove simple single-line comments while preserving line numbers."""
    out_lines: List[str] = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") or stripped.startswith("//"):
            out_lines.append("")
        else:
            out_lines.append(line)
    return "\n".join(out_lines)


def scan_file(fpath: Path, base: Path) -> Tuple[bool, List[Finding]]:
    try:
        size = fpath.stat().st_size
        if size == 0 or size > MAX_FILE_BYTES:
            return False, []
        text = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False, []

    if not WS_SSE_INDICATOR_RE.search(text):
        return False, []

    rel = rel_display(fpath, base)
    code_text = strip_comments_light(text)
    findings: List[Finding] = []

    for match in CLEARTEXT_WS_RE.finditer(code_text):
        host = match.group(1)
        if not LOCALHOST_HOST_RE.match(host):
            ln = line_number_at(code_text, match.start())
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="CLEARTEXT_WS_URL",
                    path=rel,
                    line=ln,
                    message=f"Cleartext WebSocket URL 'ws://{host}' exposes traffic without TLS.",
                    suggestion="Switch non-localhost endpoints to 'wss://' and enforce TLS termination.",
                )
            )

    server_match = WS_SERVER_RE.search(code_text)
    is_ws_server = server_match is not None
    is_sse_server = SSE_SERVER_RE.search(code_text) is not None
    is_client = WS_CLIENT_RE.search(code_text) is not None

    if is_ws_server:
        server_line = line_number_at(code_text, server_match.start())
        if not AUTH_CHECK_RE.search(code_text):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_WS_AUTH",
                    path=rel,
                    line=server_line,
                    message="WebSocket server handler shows no authentication or credential check on upgrade/connect.",
                    suggestion="Verify session cookie, signed ticket, or JWT before accepting or registering the socket.",
                )
            )
        if not ORIGIN_CHECK_RE.search(code_text):
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="MISSING_ORIGIN_CHECK",
                    path=rel,
                    line=server_line,
                    message="WebSocket server handler shows no Origin header validation (CSWSH risk).",
                    suggestion="Validate the Origin header against an exact allowlist during the upgrade handshake.",
                )
            )
        if not MAX_PAYLOAD_RE.search(code_text):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_MAX_PAYLOAD",
                    path=rel,
                    line=server_line,
                    message="WebSocket server lacks an explicit maxPayload / max_size message cap.",
                    suggestion="Configure maxPayload (Node ws) or max_size (Python websockets) to prevent memory exhaustion.",
                )
            )
        if not HEARTBEAT_RE.search(code_text):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_HEARTBEAT",
                    path=rel,
                    line=server_line,
                    message="WebSocket server lacks ping/pong heartbeat or keep-alive termination logic.",
                    suggestion="Send periodic ping frames, terminate unresponsive sockets, and clear timers on close.",
                )
            )

    if is_client or "onclose" in code_text or "close" in code_text:
        for match in TIGHT_ONCLOSE_RE.finditer(code_text):
            body = match.group(1)
            if NEW_WS_RE.search(body) and not BACKOFF_DELAY_RE.search(body):
                ln = line_number_at(code_text, match.start())
                findings.append(
                    Finding(
                        severity="CRITICAL",
                        code="TIGHT_RECONNECT_LOOP",
                        path=rel,
                        line=ln,
                        message="Client close handler immediately invokes new WebSocket(...) without backoff delay.",
                        suggestion="Use capped exponential backoff with random jitter and a retry limit before reconnecting.",
                    )
                )

    has_registry = REGISTRY_RE.search(code_text) is not None
    if (is_ws_server and has_registry) or (is_sse_server and not CLOSE_EVENT_RE.search(code_text)):
        anchor = server_match.start() if server_match else 0
        if has_registry and not DISCONNECT_CLEANUP_RE.search(code_text):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_DISCONNECT_CLEANUP",
                    path=rel,
                    line=line_number_at(code_text, anchor),
                    message="Connection registry inserts sockets without matching cleanup in a close/disconnect handler.",
                    suggestion="Delete socket entries and clear timers inside close/disconnect/finally handlers.",
                )
            )
        elif is_sse_server and not CLOSE_EVENT_RE.search(code_text):
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_DISCONNECT_CLEANUP",
                    path=rel,
                    line=line_number_at(code_text, 0),
                    message="SSE endpoint shows no client close/disconnect handler to cancel upstream streams.",
                    suggestion="Listen for client disconnect (close / is_disconnected) and tear down stream producers.",
                )
            )

    return True, findings


def audit_target(target: Path, ignored_dirs: Set[str], dry_run: bool) -> Dict[str, object]:
    source_files = iter_source_files(target, ignored_dirs)
    all_findings: List[Finding] = []
    relevant_files = 0

    for fpath in source_files:
        is_relevant, file_findings = scan_file(fpath, target)
        if is_relevant:
            relevant_files += 1
        all_findings.extend(file_findings)

    all_findings.sort(
        key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.path, item.line, item.code)
    )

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
        "target": target.as_posix(),
        "ignored_dirs": sorted(ignored_dirs),
        "summary": {
            "files_scanned": len(source_files),
            "realtime_files": relevant_files,
            "total_findings": len(all_findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in all_findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Realtime WebSocket & SSE Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Files scanned: {summary['files_scanned']} | Realtime files: {summary['realtime_files']}"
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
                f"{item['severity']} | {item['code']} | {item['path']}:{item['line']} | {item['message']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target_path).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target_path}\n")
        return 2

    extra_ignores = {part.strip() for part in args.ignore.split(",") if part.strip()}
    ignored_dirs = set(DEFAULT_IGNORED_DIRS) | extra_ignores
    report = audit_target(target=target, ignored_dirs=ignored_dirs, dry_run=args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))

    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
