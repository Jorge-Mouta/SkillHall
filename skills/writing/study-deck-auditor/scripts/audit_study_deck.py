#!/usr/bin/env python3
"""Deterministic offline auditor for spaced-repetition flashcard decks and quiz banks.

Supports .csv, .tsv, and .json decks using Python 3.10+ stdlib only.
No network access, no subprocess calls, no environment access.

Exit codes:
  0 = PASS (critical == 0) or --dry-run mode
  1 = FAIL (one or more CRITICAL findings in strict mode)
  2 = Usage, I/O, or parse error
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROMPT_KEYS = ("front", "question", "prompt", "text", "q")
ANSWER_KEYS = ("back", "answer", "a", "correct", "correct_answer")
ANSWER_INDEX_KEYS = ("answer_index", "correct_index")
OPTIONS_KEYS = ("options", "choices")
TAG_KEYS = ("tags", "tag", "topic", "source", "category")
TYPE_KEYS = ("type", "card_type", "note_type")

PLACEHOLDER_RE = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b|lorem\s+ipsum", re.IGNORECASE)
CLOZE_START_RE = re.compile(r"\{\{")
VALID_CLOZE_HEAD_RE = re.compile(r"^c([1-9]\d*)::")
WHITESPACE_RE = re.compile(r"\s+")


@dataclass
class Finding:
    severity: str
    code: str
    card: str
    evidence: str
    fix: str


def normalize_text(value: str) -> str:
    return WHITESPACE_RE.sub(" ", value.strip()).lower()


def word_count(value: str) -> int:
    cleaned = value.strip()
    return len(cleaned.split()) if cleaned else 0


def first_present(record: Dict[str, Any], keys: Tuple[str, ...]) -> Tuple[Optional[str], Any]:
    lowered = {str(k).strip().lower(): (k, v) for k, v in record.items()}
    for key in keys:
        if key in lowered:
            return lowered[key]
    return None, None


def stringify_scalar(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return str(val).lower()
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        return val
    return ""


def parse_options(raw_options: Any) -> Optional[List[str]]:
    if raw_options is None:
        return None
    if isinstance(raw_options, list):
        return [stringify_scalar(item).strip() for item in raw_options]
    if isinstance(raw_options, str):
        text = raw_options.strip()
        if not text:
            return []
        if "|" in text:
            return [part.strip() for part in text.split("|")]
        if ";" in text:
            return [part.strip() for part in text.split(";")]
        return [text]
    return []


def has_tags(raw_tags: Any) -> bool:
    if raw_tags is None:
        return False
    if isinstance(raw_tags, list):
        return any(stringify_scalar(item).strip() for item in raw_tags)
    if isinstance(raw_tags, str):
        return bool(raw_tags.strip())
    return False


def check_cloze_syntax(text: str) -> Tuple[bool, List[str]]:
    """Return (has_cloze_markup, list_of_error_descriptions)."""
    errors: List[str] = []
    if "{{" not in text and "}}" not in text and "{{c" not in text:
        return False, errors

    has_cloze = "{{c" in text or "}}" in text or "{{" in text
    i = 0
    n = len(text)
    in_cloze = False
    open_pos = 0
    saw_cloze_token = False

    while i < n:
        if text.startswith("{{", i):
            if in_cloze:
                errors.append(f"Nested '{{{{' inside cloze at offset {i}")
                i += 2
                continue
            in_cloze = True
            open_pos = i
            saw_cloze_token = True
            i += 2
            continue
        if text.startswith("}}", i):
            if not in_cloze:
                errors.append(f"Unmatched closing '}}}}' at offset {i}")
                i += 2
                continue
            inner = text[open_pos + 2 : i]
            m = VALID_CLOZE_HEAD_RE.match(inner)
            if not m:
                errors.append(f"Invalid cloze header in '{{{{{inner}}}}}' (expected '{{{{c<positive-int>::answer}}}}')")
            else:
                remainder = inner[m.end() :]
                parts = remainder.split("::", 1)
                answer_part = parts[0].strip()
                if not answer_part:
                    errors.append(f"Empty cloze deletion body in '{{{{{inner}}}}}'")
            in_cloze = False
            i += 2
            continue
        i += 1

    if in_cloze:
        snippet = text[open_pos : min(n, open_pos + 40)]
        errors.append(f"Unclosed cloze opening starting with '{snippet}'")

    return (saw_cloze_token or has_cloze), errors


def load_deck(path: Path) -> List[Dict[str, Any]]:
    suffix = path.suffix.lower()
    raw_text = path.read_text(encoding="utf-8-sig")
    if suffix == ".json":
        payload = json.loads(raw_text)
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            items = None
            for wrapper_key in ("cards", "items", "questions", "flashcards"):
                if isinstance(payload.get(wrapper_key), list):
                    items = payload[wrapper_key]
                    break
            if items is None:
                raise ValueError("JSON deck must be a list of cards or an object with a cards/items/questions/flashcards list.")
        else:
            raise ValueError("JSON deck root must be an array or object.")
        if not all(isinstance(item, dict) for item in items):
            raise ValueError("Every entry in the JSON deck must be an object.")
        return items

    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        rows = [row for row in csv.reader(raw_text.splitlines(), delimiter=delimiter) if any(cell.strip() for cell in row)]
        if not rows:
            return []
        first_lower = [c.strip().lower() for c in rows[0]]
        known_headers = set(PROMPT_KEYS + ANSWER_KEYS + ANSWER_INDEX_KEYS + OPTIONS_KEYS + TAG_KEYS + TYPE_KEYS + ("id", "extra"))
        if any(cell in known_headers for cell in first_lower):
            headers = [c.strip() for c in rows[0]]
            cards: List[Dict[str, Any]] = []
            for row in rows[1:]:
                card: Dict[str, Any] = {}
                for idx, header in enumerate(headers):
                    card[header] = row[idx] if idx < len(row) else ""
                cards.append(card)
            return cards
        # Headerless Anki-style positional export: front, back[, tags]
        cards = []
        for row in rows:
            card = {"front": row[0] if len(row) > 0 else "", "back": row[1] if len(row) > 1 else ""}
            if len(row) > 2:
                card["tags"] = row[2]
            cards.append(card)
        return cards

    raise ValueError(f"Unsupported deck extension {suffix!r}; expected .csv, .tsv, or .json.")


def audit_deck(cards: List[Dict[str, Any]], max_answer_words: int = 45) -> Dict[str, Any]:
    findings: List[Finding] = []
    seen_prompts: Dict[str, str] = {}

    for idx, card in enumerate(cards, start=1):
        card_id = stringify_scalar(card.get("id")).strip() or f"#{idx}"

        prompt_key, prompt_raw = first_present(card, PROMPT_KEYS)
        answer_key, answer_raw = first_present(card, ANSWER_KEYS)
        _, answer_idx_raw = first_present(card, ANSWER_INDEX_KEYS)
        options_key, options_raw = first_present(card, OPTIONS_KEYS)
        _, tags_raw = first_present(card, TAG_KEYS)
        _, type_raw = first_present(card, TYPE_KEYS)

        prompt = stringify_scalar(prompt_raw).strip()
        answer = stringify_scalar(answer_raw).strip()
        card_type = stringify_scalar(type_raw).strip().lower()
        options = parse_options(options_raw) if options_key is not None else None

        # 1. Empty prompt check
        if not prompt:
            findings.append(Finding(
                severity="CRITICAL",
                code="EMPTY_PROMPT",
                card=card_id,
                evidence=f"Field '{prompt_key or 'front/question'}' is empty or missing.",
                fix="Populate the prompt/question text or remove the incomplete row after confirmation.",
            ))
        else:
            norm_prompt = normalize_text(prompt)
            if norm_prompt in seen_prompts:
                findings.append(Finding(
                    severity="MODERATE",
                    code="DUPLICATE_PROMPT",
                    card=card_id,
                    evidence=f"Exact duplicate prompt matching card {seen_prompts[norm_prompt]}.",
                    fix="Consolidate duplicate cards after checking whether their answers agree or conflict.",
                ))
            else:
                seen_prompts[norm_prompt] = card_id

        # 2. Cloze syntax check (runs on prompt and answer)
        prompt_has_cloze, prompt_cloze_errs = check_cloze_syntax(prompt)
        for err in prompt_cloze_errs:
            findings.append(Finding(
                severity="CRITICAL",
                code="MALFORMED_CLOZE",
                card=card_id,
                evidence=err,
                fix="Fix cloze syntax to valid '{{c1::answer}}' or '{{c1::answer::hint}}' form.",
            ))

        _, answer_cloze_errs = check_cloze_syntax(answer)
        for err in answer_cloze_errs:
            findings.append(Finding(
                severity="CRITICAL",
                code="MALFORMED_CLOZE",
                card=card_id,
                evidence=f"In answer field: {err}",
                fix="Fix cloze syntax or remove stray braces from the answer field.",
            ))

        is_cloze_card = (card_type == "cloze") or (prompt_has_cloze and answer_key is None)

        # 3. MCQ validation
        if options is not None:
            non_empty_opts = [opt for opt in options if opt]
            if len(non_empty_opts) < 2:
                findings.append(Finding(
                    severity="CRITICAL",
                    code="MCQ_TOO_FEW_OPTIONS",
                    card=card_id,
                    evidence=f"MCQ provides {len(non_empty_opts)} non-empty option(s); minimum is 2.",
                    fix="Provide at least 2 distinct non-empty answer options.",
                ))
            seen_opts: set[str] = set()
            for opt in non_empty_opts:
                norm_opt = normalize_text(opt)
                if norm_opt in seen_opts:
                    findings.append(Finding(
                        severity="MODERATE",
                        code="MCQ_DUPLICATE_OPTIONS",
                        card=card_id,
                        evidence=f"Duplicate option text: {opt!r}.",
                        fix="Replace duplicate option with a distinct, plausible distractor.",
                    ))
                seen_opts.add(norm_opt)

            # Resolve answer via answer_index or answer
            valid_answer = False
            if isinstance(answer_idx_raw, int) and not isinstance(answer_idx_raw, bool):
                valid_answer = 0 <= answer_idx_raw < len(options) and bool(options[answer_idx_raw].strip())
            elif isinstance(answer_raw, int) and not isinstance(answer_raw, bool):
                valid_answer = 0 <= answer_raw < len(options) and bool(options[answer_raw].strip())
            elif answer:
                valid_answer = any(opt == answer for opt in non_empty_opts) or any(
                    normalize_text(opt) == normalize_text(answer) for opt in non_empty_opts
                )

            if not valid_answer:
                findings.append(Finding(
                    severity="CRITICAL",
                    code="MCQ_INVALID_ANSWER",
                    card=card_id,
                    evidence=f"Answer {answer_raw if answer_raw is not None else answer_idx_raw!r} does not match any valid option in {options!r}.",
                    fix="Set answer to an exact option string or valid 0-based answer_index.",
                ))
        elif not is_cloze_card:
            # 4. Empty answer check for standard Q&A cards
            if not answer:
                findings.append(Finding(
                    severity="CRITICAL",
                    code="EMPTY_ANSWER",
                    card=card_id,
                    evidence=f"Field '{answer_key or 'back/answer'}' is empty or missing.",
                    fix="Provide a concise, source-verified answer or escalate if the fact is unavailable.",
                ))

        # 5. Bloated answer / atomicity check
        if answer:
            wc = word_count(answer)
            if wc > max_answer_words:
                findings.append(Finding(
                    severity="MODERATE",
                    code="BLOATED_ANSWER",
                    card=card_id,
                    evidence=f"Answer has {wc} words (exceeds --max-answer-words={max_answer_words}).",
                    fix="Split this compound answer into focused, atomic single-fact cards.",
                ))

        # 6. Placeholder text check
        combined_fields = [("prompt", prompt), ("answer", answer)]
        if options:
            for opt_i, opt in enumerate(options):
                combined_fields.append((f"option[{opt_i}]", opt))
        for field_name, field_val in combined_fields:
            match = PLACEHOLDER_RE.search(field_val)
            if match:
                findings.append(Finding(
                    severity="CRITICAL",
                    code="PLACEHOLDER_TEXT",
                    card=card_id,
                    evidence=f"Placeholder token {match.group(0)!r} found in {field_name}.",
                    fix="Replace placeholder text with verified study content before importing.",
                ))

        # 7. Missing tags / topic / source metadata
        if not has_tags(tags_raw):
            findings.append(Finding(
                severity="MINOR",
                code="MISSING_TAGS",
                card=card_id,
                evidence="Card has no tags, topic, or source metadata.",
                fix="Add at least one topic or source tag for filtering and provenance.",
            ))

    counts = {
        "cards": len(cards),
        "critical": sum(1 for f in findings if f.severity == "CRITICAL"),
        "moderate": sum(1 for f in findings if f.severity == "MODERATE"),
        "minor": sum(1 for f in findings if f.severity == "MINOR"),
        "max_answer_words": max_answer_words,
    }
    if counts["critical"] > 0:
        verdict = "BLOCKED"
    elif counts["moderate"] > 0 or counts["minor"] > 0:
        verdict = "NEEDS-REPAIR"
    else:
        verdict = "READY"

    return {
        "verdict": verdict,
        "counts": counts,
        "findings": [asdict(f) for f in findings],
    }


def render_text(report: Dict[str, Any], target: str, dry_run: bool) -> str:
    c = report["counts"]
    lines = [
        f"Study Deck Audit - {target}",
        f"Verdict: {report['verdict']} | Dry-run: {dry_run}",
        f"Counts: cards={c['cards']} | critical={c['critical']} | moderate={c['moderate']} | minor={c['minor']} | max_answer_words={c['max_answer_words']}",
    ]
    if not report["findings"]:
        lines.append("Findings: None")
    else:
        lines.append("Findings:")
        for f in report["findings"]:
            lines.append(f"  [{f['severity']}] {f['code']} (card {f['card']}): {f['evidence']} -> {f['fix']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit spaced-repetition flashcard decks and quiz banks offline.")
    parser.add_argument("target", help="Path to .csv, .tsv, or .json flashcard/quiz deck file.")
    parser.add_argument("--max-answer-words", type=int, default=45, help="Maximum words allowed per card answer (default: 45).")
    parser.add_argument("--format", choices=("json", "text"), default="text", help="Output format (default: text).")
    parser.add_argument("--dry-run", action="store_true", help="Always exit 0 after emitting audit findings.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.max_answer_words < 1:
        print("Error: --max-answer-words must be >= 1.", file=sys.stderr)
        return 2

    target_path = Path(args.target)
    if not target_path.is_file():
        msg = f"Target deck file not found: {target_path}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"Error: {msg}", file=sys.stderr)
        return 2

    try:
        cards = load_deck(target_path)
    except Exception as exc:
        msg = f"Failed to parse deck {target_path}: {exc}"
        if args.format == "json":
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"Error: {msg}", file=sys.stderr)
        return 2

    report = audit_deck(cards, max_answer_words=args.max_answer_words)
    report["target"] = str(target_path)
    report["dry_run"] = bool(args.dry_run)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report, str(target_path), bool(args.dry_run)))

    if args.dry_run:
        return 0
    return 1 if report["counts"]["critical"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
