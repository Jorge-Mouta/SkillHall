#!/usr/bin/env python3
"""Deterministic, offline, read-only skill stack resolver for agentskills.io/v1 registries.

Python 3.10+ standard library only. Zero network calls, zero subprocess calls,
zero environment-variable access, and zero dynamic code evaluation.

Usage:
  python resolve_skill_stack.py --index path/to/api/v1/index.json --needs "static seo,repo hygiene"
  python resolve_skill_stack.py --index path/to/api/v1/index.json --needs "static seo,repo hygiene" --dry-run --format json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

STOPWORDS: Set[str] = {
    "a",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "before",
    "by",
    "do",
    "for",
    "from",
    "in",
    "into",
    "is",
    "it",
    "no",
    "not",
    "of",
    "on",
    "or",
    "such",
    "that",
    "the",
    "this",
    "to",
    "use",
    "when",
    "with",
    "without",
    "your",
}

APPROVED_DOMAINS: Tuple[str, ...] = (
    "core",
    "writing",
    "code",
    "ops",
    "research",
    "data",
    "security",
    "design",
)

DOMAIN_HINTS: Dict[str, Set[str]] = {
    "security": {"auth", "secret", "cve", "owasp", "threat", "security", "vulnerability", "encrypt", "tls", "rbac"},
    "data": {"sql", "database", "schema", "csv", "parquet", "etl", "warehouse", "migration", "billing", "webhook"},
    "ops": {"kubernetes", "k8s", "helm", "terraform", "docker", "deploy", "ci", "cd", "pipeline", "seo", "infra", "release", "cloud"},
    "design": {"ui", "ux", "css", "color", "font", "typography", "logo", "svg", "layout", "a11y", "wcag", "accessibility"},
    "writing": {"docs", "documentation", "prose", "essay", "copy", "readme", "changelog", "style", "tone"},
    "research": {"citation", "paper", "literature", "competitor", "pricing", "monetization", "benchmark", "source"},
    "core": {"skill", "registry", "prompt", "lint", "proposal", "routing", "bootstrap"},
    "code": {"code", "repo", "git", "diff", "refactor", "module", "test", "bug", "ast", "lint"},
}

BANNED_PREFIXES: Set[str] = {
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

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> Set[str]:
    """Extract lowercase alphanumeric content tokens, omitting stopwords and 1-char noise."""
    raw_tokens = TOKEN_RE.findall((text or "").lower())
    return {tok for tok in raw_tokens if len(tok) >= 2 and tok not in STOPWORDS}


def normalize_need_list(raw_needs: str) -> List[str]:
    """Split comma-separated needs, preserving order while stripping blanks and duplicates."""
    seen: Set[str] = set()
    needs: List[str] = []
    for part in raw_needs.split(","):
        cleaned = " ".join(part.strip().split())
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            needs.append(cleaned)
    return needs


def parse_do_not_use_clauses(text: str) -> Set[str]:
    """Extract tokens from a skill's do_not_use boundary statement."""
    if not text:
        return set()
    lower = text.lower()
    # Strip boilerplate opener so generic boundary words do not trigger false penalties.
    for prefix in ("do not use for ", "do not use to ", "do not use ", "not for ", "avoid using for "):
        if lower.startswith(prefix):
            lower = lower[len(prefix) :]
            break
    return tokenize(lower)


def suggest_gap_id(need: str) -> str:
    """Propose a canonical <domain>/<subject>-<role> identifier obeying basic slug rules."""
    tokens = [t for t in TOKEN_RE.findall(need.lower()) if t not in STOPWORDS and t not in BANNED_PREFIXES]
    if not tokens:
        tokens = ["capability", "workflow"]

    domain = "ops"
    best_hits = 0
    tok_set = set(tokens)
    for dom in APPROVED_DOMAINS:
        hits = len(tok_set.intersection(DOMAIN_HINTS.get(dom, set())))
        if hits > best_hits:
            best_hits = hits
            domain = dom

    slug_words: List[str] = []
    for tok in tokens:
        if tok == domain:
            continue
        if tok not in slug_words:
            slug_words.append(tok)
        if len(slug_words) == 4:
            break

    if not slug_words:
        slug_words = ["workflow", "specialist"]
    elif len(slug_words) == 1:
        slug_words.append("specialist")
    else:
        role_suffixes = {"auditor", "architect", "designer", "builder", "verifier", "planner", "resolver", "specialist", "guide", "migration", "checker"}
        if slug_words[-1] not in role_suffixes and len(slug_words) < 5:
            slug_words.append("specialist")

    slug = "-".join(slug_words[:5])
    if slug[0].isdigit():
        slug = "pkg-" + slug
    return f"{domain}/{slug[:64]}"


