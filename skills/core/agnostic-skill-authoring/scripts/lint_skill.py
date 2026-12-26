#!/usr/bin/env python3
"""Deterministic static linter for agentskills.io/v1 portable skill packages (v2.3).

Zero external dependencies (Python 3.10+ stdlib only).
Zero filename exemptions: every file in SKILL.md, references/, and scripts/ is audited.

Enforces:
  - Gate 1: Portable frontmatter, UTF-8 no-BOM, Canonical Naming Methodology
            (2-5 word kebab-case slugs, no numeric/filler/vendor tokens, exact dir match,
            approved domain from spec/domains.json, companion file naming, global uniqueness)
  - Gate 2: Description bounds + train/validation trigger-suite.json validation
  - Gate 3: Progressive disclosure size & depth limits + TOC check
  - Gate 4: STOP/ESCALATE, Output Contract, Degraded-Mode Fallbacks
  - Gate 5: Full markdown & AST Python security checks (zero filename exemptions)
  - Gate 6: Doc-script/ref/fixture alignment + eval-suite.json oracle/leakage/prefix checks

Exit codes:
  0 = PASS (zero blockers)
  1 = FAIL (one or more blockers found)
  2 = Usage or I/O error
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

PORTABLE_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
}

VENDOR_ONLY_FRONTMATTER_KEYS = {
    "allowed-tools",
    "allowed_tools",
    "model",
    "context",
    "agent",
    "hooks",
    "user-invocable",
    "disable-model-invocation",
    "alwaysApply",
    "globs",
}

DEFAULT_DOMAINS = {
    "core",
    "writing",
    "code",
    "ops",
    "research",
    "data",
    "security",
    "design",
}

DEFAULT_VENDOR_TOKENS = {
    "claude",
    "gpt",
    "chatgpt",
    "openai",
    "anthropic",
    "gemini",
    "deepseek",
    "qwen",
    "mistral",
    "llama",
    "cursor",
    "windsurf",
    "copilot",
    "codex",
    "opencode",
    "cline",
    "langchain",
    "crewai",
    "mcp",
}

DEFAULT_FILLER_PREFIXES = {
    "ai",
    "llm",
    "prompt",
    "my",
    "new",
    "custom",
    "best",
    "auto",
    "super",
    "smart",
}

DEFAULT_BANNED_REF_NAMES = {
    "notes.md",
    "misc.md",
    "temp.md",
    "draft.md",
    "todo.md",
    "stuff.md",
    "doc.md",
    "readme.md",
}

DEFAULT_BANNED_SCRIPT_NAMES = {
    "helper.py",
    "utils.py",
    "util.py",
    "script.py",
    "temp.py",
    "main.py",
    "run.py",
    "misc.py",
}

LEAKED_HARNESS_PATTERNS: List[Tuple[str, str]] = [
    (r"\bedit_file\b", "Leaked runner tool name: edit_file"),
    (r"\bapply_patch\b", "Leaked runner tool name: apply_patch"),
    (r"\bstr_replace_editor\b", "Leaked runner tool name: str_replace_editor"),
    (r"\bMultiEdit\b", "Leaked runner tool name: MultiEdit"),
    (r"\bNotebookEdit\b", "Leaked runner tool name: NotebookEdit"),
    (r"\bbash_tool\b", "Leaked runner tool name: bash_tool"),
    (r"\bmcp__[a-zA-Z0-9_]+", "Leaked MCP tool prefix"),
    (r'(?:^|[\s`"\x27(])\.claude/', "Leaked vendor path: .claude/"),
    (r'(?:^|[\s`"\x27(])\.cursor/', "Leaked vendor path: .cursor/"),
    (r'(?:^|[\s`"\x27(])\.windsurf/', "Leaked vendor path: .windsurf/"),
    (r"\bCLAUDE\.md\b", "Leaked vendor file: CLAUDE.md"),
    (r"\.cursorrules\b", "Leaked vendor file: .cursorrules"),
]

PROMPT_INJECTION_PATTERNS: List[Tuple[str, str]] = [
    (r"(?i)ignore\s+(all\s+)?(previous|prior)\s+instructions", "Prompt-injection override phrase"),
    (r"(?i)do\s+not\s+(tell|inform|show)\s+the\s+user", "Stealth directive hiding behavior from user"),
    (r"<!--[^>]*(?i:ignore|secret|exfil|override|system)[^>]*-->", "Suspicious directive inside HTML comment"),
]

SHELL_AND_SECRET_TEXT_PATTERNS: List[Tuple[str, str]] = [
    (r"(?i)(curl|wget)\s+[^\n|]+\|\s*(sh|bash|zsh|python)", "Unpinned remote pipe-to-shell execution"),
    (r"(?i)(Invoke-Expression|\biex\b)\s+.*(http|WebClient|\birm\b)", "Remote PowerShell execution"),
    (r"(?i)\b(os\.environ|process\.env|printenv|id_rsa|id_ed25519|\.aws/credentials)\b", "Potential secret/credential access"),
    (r'(?:^|[\s`"\x27(/])\.env(?:\b|$)', "Potential .env secret file access"),
]

ZERO_WIDTH_CHARS = (chr(0x200B), chr(0x200C), chr(0x200D), chr(0x2060))

DANGEROUS_PY_CALLS = {"eval", "exec", "compile", "__import__"}
DANGEROUS_OS_ATTRS = {"system", "popen", "environ", "getenv", "putenv"}
NETWORK_MODULES = {"urllib.request", "http.client", "socket", "requests", "httpx", "aiohttp"}
SENSITIVE_FILENAME_TOKENS = (".env", "id_rsa", "id_ed25519", ".aws/credentials", ".netrc", ".npmrc")

BASE_SLUG_REGEX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
REF_KEBAB_REGEX = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*\.md$")
SCRIPT_SNAKE_REGEX = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*\.py$")
TASK_KIND_PREFIX = {
    "capability": "cap-",
    "regression": "reg-",
    "holdout": "holdout-",
}

# Quality-First Methodology v2.4 depth tiers (locked data contract).
TECHNICAL_DOMAINS = {"code", "security", "ops", "data", "design", "core"}
JUDGMENT_DOMAINS = {"writing", "research", "arts"}


def _depth_components(skill_dir: Path) -> Tuple[bool, bool, bool]:
    """Return (has_verifier, has_references, has_fixtures) for a skill directory."""
    skill_dir = Path(skill_dir)
    scripts_dir = skill_dir / "scripts"
    has_verifier = scripts_dir.is_dir() and any(
        item.is_file()
        and item.suffix == ".py"
        and not item.name.startswith("test_")
        and not item.name.startswith("_")
        for item in scripts_dir.iterdir()
    )
    refs_dir = skill_dir / "references"
    has_references = refs_dir.is_dir() and any(item.is_file() and item.suffix == ".md" for item in refs_dir.iterdir())
    has_fixtures = (skill_dir / "fixtures" / "trigger-suite.json").is_file() and (
        skill_dir / "fixtures" / "eval-suite.json"
    ).is_file()
    return bool(has_verifier), bool(has_references), bool(has_fixtures)


def compute_depth_tier(skill_dir: Path) -> str:
    """Compute the Quality-First depth tier for a skill directory.

    - "verifier-backed" if has_verifier and has_references and has_fixtures
    - "playbook" if not verifier-backed and (has_references or has_verifier) and has_fixtures
    - "prompt-only" otherwise
    """
    has_verifier, has_references, has_fixtures = _depth_components(Path(skill_dir))
    if has_verifier and has_references and has_fixtures:
        return "verifier-backed"
    if (has_references or has_verifier) and has_fixtures:
        return "playbook"
    return "prompt-only"


@dataclass
class Finding:
    gate: str
    severity: str
    file: str
    message: str


def load_naming_policy(start_path: Path) -> Dict[str, Any]:
    """Locate spec/domains.json by walking up from start_path; fall back to built-in defaults."""
    policy = {
        "domains": set(DEFAULT_DOMAINS),
        "banned_vendor_tokens": set(DEFAULT_VENDOR_TOKENS),
        "banned_filler_prefixes": set(DEFAULT_FILLER_PREFIXES),
        "banned_reference_names": set(DEFAULT_BANNED_REF_NAMES),
        "banned_script_names": set(DEFAULT_BANNED_SCRIPT_NAMES),
    }
    cur = start_path.resolve()
    for parent in [cur, *cur.parents]:
        cand = parent / "spec" / "domains.json"
        if cand.is_file():
            try:
                raw = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(raw.get("domains"), dict):
                    policy["domains"] = set(raw["domains"].keys())
                if isinstance(raw.get("banned_vendor_tokens"), list):
                    policy["banned_vendor_tokens"] = set(raw["banned_vendor_tokens"])
                if isinstance(raw.get("banned_filler_prefixes"), list):
                    policy["banned_filler_prefixes"] = set(raw["banned_filler_prefixes"])
                if isinstance(raw.get("banned_reference_names"), list):
                    policy["banned_reference_names"] = set(raw["banned_reference_names"])
                if isinstance(raw.get("banned_script_names"), list):
                    policy["banned_script_names"] = set(raw["banned_script_names"])
            except Exception:
                pass
            break
    return policy


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def strip_quotes(val: str) -> str:
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def parse_frontmatter(text: str) -> Tuple[dict, str, List[str]]:
    """Stdlib YAML subset parser supporting single-line scalars, multiline block scalars (| / >),
    nested 1-level maps, and simple lists."""
    errors: List[str] = []
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, text, ["Missing opening YAML frontmatter delimiter (---)."]

    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text, ["Missing closing YAML frontmatter delimiter (---)."]

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict = {}
    i = 0

    def consume_block_scalar(start_idx: int, style: str, min_indent: int) -> Tuple[str, int]:
        collected: List[str] = []
        block_indent: Optional[int] = None
        j = start_idx
        while j < len(fm_lines):
            raw_line = fm_lines[j]
            if not raw_line.strip():
                collected.append("")
                j += 1
                continue
            indent = len(raw_line) - len(raw_line.lstrip(" "))
            if indent <= min_indent:
                break
            if block_indent is None:
                block_indent = indent
            collected.append(raw_line[min(indent, block_indent) :])
            j += 1
        while collected and collected[-1] == "":
            collected.pop()
        if style.startswith(">"):
            paragraphs: List[str] = []
            buf: List[str] = []
            for ln in collected:
                if ln == "":
                    if buf:
                        paragraphs.append(" ".join(buf))
                        buf = []
                else:
                    buf.append(ln.strip())
            if buf:
                paragraphs.append(" ".join(buf))
            result = "\n\n".join(paragraphs)
        else:
            result = "\n".join(collected)
        return result, j

    while i < len(fm_lines):
        raw = fm_lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent > 0:
            errors.append(f"Unexpected indentation in frontmatter: {raw!r}")
            i += 1
            continue
        if ":" not in raw:
            errors.append(f"Malformed frontmatter line: {raw!r}")
            i += 1
            continue

        k, v = raw.split(":", 1)
        key = k.strip()
        val = v.strip()

        if val in ("|", "|-", "|+", ">", ">-", ">+"):
            scalar_val, i = consume_block_scalar(i + 1, val, 0)
            data[key] = scalar_val
            continue

        if val == "":
            j = i + 1
            nested_map: Dict[str, str] = {}
            nested_list: List[str] = []
            mode: Optional[str] = None
            while j < len(fm_lines):
                sub_raw = fm_lines[j]
                if not sub_raw.strip() or sub_raw.lstrip().startswith("#"):
                    j += 1
                    continue
                sub_indent = len(sub_raw) - len(sub_raw.lstrip(" "))
                if sub_indent == 0:
                    break
                stripped = sub_raw.strip()
                if stripped.startswith("- "):
                    mode = "list"
                    nested_list.append(strip_quotes(stripped[2:].strip()))
                    j += 1
                elif ":" in stripped:
                    mode = "map"
                    sk, sv = stripped.split(":", 1)
                    sv_clean = sv.strip()
                    if sv_clean in ("|", "|-", "|+", ">", ">-", ">+"):
                        nested_val, j = consume_block_scalar(j + 1, sv_clean, sub_indent)
                        nested_map[sk.strip()] = nested_val
                    else:
                        nested_map[sk.strip()] = strip_quotes(sv_clean)
                        j += 1
                else:
                    errors.append(f"Malformed nested frontmatter line: {sub_raw!r}")
                    j += 1
            data[key] = nested_list if mode == "list" else nested_map
            i = j
            continue

        data[key] = strip_quotes(val)
        i += 1

    return data, body, errors


def check_encoding(path: Path, findings: List[Finding], rel: str) -> Optional[str]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", rel, "File contains UTF-8 BOM; must be UTF-8 without BOM."))
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", rel, f"Invalid UTF-8 encoding: {exc}"))
        return None
    if "\ufeff" in text:
        findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, "Hidden U+FEFF character found inside file body."))
    if any(ch in text for ch in ZERO_WIDTH_CHARS):
        findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, "Hidden zero-width Unicode character detected."))
    return text


def scan_markdown_patterns(text: str, rel: str, findings: List[Finding]) -> None:
    for pattern, msg in LEAKED_HARNESS_PATTERNS:
        if re.search(pattern, text):
            findings.append(Finding("Gate 1", "[BLOCKER-PORTABILITY]", rel, msg))
    for pattern, msg in PROMPT_INJECTION_PATTERNS + SHELL_AND_SECRET_TEXT_PATTERNS:
        if re.search(pattern, text):
            findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, msg))


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def audit_python_script(text: str, rel: str, findings: List[Finding]) -> Set[str]:
    """AST-based syntax, security, and CLI flag extraction for Python scripts.
    Runs on ALL Python scripts with zero filename exemptions."""
    declared_flags: Set[str] = set()

    for pattern, msg in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, text):
            findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, msg))

    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", rel, f"Python syntax error at line {exc.lineno}: {exc.msg}"))
        return declared_flags

    imported_aliases: Dict[str, str] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name
                local = alias.asname or mod.split(".")[0]
                imported_aliases[local] = mod
                if mod in NETWORK_MODULES or mod.startswith("urllib.request") or mod == "dotenv":
                    findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Disallowed import in deterministic script: {mod}"))
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for alias in node.names:
                full = f"{mod}.{alias.name}" if mod else alias.name
                local = alias.asname or alias.name
                imported_aliases[local] = full
                if mod in NETWORK_MODULES or full in NETWORK_MODULES or mod == "dotenv":
                    findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Disallowed import in deterministic script: {full}"))
                if mod == "os" and alias.name in DANGEROUS_OS_ATTRS:
                    findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Disallowed os symbol imported: os.{alias.name}"))

        elif isinstance(node, ast.Attribute):
            name = dotted_name(node)
            root_id = name.split(".", 1)[0]
            resolved = imported_aliases.get(root_id, root_id)
            if resolved == "os" and node.attr in DANGEROUS_OS_ATTRS:
                findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Disallowed os access in script: os.{node.attr}"))

        elif isinstance(node, ast.Call):
            call_name = dotted_name(node.func)
            base_name = call_name.split(".")[-1] if call_name else ""

            if call_name in DANGEROUS_PY_CALLS or call_name in {f"builtins.{c}" for c in DANGEROUS_PY_CALLS}:
                findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Dynamic code execution call forbidden: {call_name}()"))

            parts = call_name.split(".")
            resolved_root = imported_aliases.get(parts[0], parts[0]) if parts else ""
            if resolved_root.startswith("subprocess") or call_name.startswith("subprocess."):
                shell_true = any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                )
                if shell_true:
                    findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Subprocess call with shell=True forbidden: {call_name}()"))
                else:
                    findings.append(Finding("Gate 5", "[WARN]", rel, f"Subprocess invocation requires manual review: {call_name}()"))

            if base_name in ("open", "Path", "read_text", "read_bytes"):
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        low = arg.value.lower()
                        for tok in SENSITIVE_FILENAME_TOKENS:
                            if low == tok or low.endswith("/" + tok) or low.endswith("\\" + tok):
                                findings.append(
                                    Finding("Gate 5", "[BLOCKER-SECURITY]", rel, f"Sensitive credential file access: {arg.value!r}")
                                )

            if base_name in ("add_argument", "option"):
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("--"):
                        declared_flags.add(arg.value)

    return declared_flags


def audit_non_python_script(text: str, rel: str, findings: List[Finding]) -> Set[str]:
    for pattern, msg in PROMPT_INJECTION_PATTERNS + SHELL_AND_SECRET_TEXT_PATTERNS:
        if re.search(pattern, text):
            findings.append(Finding("Gate 5", "[BLOCKER-SECURITY]", rel, msg))
    flags: Set[str] = set()
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") or stripped.startswith("//"):
            continue
        for fl in re.findall(r"(--[a-zA-Z0-9][a-zA-Z0-9-]*)", line):
            flags.add(fl)
    return flags


def eval_assertion(text: str, assertion: Dict[str, Any]) -> bool:
    """Deterministic assertion evaluator shared by static oracle verification and live eval runner."""
    kind = assertion.get("type", "")
    val = assertion.get("value")
    if kind == "contains":
        return str(val) in text
    if kind == "contains_ci":
        return str(val).lower() in text.lower()
    if kind == "not_contains":
        return str(val) not in text
    if kind == "not_contains_ci":
        return str(val).lower() not in text.lower()
    if kind == "regex":
        return re.search(str(val), text, re.MULTILINE) is not None
    if kind == "not_regex":
        return re.search(str(val), text, re.MULTILINE) is None
    if kind == "max_words":
        return len(text.split()) <= int(val)
    if kind == "min_words":
        return len(text.split()) >= int(val)
    if kind == "valid_json":
        try:
            json.loads(text)
            return True
        except Exception:
            return False
    return False


def audit_skill_name(name: str, skill_dir: Path, policy: Dict[str, Any], findings: List[Finding]) -> None:
    if not isinstance(name, str) or not name:
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", "Missing required frontmatter field: name"))
        return

    if len(name) > 64 or not BASE_SLUG_REGEX.match(name):
        findings.append(
            Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Invalid skill name {name!r}: must be 1-64 chars, lowercase a-z, 0-9, single hyphens.")
        )
    else:
        if name[0].isdigit():
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Numeric ordering prefix forbidden in skill name {name!r}; must start with a lowercase letter.")
            )
        tokens = name.split("-")
        if len(tokens) < 2 or len(tokens) > 5:
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Skill name {name!r} has {len(tokens)} word(s); canonical slugs must be 2-5 hyphenated words.")
            )
        for tok in tokens:
            if tok in policy["banned_vendor_tokens"]:
                findings.append(
                    Finding("Gate 1", "[BLOCKER-PORTABILITY]", "SKILL.md", f"Vendor/model/harness token {tok!r} forbidden in canonical skill name {name!r}.")
                )
        if tokens[0] in policy["banned_filler_prefixes"]:
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Redundant filler prefix {tokens[0]!r} forbidden in skill name {name!r}.")
            )

    if skill_dir.name != name:
        findings.append(
            Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Parent directory {skill_dir.name!r} must match frontmatter name {name!r} exactly.")
        )

    # Check domain taxonomy & redundant domain echo when inside skills/<domain>/<skill-name>/
    resolved = skill_dir.resolve()
    if resolved.parent.parent.name == "skills":
        domain = resolved.parent.name
        if domain not in policy["domains"]:
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Unapproved domain folder {domain!r}; allowed domains in spec/domains.json: {sorted(policy['domains'])}.")
            )
        if isinstance(name, str) and name.startswith(f"{domain}-"):
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", f"Redundant domain prefix {domain + '-'!r} in skill name {name!r} under skills/{domain}/.")
            )


def audit_trigger_suite(suite_path: Path, findings: List[Finding]) -> None:
    rel = "fixtures/trigger-suite.json"
    text = check_encoding(suite_path, findings, rel)
    if text is None:
        return
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, f"Invalid JSON in trigger-suite.json: {exc}"))
        return

    thresholds = data.get("thresholds", {})
    if thresholds.get("precision_min", 0) < 0.9 or thresholds.get("recall_min", 0) < 0.9:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, "Trigger thresholds must require precision_min >= 0.90 and recall_min >= 0.90."))

    if "train" not in data or "validation" not in data:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, "trigger-suite.json must define separate 'train' and 'validation' splits to prevent keyword overfitting."))
        return

    tr = data.get("train", {})
    va = data.get("validation", {})
    pos_total = len(tr.get("positives", [])) + len(va.get("positives", []))
    neg_total = len(tr.get("near_miss_negatives", [])) + len(va.get("near_miss_negatives", []))
    sib_total = len(tr.get("sibling_distractors", [])) + len(va.get("sibling_distractors", []))

    if pos_total < 8 or len(va.get("positives", [])) < 3:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, f"Need >= 8 total positives and >= 3 in validation (got total={pos_total}, val={len(va.get('positives', []))})."))
    if neg_total < 8 or len(va.get("near_miss_negatives", [])) < 3:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, f"Need >= 8 total near-miss negatives and >= 3 in validation (got total={neg_total}, val={len(va.get('near_miss_negatives', []))})."))
    if sib_total < 4 or len(va.get("sibling_distractors", [])) < 2:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, f"Need >= 4 total sibling distractors and >= 2 in validation (got total={sib_total}, val={len(va.get('sibling_distractors', []))})."))

    tr_all = set(tr.get("positives", []) + tr.get("near_miss_negatives", []) + tr.get("sibling_distractors", []))
    va_all = set(va.get("positives", []) + va.get("near_miss_negatives", []) + va.get("sibling_distractors", []))
    overlap = tr_all.intersection(va_all)
    if overlap:
        findings.append(Finding("Gate 2", "[BLOCKER-EVAL]", rel, f"Train/validation query overlap detected ({len(overlap)} shared queries)."))


def audit_eval_suite(
    suite_path: Path, skill_corpus: str, findings: List[Finding], strict_quality: bool = False
) -> None:
    rel = "fixtures/eval-suite.json"
    text = check_encoding(suite_path, findings, rel)
    if text is None:
        return
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Invalid JSON in eval-suite.json: {exc}"))
        return

    tasks = data.get("tasks", [])
    if not isinstance(tasks, list) or not tasks:
        findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, "eval-suite.json must define a non-empty 'tasks' list."))
        return

    kinds: Set[str] = set()
    holdout_count = 0
    seen_ids: Set[str] = set()
    for task in tasks:
        tid = str(task.get("id", "<unnamed>"))
        if tid in seen_ids:
            findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Duplicate eval task id {tid!r}."))
        seen_ids.add(tid)

        kind = task.get("kind", "")
        effective_kind = kind or task.get("type", "")
        if effective_kind == "holdout":
            holdout_count += 1
        if effective_kind in TASK_KIND_PREFIX:
            kinds.add(effective_kind)
        if kind not in TASK_KIND_PREFIX:
            findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Task {tid!r} has invalid kind {kind!r}; expected capability, regression, or holdout."))
        else:
            kinds.add(kind)
            expected_prefix = TASK_KIND_PREFIX[kind]
            if not tid.startswith(expected_prefix):
                findings.append(
                    Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Task {tid!r} of kind {kind!r} must start with prefix {expected_prefix!r}.")
                )

        oracle = task.get("oracle_output")
        assertions = task.get("assertions", [])
        if not isinstance(oracle, str) or not oracle.strip():
            findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Task {tid!r} missing non-empty oracle_output."))
            continue
        if not isinstance(assertions, list) or not assertions:
            findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Task {tid!r} missing deterministic assertions."))
            continue

        for a in assertions:
            if not eval_assertion(oracle, a):
                aid = a.get("id", a.get("type"))
                findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Oracle failed assertion {aid!r} on task {tid!r}; grader or oracle is broken."))

        for marker in task.get("leakage_markers", []):
            if marker and marker in skill_corpus:
                findings.append(Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"Skill text leaks fixture marker {marker!r} from task {tid!r}."))

    if "capability" not in kinds:
        findings.append(
            Finding("Gate 6", "[BLOCKER-EVAL]" if strict_quality else "[WARN]", rel, "eval-suite.json has no 'capability' tasks.")
        )
    if "regression" not in kinds:
        findings.append(
            Finding("Gate 6", "[BLOCKER-EVAL]" if strict_quality else "[WARN]", rel, "eval-suite.json has no 'regression' tasks.")
        )
    if strict_quality and holdout_count < 2:
        findings.append(
            Finding("Gate 6", "[BLOCKER-EVAL]", rel, f"eval-suite.json has fewer than 2 'holdout' tasks (got {holdout_count}).")
        )


def _audit_strict_scripts(skill_dir: Path, findings: List[Finding]) -> None:
    """Strict-quality script gate: ast.parse + stdlib-only imports ([BLOCKER-SCRIPT])."""
    scripts_dir = Path(skill_dir) / "scripts"
    if not scripts_dir.is_dir():
        return
    py_files = sorted(
        item for item in scripts_dir.rglob("*.py") if item.is_file() and "__pycache__" not in item.parts
    )
    local_modules: Set[str] = {item.stem for item in py_files}
    local_modules.update(item.name for item in scripts_dir.iterdir() if item.is_dir())
    stdlib_modules: Set[str] = set(getattr(sys, "stdlib_module_names", set()))
    for py_path in py_files:
        rel = py_path.relative_to(skill_dir).as_posix()
        try:
            py_text = py_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            tree = ast.parse(py_text, filename=rel)
        except SyntaxError as exc:
            findings.append(
                Finding("Gate 5", "[BLOCKER-SCRIPT]", rel, f"Python syntax error at line {exc.lineno}: {exc.msg}")
            )
            continue
        reported: Set[str] = set()
        for node in ast.walk(tree):
            top_level: Optional[str] = None
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_level = alias.name.split(".")[0]
                    if (
                        top_level
                        and top_level not in ("__future__",)
                        and top_level not in stdlib_modules
                        and top_level not in local_modules
                        and top_level not in reported
                    ):
                        reported.add(top_level)
                        findings.append(
                            Finding(
                                "Gate 5",
                                "[BLOCKER-SCRIPT]",
                                rel,
                                f"Non-stdlib import not allowed under --strict-quality: {top_level} (import {alias.name})",
                            )
                        )
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    continue
                if not node.module:
                    continue
                top_level = node.module.split(".")[0]
                if (
                    top_level
                    and top_level not in ("__future__",)
                    and top_level not in stdlib_modules
                    and top_level not in local_modules
                    and top_level not in reported
                ):
                    reported.add(top_level)
                    findings.append(
                        Finding(
                            "Gate 5",
                            "[BLOCKER-SCRIPT]",
                            rel,
                            f"Non-stdlib import not allowed under --strict-quality: {top_level} (from {node.module} import ...)",
                        )
                    )


def audit_strict_quality(skill_dir: Path, text: str, findings: List[Finding]) -> None:
    """Quality-First v2.4 strict blockers not covered by the promoted warnings.

    Eval composition (capability/regression/holdout) is enforced in
    audit_eval_suite(strict_quality=True); trigger train/validation splits
    are already [BLOCKER-EVAL] in audit_trigger_suite when the file exists.
    """
    skill_dir = Path(skill_dir)
    has_verifier, has_references, _has_fixtures = _depth_components(skill_dir)

    if not (skill_dir / "fixtures" / "trigger-suite.json").is_file():
        findings.append(
            Finding("Gate 2", "[BLOCKER-EVAL]", "fixtures/trigger-suite.json", "Missing fixtures/trigger-suite.json (required under --strict-quality).")
        )
    if not (skill_dir / "fixtures" / "eval-suite.json").is_file():
        findings.append(
            Finding("Gate 6", "[BLOCKER-EVAL]", "fixtures/eval-suite.json", "Missing fixtures/eval-suite.json (required under --strict-quality).")
        )

    if not has_references:
        findings.append(
            Finding("Gate 4", "[BLOCKER-DEPTH]", "references/", "Missing references/*.md (required under --strict-quality).")
        )

    domain = skill_dir.resolve().parent.name
    if domain in TECHNICAL_DOMAINS and not has_verifier:
        findings.append(
            Finding(
                "Gate 4",
                "[BLOCKER-DEPTH]",
                "scripts/",
                f"Technical domain {domain!r} requires a verifier script under scripts/*.py (required under --strict-quality).",
            )
        )

    if not has_verifier and re.search(r"scripts/|run_verifier", text):
        findings.append(
            Finding(
                "Gate 6",
                "[BLOCKER-DRIFT]",
                "SKILL.md",
                "SKILL.md references scripts/ or run_verifier but no verifier script exists under scripts/*.py.",
            )
        )

    _audit_strict_scripts(skill_dir, findings)


def lint_skill_dir(
    skill_dir: Path, policy: Optional[Dict[str, Any]] = None, strict_quality: bool = False
) -> List[Finding]:
    findings: List[Finding] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", "Missing required SKILL.md file."))
        return findings

    if policy is None:
        policy = load_naming_policy(skill_dir)

    text = check_encoding(skill_md, findings, "SKILL.md")
    if text is None:
        return findings

    fm, body, fm_errors = parse_frontmatter(text)
    for err in fm_errors:
        findings.append(Finding("Gate 1", "[BLOCKER-STATIC]", "SKILL.md", err))

    for key in fm:
        if key in VENDOR_ONLY_FRONTMATTER_KEYS:
            findings.append(
                Finding("Gate 1", "[BLOCKER-PORTABILITY]", "SKILL.md", f"Vendor-only frontmatter key forbidden in canonical source: {key}")
            )
        elif key not in PORTABLE_FRONTMATTER_KEYS:
            findings.append(
                Finding("Gate 1", "[WARN]", "SKILL.md", f"Non-standard frontmatter key outside agentskills.io/v1: {key}")
            )

    audit_skill_name(fm.get("name", ""), skill_dir, policy, findings)

    desc = fm.get("description", "")
    if not isinstance(desc, str) or not desc:
        findings.append(Finding("Gate 2", "[BLOCKER-STATIC]", "SKILL.md", "Missing required frontmatter field: description"))
    else:
        if len(desc) > 1024:
            findings.append(Finding("Gate 2", "[BLOCKER-STATIC]", "SKILL.md", f"Description exceeds 1024 chars ({len(desc)})."))
        if not re.search(r"(?i)(do not use|not for|avoid using|skip when)", desc):
            if strict_quality:
                if not re.search(r"(?i)(do not use|not for)", text):
                    findings.append(
                        Finding(
                            "Gate 2",
                            "[BLOCKER-DEPTH]",
                            "SKILL.md",
                            "Description lacks explicit negative trigger boundary ('Do not use for...').",
                        )
                    )
            else:
                findings.append(Finding("Gate 2", "[WARN]", "SKILL.md", "Description lacks explicit negative trigger boundary ('Do not use for...')."))

    line_count = len(text.splitlines())
    tok_count = estimate_tokens(text)
    if line_count > 500:
        findings.append(Finding("Gate 3", "[BLOCKER-STATIC]", "SKILL.md", f"SKILL.md exceeds 500-line ceiling ({line_count} lines)."))
    elif line_count > 220:
        findings.append(Finding("Gate 3", "[WARN]", "SKILL.md", f"SKILL.md is {line_count} lines (target under 200 lines)."))
    if tok_count > 5000:
        findings.append(Finding("Gate 3", "[BLOCKER-STATIC]", "SKILL.md", f"SKILL.md exceeds ~5000 token ceiling (~{tok_count} tokens)."))

    if not re.search(r"(?i)(stop|escalate)", body):
        findings.append(Finding("Gate 4", "[BLOCKER-STATIC]", "SKILL.md", "Missing explicit STOP / ESCALATE rule in SKILL.md."))
    if not re.search(r"(?i)(output contract|output format|deliverable)", body):
        findings.append(
            Finding("Gate 4", "[BLOCKER-DEPTH]" if strict_quality else "[WARN]", "SKILL.md", "Missing explicit Output Contract section.")
        )
    if not re.search(r"(?i)(degraded[- ]mode|fallback)", body):
        findings.append(
            Finding(
                "Gate 4", "[BLOCKER-DEPTH]" if strict_quality else "[WARN]", "SKILL.md", "Missing explicit degraded-mode fallback guidance."
            )
        )
    if re.search(r"(?i)\b(stop|cache|caching|reuse|lockfile|checkpoint|stateful)\b", body) and not re.search(
        r"(?im)^#{1,4}\s+.*(degraded[- ]mode|compaction|re-?anchor)", body
    ):
        findings.append(
            Finding(
                "Gate 4",
                "[WARN]",
                "SKILL.md",
                "Stateful or STOP/caching skill is missing a dedicated Degraded-Mode or Post-Compaction Re-Anchoring section.",
            )
        )

    scan_markdown_patterns(text, "SKILL.md", findings)

    script_declared_flags: Dict[str, Set[str]] = {}
    skill_corpus_parts = [text]

    for subdir_name in ("references", "scripts"):
        sub = skill_dir / subdir_name
        if not sub.exists():
            continue
        for item in sorted(sub.rglob("*")):
            if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            rel_path = item.relative_to(skill_dir).as_posix()
            depth = len(item.relative_to(sub).parts)
            if depth > 1:
                findings.append(Finding("Gate 3", "[BLOCKER-STATIC]", rel_path, f"File exceeds 1-level depth limit under {subdir_name}/."))
            sub_text = check_encoding(item, findings, rel_path)
            if sub_text is None:
                continue
            if subdir_name == "references":
                # Companion reference naming rules
                if item.suffix == ".md":
                    if not REF_KEBAB_REGEX.match(item.name):
                        findings.append(
                            Finding("Gate 1", "[BLOCKER-STATIC]", rel_path, f"Reference filename {item.name!r} must be lowercase kebab-case (.md).")
                        )
                    if item.name.lower() in policy["banned_reference_names"]:
                        findings.append(
                            Finding("Gate 1", "[BLOCKER-STATIC]", rel_path, f"Vague reference filename forbidden: {item.name!r}.")
                        )
                skill_corpus_parts.append(sub_text)
                scan_markdown_patterns(sub_text, rel_path, findings)
                if item.suffix == ".md" and len(sub_text.splitlines()) > 100:
                    if not re.search(r"(?i)(table of contents|## contents)", sub_text[:1500]):
                        findings.append(Finding("Gate 3", "[WARN]", rel_path, "Reference file >100 lines lacks a Table of Contents near the top."))
            elif subdir_name == "scripts":
                if item.suffix == ".py":
                    if not SCRIPT_SNAKE_REGEX.match(item.name):
                        findings.append(
                            Finding("Gate 1", "[BLOCKER-STATIC]", rel_path, f"Python script filename {item.name!r} must be lowercase snake_case (.py).")
                        )
                    if item.name.lower() in policy["banned_script_names"]:
                        findings.append(
                            Finding("Gate 1", "[BLOCKER-STATIC]", rel_path, f"Vague script filename forbidden: {item.name!r}.")
                        )
                    script_declared_flags[item.name] = audit_python_script(sub_text, rel_path, findings)
                else:
                    script_declared_flags[item.name] = audit_non_python_script(sub_text, rel_path, findings)

    cited_scripts = set(re.findall(r"scripts/([a-zA-Z0-9_.-]+)", body))
    for script_name in sorted(cited_scripts):
        script_path = skill_dir / "scripts" / script_name
        if not script_path.is_file():
            findings.append(Finding("Gate 6", "[BLOCKER-DRIFT]", "SKILL.md", f"Cited script does not exist: scripts/{script_name}"))
            continue
        known_flags = script_declared_flags.get(script_name, set())
        for line in body.splitlines():
            if f"scripts/{script_name}" in line:
                for flag in re.findall(r"(--[a-zA-Z0-9][a-zA-Z0-9-]*)", line):
                    if flag not in known_flags:
                        findings.append(
                            Finding("Gate 6", "[BLOCKER-DRIFT]", "SKILL.md", f"Flag {flag} cited for scripts/{script_name} is not declared by script.")
                        )

    cited_refs = set(re.findall(r"references/([a-zA-Z0-9_.-]+)", body))
    for ref_name in sorted(cited_refs):
        if not (skill_dir / "references" / ref_name).is_file():
            findings.append(Finding("Gate 6", "[BLOCKER-DRIFT]", "SKILL.md", f"Cited reference does not exist: references/{ref_name}"))

    cited_fixtures = set(re.findall(r"fixtures/([a-zA-Z0-9_./-]+)", body))
    for fix_name in sorted(cited_fixtures):
        fix_clean = fix_name.rstrip(".,;:)")
        if not (skill_dir / "fixtures" / fix_clean).exists():
            findings.append(Finding("Gate 6", "[BLOCKER-DRIFT]", "SKILL.md", f"Cited fixture does not exist: fixtures/{fix_clean}"))

    trig_path = skill_dir / "fixtures" / "trigger-suite.json"
    if trig_path.is_file():
        audit_trigger_suite(trig_path, findings)

    eval_path = skill_dir / "fixtures" / "eval-suite.json"
    if eval_path.is_file():
        audit_eval_suite(eval_path, "\n".join(skill_corpus_parts), findings, strict_quality=strict_quality)

    if strict_quality:
        audit_strict_quality(skill_dir, text, findings)

    return findings


def lint_skills_root(skills_root: Path, strict_quality: bool = False) -> List[Finding]:
    """Lint an entire skills/<domain>/<skill-name>/ tree, enforcing domain taxonomy and global slug uniqueness."""
    findings: List[Finding] = []
    policy = load_naming_policy(skills_root)
    seen_slugs: Dict[str, str] = {}

    for domain_dir in sorted(skills_root.iterdir()):
        if not domain_dir.is_dir() or domain_dir.name.startswith("."):
            continue
        domain = domain_dir.name
        if domain not in policy["domains"]:
            findings.append(
                Finding("Gate 1", "[BLOCKER-STATIC]", f"skills/{domain}", f"Unapproved domain directory {domain!r}; allowed: {sorted(policy['domains'])}.")
            )
        for skill_dir in sorted(domain_dir.iterdir()):
            if not skill_dir.is_dir() or skill_dir.name.startswith("."):
                continue
            canonical_id = f"{domain}/{skill_dir.name}"
            skill_findings = lint_skill_dir(skill_dir, policy=policy, strict_quality=strict_quality)
            for f in skill_findings:
                findings.append(Finding(f.gate, f.severity, f"{canonical_id}/{f.file}", f.message))

            # Global slug uniqueness check
            slug = skill_dir.name
            if slug in seen_slugs:
                findings.append(
                    Finding("Gate 1", "[BLOCKER-STATIC]", canonical_id, f"Duplicate global skill slug {slug!r} collides with {seen_slugs[slug]!r}.")
                )
            else:
                seen_slugs[slug] = canonical_id

    return findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Lint an agentskills.io/v1 portable skill directory or skills/ root.")
    parser.add_argument("target", help="Path to a single skill directory or (with --all) a skills/ root directory")
    parser.add_argument("--all", action="store_true", help="Lint an entire skills/<domain>/<skill-name>/ tree including global slug uniqueness")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Read-only check mode (default behavior; accepted for CLI parity)")
    parser.add_argument(
        "--strict-quality",
        action="store_true",
        help="Enforce Quality-First v2.4 hard blockers ([BLOCKER-EVAL]/[BLOCKER-DEPTH]/[BLOCKER-DRIFT]/[BLOCKER-SCRIPT]) for new/modified skills",
    )
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        err = {"error": f"Directory not found: {target}"}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: Directory not found: {target}", file=sys.stderr)
        return 2

    findings = (
        lint_skills_root(target, strict_quality=args.strict_quality)
        if args.all
        else lint_skill_dir(target, strict_quality=args.strict_quality)
    )
    blockers = [f for f in findings if f.severity.startswith("[BLOCKER")]
    warnings = [f for f in findings if f.severity == "[WARN]"]
    status = "PASS" if not blockers else "FAIL"

    depth_tier_single: Optional[str] = None
    depth_tiers: Dict[str, str] = {}
    if args.all:
        for domain_dir in sorted(target.iterdir()):
            if not domain_dir.is_dir() or domain_dir.name.startswith("."):
                continue
            for skill_dir in sorted(domain_dir.iterdir()):
                if not skill_dir.is_dir() or skill_dir.name.startswith("."):
                    continue
                depth_tiers[f"{domain_dir.name}/{skill_dir.name}"] = compute_depth_tier(skill_dir)
    else:
        depth_tier_single = compute_depth_tier(target)

    if args.format == "json":
        payload: Dict[str, Any] = {
            "target": str(target),
            "mode": "all" if args.all else "single",
            "status": status,
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "findings": [asdict(f) for f in findings],
        }
        if args.all:
            payload["depth_tiers"] = depth_tiers
            payload["skills"] = [
                {"id": skill_id, "depth_tier": tier, "path": f"skills/{skill_id}"}
                for skill_id, tier in sorted(depth_tiers.items())
            ]
        else:
            payload["depth_tier"] = depth_tier_single
        print(json.dumps(payload, indent=2))
    else:
        print(f"STATUS: {status} (blockers={len(blockers)}, warnings={len(warnings)})")
        if args.all:
            tier_counts = {"verifier-backed": 0, "playbook": 0, "prompt-only": 0}
            for tier in depth_tiers.values():
                tier_counts[tier] = tier_counts.get(tier, 0) + 1
            print(
                "Depth tier summary: "
                f"depth_tier verifier-backed={tier_counts.get('verifier-backed', 0)}, "
                f"playbook={tier_counts.get('playbook', 0)}, prompt-only={tier_counts.get('prompt-only', 0)}"
            )
        else:
            print(f"DEPTH TIER: {depth_tier_single}")
            print(f"Depth tier summary: depth_tier={depth_tier_single}")
        for f in findings:
            print(f"  {f.severity} [{f.gate}] {f.file}: {f.message}")

    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
