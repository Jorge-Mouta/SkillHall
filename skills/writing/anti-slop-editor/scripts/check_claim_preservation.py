#!/usr/bin/env python3
"""Read-only mechanical comparison of original and edited draft text."""

import argparse
import json
import re
from pathlib import Path


NUMERIC_LEXEME = re.compile(r"[+-]?\d+(?:[.,:/-]\d+)*(?:[%‰])?")


def check(data):
    if not isinstance(data, dict):
        return ["Expected an object with before, after and protected fields."]
    before = data.get("before")
    after = data.get("after")
    protected = data.get("protected")
    repetitions = data.get("removed_exact_repetitions", [])
    if not isinstance(before, str) or not before.strip() or not isinstance(after, str):
        return ["before must contain original text and after must be a string."]
    if not isinstance(protected, list) or any(not isinstance(s, str) or not s.strip() for s in protected):
        return ["protected must be a list of non-empty strings."]
    if not isinstance(repetitions, list) or any(not isinstance(s, str) or not s.strip() or s[-1] not in ".!?" for s in repetitions):
        return ["removed_exact_repetitions must list complete repeated sentences."]

    issues = []
    if len(set(protected)) != len(protected):
        issues.append("protected contains duplicate spans.")
    if len(set(repetitions)) != len(repetitions):
        issues.append("removed_exact_repetitions contains duplicate entries.")
    expected_text = before
    for sentence in repetitions:
        if expected_text.count(sentence) < 2 or after.count(sentence) != 1:
            issues.append(f"Exact repetition must occur at least twice originally and once after editing: {sentence!r}.")
            continue
        first_end = expected_text.index(sentence) + len(sentence)
        expected_text = expected_text[:first_end] + expected_text[first_end:].replace(sentence, "")
    if NUMERIC_LEXEME.findall(expected_text) != NUMERIC_LEXEME.findall(after):
        issues.append("Numeric lexeme sequence changed.")
    for span in protected:
        expected = expected_text.count(span)
        actual = after.count(span)
        if expected == 0:
            issues.append(f"Protected span absent from original: {span!r}.")
        elif actual != expected:
            issues.append(f"Protected span count changed for {span!r}: {expected} -> {actual}.")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--format", choices=("json",), default="json")
    parser.add_argument("--dry-run", action="store_true", help="Run the same read-only checks.")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "ERROR", "issues": [str(exc)]}, ensure_ascii=False))
        return 2
    issues = check(data)
    print(json.dumps({"status": "FAIL" if issues else "PASS", "issues": issues}, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