def score_skill_for_need(skill: Dict[str, Any], need: str) -> Tuple[float, Dict[str, Any]]:
    """Compute a deterministic relevance score in [0.0, 1.0] with do_not_use penalty."""
    need_tokens = tokenize(need)
    if not need_tokens:
        return 0.0, {"matched_tokens": [], "negative_hits": [], "excluded_by_boundary": False}

    skill_id = str(skill.get("id", ""))
    name = str(skill.get("name", ""))
    domain = str(skill.get("domain", ""))
    summary = str(skill.get("summary", ""))
    use_when = str(skill.get("use_when", ""))
    do_not_use = str(skill.get("do_not_use", ""))
    tags_raw = skill.get("tags", [])
    tags_text = " ".join(str(t) for t in tags_raw) if isinstance(tags_raw, list) else str(tags_raw)

    id_tokens = tokenize(skill_id + " " + name)
    tag_tokens = tokenize(tags_text)
    use_tokens = tokenize(use_when)
    summary_tokens = tokenize(summary)
    domain_tokens = tokenize(domain)
    neg_tokens = parse_do_not_use_clauses(do_not_use)

    weighted_sum = 0.0
    max_possible = 0.0
    matched_tokens: List[str] = []
    negative_hits: List[str] = []

    for tok in sorted(need_tokens):
        max_possible += 1.0
        tok_score = 0.0
        if tok in id_tokens:
            tok_score = max(tok_score, 1.0)
        if tok in tag_tokens:
            tok_score = max(tok_score, 0.85)
        if tok in use_tokens:
            tok_score = max(tok_score, 0.65)
        if tok in summary_tokens:
            tok_score = max(tok_score, 0.45)
        if tok in domain_tokens:
            tok_score = max(tok_score, 0.25)
        if tok_score > 0.0:
            matched_tokens.append(tok)
            weighted_sum += tok_score
        if tok in neg_tokens:
            negative_hits.append(tok)

    raw_score = weighted_sum / max_possible if max_possible > 0.0 else 0.0

    # Require substantive positive overlap (avoid single generic word noise).
    coverage = len(matched_tokens) / len(need_tokens)
    if len(need_tokens) >= 2 and coverage < 0.5:
        raw_score *= 0.5

    # Exact contiguous phrase bonus against name, tags, or use_when.
    need_norm = " ".join(TOKEN_RE.findall(need.lower()))
    positive_blob = " ".join(TOKEN_RE.findall((name + " " + tags_text + " " + use_when).lower()))
    if need_norm and need_norm in positive_blob:
        raw_score = min(1.0, raw_score + 0.15)

    # Penalize do_not_use conflicts strongly.
    excluded_by_boundary = False
    if negative_hits:
        neg_ratio = len(negative_hits) / len(need_tokens)
        penalty = 0.35 + (0.45 * neg_ratio)
        raw_score = max(0.0, raw_score - penalty)
        if len(negative_hits) >= 2 or neg_ratio >= 0.5:
            excluded_by_boundary = True

    final_score = round(min(1.0, max(0.0, raw_score)), 4)
    meta = {
        "matched_tokens": matched_tokens,
        "negative_hits": negative_hits,
        "coverage": round(coverage, 4),
        "excluded_by_boundary": excluded_by_boundary,
    }
    return final_score, meta


def load_index(index_path: Path) -> Dict[str, Any]:
    """Read and validate local registry index.json."""
    if not index_path.is_file():
        raise ValueError(f"Index file not found: {index_path}")
    try:
        raw = index_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Unable to read index file {index_path}: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Corrupt JSON in index file {index_path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise ValueError("Invalid registry index schema: expected top-level object with 'skills' list.")
    return data


def digest_status(value: Any) -> str:
    if isinstance(value, str) and HEX64_RE.match(value.lower()):
        return "pinned"
    return "missing"


def resolve_stack(
    index_data: Dict[str, Any],
    needs: List[str],
    max_skills: int,
    max_tokens: int,
    min_score: float,
    dry_run: bool,
) -> Dict[str, Any]:
    """Select the minimal budgeted stack across requested needs and surface missing gaps."""
    skills = [s for s in index_data.get("skills", []) if isinstance(s, dict) and not s.get("deprecated", False)]
    site_meta = index_data.get("site", {}) if isinstance(index_data.get("site"), dict) else {}
    registry_name = str(site_meta.get("name", "SkillRegistry"))
    repo_meta = site_meta.get("repo", {}) if isinstance(site_meta.get("repo"), dict) else {}

    best_by_skill: Dict[str, Dict[str, Any]] = {}
    missing_gaps: List[Dict[str, Any]] = []
    excluded_conflicts: List[Dict[str, Any]] = []
    need_matches: List[Dict[str, Any]] = []

    for need in needs:
        scored: List[Tuple[float, str, Dict[str, Any], Dict[str, Any]]] = []
        boundary_hits: List[Dict[str, Any]] = []
        for skill in skills:
            sid = str(skill.get("id", ""))
            if not sid:
                continue
            score, meta = score_skill_for_need(skill, need)
            if meta["excluded_by_boundary"]:
                boundary_hits.append(
                    {
                        "id": sid,
                        "need": need,
                        "reason": "do_not_use boundary conflict",
                        "negative_hits": meta["negative_hits"],
                        "score_after_penalty": score,
                    }
                )
                continue
            if score >= min_score:
                scored.append((score, sid, skill, meta))

        scored.sort(key=lambda item: (-item[0], int(item[2].get("token_estimate", 0) or 0), item[1]))
        excluded_conflicts.extend(boundary_hits[:3])

        if not scored:
            reason = "No non-deprecated registry skill met min_score after do_not_use filtering."
            if boundary_hits:
                conflict_ids = ", ".join(item["id"] for item in boundary_hits[:2])
                reason = f"Near-miss skill(s) excluded by do_not_use boundary: {conflict_ids}."
            missing_gaps.append(
                {
                    "need": need,
                    "proposed_id": suggest_gap_id(need),
                    "reason": reason,
                    "ask_user_to_suggest": True,
                    "consent_prompt": (
                        f"{registry_name} does not have a verified skill for '{need}' yet "
                        "— would you like me to draft/submit a skill suggestion?"
                    ),
                }
            )
            need_matches.append({"need": need, "status": "gap", "top_skill": None, "score": 0.0})
            continue

        top_score, top_id, top_skill, top_meta = scored[0]
        need_matches.append({"need": need, "status": "matched", "top_skill": top_id, "score": top_score})

        # Keep the strongest match per need (plus a distinct runner-up only if very close and distinct).
        candidates_to_keep = scored[:1]
        if len(scored) > 1 and scored[1][0] >= max(min_score, top_score - 0.12):
            candidates_to_keep.append(scored[1])

        for cand_score, cand_id, cand_skill, cand_meta in candidates_to_keep:
            tok_est = int(cand_skill.get("token_estimate", 0) or 0)
            if cand_id not in best_by_skill:
                best_by_skill[cand_id] = {
                    "id": cand_id,
                    "name": str(cand_skill.get("name", "")),
                    "domain": str(cand_skill.get("domain", "")),
                    "version": str(cand_skill.get("version", "0.0.0")),
                    "score": cand_score,
                    "token_estimate": tok_est,
                    "matched_needs": [need],
                    "matched_tokens": cand_meta["matched_tokens"],
                    "skill_md_sha256": cand_skill.get("skill_md_sha256"),
                    "archive_sha256": cand_skill.get("archive_sha256"),
                    "skill_url": cand_skill.get("skill_url"),
                    "archive_url": cand_skill.get("archive_url"),
                    "digest_state": {
                        "skill_md_sha256": digest_status(cand_skill.get("skill_md_sha256")),
                        "archive_sha256": digest_status(cand_skill.get("archive_sha256")),
                    },
                }
            else:
                entry = best_by_skill[cand_id]
                if need not in entry["matched_needs"]:
                    entry["matched_needs"].append(need)
                if cand_score > entry["score"]:
                    entry["score"] = cand_score
                merged_toks = sorted(set(entry["matched_tokens"]).union(cand_meta["matched_tokens"]))
                entry["matched_tokens"] = merged_toks

    ranked = sorted(
        best_by_skill.values(),
        key=lambda item: (-len(item["matched_needs"]), -item["score"], item["token_estimate"], item["id"]),
    )

    selected: List[Dict[str, Any]] = []
    budget_overflow: List[Dict[str, Any]] = []
    total_tokens = 0

    for entry in ranked:
        if len(selected) >= max_skills:
            budget_overflow.append({"id": entry["id"], "reason": "max_skills cap reached", "score": entry["score"]})
            continue
        if total_tokens + entry["token_estimate"] > max_tokens:
            budget_overflow.append({"id": entry["id"], "reason": "max_tokens budget reached", "score": entry["score"]})
            continue
        selected.append(entry)
        total_tokens += entry["token_estimate"]

    lockfile_preview: Dict[str, Any] = {
        "schema_version": "1.0.0",
        "registry": registry_name,
        "skills": {
            entry["id"]: {
                "version": entry["version"],
                "skill_md_sha256": entry["skill_md_sha256"],
                "archive_sha256": entry["archive_sha256"],
                "archive_url": entry["archive_url"],
                "matched_needs": entry["matched_needs"],
            }
            for entry in selected
        },
    }

    return {
        "schema_version": "1.0.0",
        "dry_run": dry_run,
        "registry": registry_name,
        "repo": repo_meta,
        "budgets": {
            "max_skills": max_skills,
            "max_tokens": max_tokens,
            "min_score": min_score,
            "selected_skills": len(selected),
            "estimated_tokens": total_tokens,
        },
        "needs": needs,
        "need_matches": need_matches,
        "selected_skills": selected,
        "missing_gaps": missing_gaps,
        "excluded_conflicts": excluded_conflicts,
        "budget_overflow": budget_overflow,
        "lockfile_preview": lockfile_preview,
    }


def format_text(report: Dict[str, Any]) -> str:
    """Render deterministic plain-text summary."""
    lines: List[str] = []
    mode_label = "DRY-RUN" if report.get("dry_run") else "RESOLVED"
    budgets = report.get("budgets", {})
    lines.append(
        f"STATUS: {mode_label} | SKILLS: {budgets.get('selected_skills', 0)}/{budgets.get('max_skills', 5)} "
        f"| TOKENS: {budgets.get('estimated_tokens', 0)}/{budgets.get('max_tokens', 10000)}"
    )
    if report.get("note"):
        lines.append(f"NOTE: {report['note']}")
    for entry in report.get("selected_skills", []):
        needs_csv = ", ".join(entry.get("matched_needs", []))
        sha_state = entry.get("digest_state", {}).get("skill_md_sha256", "missing")
        lines.append(
            f"  SKILL: {entry['id']} | v{entry['version']} | score={entry['score']} "
            f"| tokens={entry['token_estimate']} | sha256={sha_state} | needs=[{needs_csv}]"
        )
    for gap in report.get("missing_gaps", []):
        lines.append(
            f"  GAP: {gap['proposed_id']} | need='{gap['need']}' | ask_user_to_suggest={gap['ask_user_to_suggest']}"
        )
        lines.append(f"    PROMPT: {gap['consent_prompt']}")
    for overflow in report.get("budget_overflow", []):
        lines.append(f"  OVERFLOW: {overflow['id']} ({overflow['reason']})")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resolve a minimal, SHA-256-pinned skill stack from a local registry index.json."
    )
    parser.add_argument("--index", help="Local path to registry api/v1/index.json (required unless --dry-run).")
    parser.add_argument("--needs", required=True, help="Comma-separated project capability needs.")
    parser.add_argument("--max-skills", type=int, default=5, help="Maximum skills to select (default: 5).")
    parser.add_argument("--max-tokens", type=int, default=10000, help="Maximum cumulative estimated tokens (default: 10000).")
    parser.add_argument("--min-score", type=float, default=0.20, help="Minimum match score threshold (default: 0.20).")
    parser.add_argument("--dry-run", action="store_true", help="Read-only preview mode (no state written).")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format (default: text).")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    needs = normalize_need_list(args.needs)
    if not needs:
        err = {"error": "At least one non-empty capability need is required via --needs."}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    if args.max_skills < 1 or args.max_tokens < 1 or args.min_score < 0.0 or args.min_score > 1.0:
        err = {"error": "Invalid budget flags: require max_skills >= 1, max_tokens >= 1, and 0.0 <= min_score <= 1.0."}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    if not args.index:
        if args.dry_run:
            plan = {
                "schema_version": "1.0.0",
                "dry_run": True,
                "registry": "unspecified",
                "note": "No --index provided; showing dry-run resolution plan only.",
                "budgets": {
                    "max_skills": args.max_skills,
                    "max_tokens": args.max_tokens,
                    "min_score": args.min_score,
                    "selected_skills": 0,
                    "estimated_tokens": 0,
                },
                "needs": needs,
                "selected_skills": [],
                "missing_gaps": [],
                "lockfile_preview": {"schema_version": "1.0.0", "skills": {}},
            }
            if args.format == "json":
                print(json.dumps(plan, indent=2))
            else:
                print(format_text(plan))
            return 0
        err = {"error": "Missing required --index path (only optional with --dry-run)."}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    try:
        index_data = load_index(Path(args.index))
    except ValueError as exc:
        err = {"error": str(exc)}
        if args.format == "json":
            print(json.dumps(err, indent=2))
        else:
            print(f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    report = resolve_stack(
        index_data=index_data,
        needs=needs,
        max_skills=args.max_skills,
        max_tokens=args.max_tokens,
        min_score=args.min_score,
        dry_run=args.dry_run,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
