#!/usr/bin/env python3
"""Deterministic, offline, read-only email deliverability auditor.

Python 3.10+ stdlib only. Never modifies files, reads secrets, or makes network calls.

Supports:
  - DNS record exports (.json, .txt, .zone, .yaml, .yml)
  - HTML email templates (.html, .htm)

Checks:
  - Missing SPF record when auditing DNS exports (CRITICAL)
  - Multiple v=spf1 records in a single DNS export (CRITICAL)
  - Permissive SPF +all or bare all mechanism (CRITICAL)
  - SPF DNS lookup count > 10 mechanisms (CRITICAL)
  - SPF neutral ?all or deprecated ptr mechanism (MODERATE)
  - Missing DMARC record when auditing DNS exports (CRITICAL)
  - DMARC p=none without rua= reporting (CRITICAL)
  - DMARC p=none with rua= monitor-only (MODERATE)
  - DMARC p=quarantine/p=reject without rua= (MINOR)
  - Missing DKIM selector configuration or empty/revoked p= key (MODERATE)
  - HTML email blocked tags: <script>, <iframe>, <form> (CRITICAL)
  - Marketing HTML missing visible unsubscribe link (MODERATE)
  - Marketing metadata missing List-Unsubscribe header (MODERATE)
  - Marketing metadata missing List-Unsubscribe-Post header (MINOR)
  - Image-only HTML email without text fallback (MODERATE)
  - <img> missing alt, width, or height attribute (MINOR)
  - Spam-trigger subject line patterns (MODERATE)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing target
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

DNS_EXTENSIONS = {".json", ".txt", ".zone", ".yaml", ".yml"}
HTML_EXTENSIONS = {".html", ".htm"}
SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
BLOCKED_HTML_TAGS = {"script", "iframe", "form"}
IGNORED_TEXT_TAGS = {"script", "style", "head", "title", "meta", "noscript"}

SPF_LOOKUP_PREFIXES = ("include:", "exists:", "redirect=")
SPF_LOOKUP_BARE = {"a", "mx", "ptr"}
SPF_LOOKUP_COLON = ("a:", "mx:", "ptr:", "a/", "mx/")

MARKETING_HINTS = (
    "newsletter",
    "campaign",
    "promo",
    "promotional",
    "marketing",
    "digest",
    "broadcast",
    "announcement",
    "offer",
    "weekly",
    "monthly",
)

TRANSACTIONAL_HINTS = (
    "transactional",
    "receipt",
    "invoice",
    "password",
    "reset",
    "verify",
    "verification",
    "otp",
    "mfa",
    "security",
    "welcome-auth",
    "order-confirm",
)

SPAM_TRIGGER_PHRASES = (
    "act now",
    "free money",
    "100% guaranteed",
    "urgent winner",
    "click here immediately",
    "wire transfer",
    "risk-free",
    "limited time only",
    "double your income",
    "no obligation",
    "congratulations you won",
    "claim your prize",
)

SPAM_FROM_DOMAINS = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    evidence: str
    recommendation: str


class EmailHTMLInspector(HTMLParser):
    """Lightweight stdlib HTML parser for email deliverability checks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocked_tags: List[str] = []
        self.images: List[Dict[str, str | None]] = []
        self.has_unsubscribe_link = False
        self.in_anchor = False
        self.anchor_href = ""
        self.anchor_text_parts: List[str] = []
        self.in_title = False
        self.title_parts: List[str] = []
        self.ignored_depth = 0
        self.visible_text_parts: List[str] = []
        self.meta_subject = ""

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): v for k, v in attrs if k}

        if t in BLOCKED_HTML_TAGS:
            self.blocked_tags.append(t)

        if t in IGNORED_TEXT_TAGS:
            self.ignored_depth += 1

        if t == "title":
            self.in_title = True

        if t == "meta":
            name = (attr_map.get("name") or "").lower()
            if name == "subject":
                self.meta_subject = (attr_map.get("content") or "").strip()

        if t == "img":
            self.images.append(
                {
                    "src": attr_map.get("src"),
                    "alt": attr_map.get("alt"),
                    "width": attr_map.get("width"),
                    "height": attr_map.get("height"),
                }
            )

        if t == "a":
            self.in_anchor = True
            self.anchor_href = (attr_map.get("href") or "").lower()
            self.anchor_text_parts = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in IGNORED_TEXT_TAGS and self.ignored_depth > 0:
            self.ignored_depth -= 1
        if t == "title":
            self.in_title = False
        if t == "a" and self.in_anchor:
            anchor_text = " ".join(self.anchor_text_parts).lower()
            if (
                "unsubscribe" in self.anchor_href
                or "unsubscribe" in anchor_text
                or "opt-out" in self.anchor_href
                or "opt out" in anchor_text
                or "manage preferences" in anchor_text
            ):
                self.has_unsubscribe_link = True
            self.in_anchor = False
            self.anchor_href = ""
            self.anchor_text_parts = []

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if not stripped:
            return
        if self.in_title:
            self.title_parts.append(stripped)
        if self.in_anchor:
            self.anchor_text_parts.append(stripped)
        if self.ignored_depth == 0:
            self.visible_text_parts.append(stripped)

    @property
    def visible_text(self) -> str:
        return " ".join(self.visible_text_parts)

    @property
    def title_text(self) -> str:
        return " ".join(self.title_parts)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline email deliverability auditor for DNS exports and HTML templates."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target file or directory containing DNS exports and/or HTML email templates.",
    )
    parser.add_argument(
        "--message-type",
        choices=("auto", "transactional", "marketing"),
        default="auto",
        help="Message classification for unsubscribe enforcement (default: auto).",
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
    return parser.parse_args(argv)


def flatten_strings(obj: object) -> List[str]:
    results: List[str] = []
    if isinstance(obj, str):
        results.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            results.extend(flatten_strings(item))
    elif isinstance(obj, dict):
        for key, val in obj.items():
            if isinstance(key, str):
                results.append(key)
            results.extend(flatten_strings(val))
    return results


def infer_message_type(path_str: str, content_hint: str, configured: str) -> str:
    if configured in ("marketing", "transactional"):
        return configured
    combined = f"{path_str} {content_hint}".lower()
    if any(tok in combined for tok in ("newsletter", "marketing", "campaign", "promo")):
        return "marketing"
    if any(tok in combined for tok in TRANSACTIONAL_HINTS):
        return "transactional"
    if any(tok in combined for tok in MARKETING_HINTS):
        return "marketing"
    return "marketing" if "unsubscribe" in combined else "unknown"


def check_subject_spam_triggers(subject: str, rel_path: str, findings: List[Finding]) -> None:
    if not subject or len(subject.strip()) < 3:
        return
    clean = subject.strip()
    low = clean.lower()
    reasons: List[str] = []

    matched_phrases = [p for p in SPAM_TRIGGER_PHRASES if p in low]
    if matched_phrases:
        reasons.append(f"spam phrase(s): {', '.join(matched_phrases[:3])}")

    if "!!!" in clean or "$$$" in clean:
        reasons.append("repeated exclamation or currency symbols")

    alpha_chars = [ch for ch in clean if ch.isalpha()]
    if len(alpha_chars) >= 10:
        upper_ratio = sum(1 for ch in alpha_chars if ch.isupper()) / len(alpha_chars)
        if upper_ratio >= 0.7:
            reasons.append("excessive ALL-CAPS text")

    if reasons:
        findings.append(
            Finding(
                severity="MODERATE",
                code="SPAM_TRIGGER_SUBJECT",
                path=rel_path,
                evidence=f"Subject '{clean[:80]}' flagged for {'; '.join(reasons)}.",
                recommendation="Rewrite subject as concise, neutral sentence case without bait phrasing.",
            )
        )


def count_spf_lookups(record: str) -> Tuple[int, List[str], bool]:
    """Return (lookup_count, lookup_tokens, has_ptr)."""
    tokens = record.strip().split()
    count = 0
    matched: List[str] = []
    has_ptr = False
    for raw_tok in tokens:
        tok = raw_tok.lower().lstrip("+-~?")
        if tok == "v=spf1":
            continue
        if tok == "ptr" or tok.startswith("ptr:"):
            has_ptr = True
            count += 1
            matched.append(raw_tok)
        elif tok in SPF_LOOKUP_BARE or tok.startswith(SPF_LOOKUP_COLON) or tok.startswith(SPF_LOOKUP_PREFIXES):
            count += 1
            matched.append(raw_tok)
    return count, matched, has_ptr


def check_spf_records(spf_records: List[str], rel_path: str, findings: List[Finding]) -> None:
    if not spf_records:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_SPF",
                path=rel_path,
                evidence="No v=spf1 SPF record found in DNS export.",
                recommendation="Publish a single v=spf1 TXT record authorizing legitimate senders ending with ~all or -all.",
            )
        )
        return

    if len(spf_records) > 1:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MULTIPLE_SPF_RECORDS",
                path=rel_path,
                evidence=f"Found {len(spf_records)} v=spf1 records; RFC 7208 permits only one per domain.",
                recommendation="Merge all authorized senders into a single v=spf1 TXT record.",
            )
        )

    for rec in spf_records:
        tokens = [t.lower() for t in rec.strip().split()]
        if "+all" in tokens or "all" in tokens:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SPF_PERMISSIVE_ALL",
                    path=rel_path,
                    evidence=f"SPF record permits any sender via +all/bare all: '{rec[:120]}'.",
                    recommendation="Replace '+all' or bare 'all' with '~all' (softfail) or '-all' (hardfail).",
                )
            )
        elif "?all" in tokens:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SPF_NEUTRAL_ALL",
                    path=rel_path,
                    evidence=f"SPF record ends with neutral '?all': '{rec[:120]}'.",
                    recommendation="Tighten '?all' to '~all' during validation and '-all' once aligned.",
                )
            )

        lookup_count, lookup_tokens, has_ptr = count_spf_lookups(rec)
        if lookup_count > 10:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="SPF_LOOKUP_LIMIT_EXCEEDED",
                    path=rel_path,
                    evidence=(
                        f"SPF record uses {lookup_count} DNS lookup mechanisms (limit is 10): "
                        f"{', '.join(lookup_tokens[:12])}."
                    ),
                    recommendation="Flatten or consolidate obsolete include/a/mx/ptr entries so lookups stay <= 10.",
                )
            )
        if has_ptr:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="SPF_DEPRECATED_PTR",
                    path=rel_path,
                    evidence="SPF record uses deprecated 'ptr' mechanism.",
                    recommendation="Remove 'ptr' and replace with explicit ip4/ip6 ranges or verified include targets.",
                )
            )


def check_dmarc_records(dmarc_records: List[str], rel_path: str, findings: List[Finding]) -> None:
    if not dmarc_records:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="MISSING_DMARC",
                path=rel_path,
                evidence="No v=DMARC1 DMARC record found in DNS export.",
                recommendation="Publish _dmarc TXT record starting with 'v=DMARC1; p=none; rua=mailto:dmarc@example.com;'.",
            )
        )
        return

    for rec in dmarc_records:
        low = rec.lower()
        p_match = re.search(r"\bp\s*=\s*(none|quarantine|reject)\b", low)
        policy = p_match.group(1) if p_match else ""
        has_rua = re.search(r"\brua\s*=\s*mailto:", low) is not None or re.search(r"\brua\s*=\s*[^;\s]+", low) is not None

        if policy == "none" and not has_rua:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DMARC_NONE_NO_RUA",
                    path=rel_path,
                    evidence=f"DMARC record uses p=none without rua= reporting address: '{rec[:120]}'.",
                    recommendation="Add rua=mailto:<address> immediately to collect aggregate telemetry before enforcing policy.",
                )
            )
        elif policy == "none" and has_rua:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DMARC_MONITOR_ONLY",
                    path=rel_path,
                    evidence="DMARC record is in monitor-only mode (p=none with rua=).",
                    recommendation="After verifying aligned SPF/DKIM traffic, ramp up to p=quarantine and then p=reject.",
                )
            )
        elif policy in ("quarantine", "reject") and not has_rua:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="DMARC_MISSING_RUA",
                    path=rel_path,
                    evidence=f"DMARC record enforces p={policy} without rua= aggregate reporting.",
                    recommendation="Add rua=mailto:<address> to retain visibility into authentication regressions.",
                )
            )
        elif not policy:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="DMARC_MISSING_POLICY",
                    path=rel_path,
                    evidence=f"DMARC record lacks a valid p= tag: '{rec[:120]}'.",
                    recommendation="Set p=none (with rua=), p=quarantine, or p=reject in the DMARC TXT record.",
                )
            )


def extract_dkim_values(strings: Sequence[str], raw_json: object | None) -> Tuple[bool, List[str]]:
    dkim_records: List[str] = []
    has_selector = False

    if isinstance(raw_json, dict):
        for key, val in raw_json.items():
            lk = key.lower()
            if "dkim" in lk or "_domainkey" in lk:
                if val:
                    has_selector = True
                    if isinstance(val, str):
                        dkim_records.append(val)
                    elif isinstance(val, list):
                        dkim_records.extend(s for s in val if isinstance(s, str))
                    elif isinstance(val, dict):
                        for nested in flatten_strings(val):
                            dkim_records.append(nested)

    for text in strings:
        low = text.lower()
        if "v=dkim1" in low or "._domainkey" in low:
            has_selector = True
            if "v=dkim1" in low:
                dkim_records.append(text)

    return has_selector, dkim_records


def check_dkim_records(
    has_selector: bool,
    dkim_records: List[str],
    rel_path: str,
    findings: List[Finding],
) -> None:
    if not has_selector:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_DKIM_SELECTOR",
                path=rel_path,
                evidence="No DKIM selector configuration (v=DKIM1 or ._domainkey) found in DNS export.",
                recommendation="Configure at least one active 2048-bit DKIM selector per sending provider.",
            )
        )
        return

    for rec in dkim_records:
        if "v=dkim1" not in rec.lower():
            continue
        p_match = re.search(r"\bp\s*=\s*([^;\s]*)", rec, re.IGNORECASE)
        if not p_match or p_match.group(1).strip() == "":
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="DKIM_EMPTY_OR_REVOKED_KEY",
                    path=rel_path,
                    evidence="DKIM record has an empty or missing p= public key (revoked selector).",
                    recommendation="Publish a valid non-empty public key or retire the unused selector reference.",
                )
            )


def check_metadata_headers(
    raw_json: object | None,
    raw_text: str,
    rel_path: str,
    message_type: str,
    findings: List[Finding],
) -> None:
    headers_lower: Dict[str, str] = {}
    subject = ""
    from_val = ""
    inferred_type = message_type

    if isinstance(raw_json, dict):
        if isinstance(raw_json.get("message_type"), str):
            inferred_type = infer_message_type(rel_path, raw_json["message_type"], message_type)
        if isinstance(raw_json.get("subject"), str):
            subject = raw_json["subject"]
        if isinstance(raw_json.get("from"), str):
            from_val = raw_json["from"]
        hdrs = raw_json.get("headers")
        if isinstance(hdrs, dict):
            for k, v in hdrs.items():
                headers_lower[str(k).lower()] = str(v)
        elif isinstance(hdrs, list):
            for item in hdrs:
                if isinstance(item, str) and ":" in item:
                    hk, hv = item.split(":", 1)
                    headers_lower[hk.strip().lower()] = hv.strip()
        # Allow top-level header keys too
        for k, v in raw_json.items():
            lk = str(k).lower()
            if lk in ("list-unsubscribe", "list-unsubscribe-post", "subject", "from"):
                headers_lower.setdefault(lk, str(v))
    else:
        for line in raw_text.splitlines():
            if ":" in line:
                hk, hv = line.split(":", 1)
                lk = hk.strip().lower()
                if lk in ("list-unsubscribe", "list-unsubscribe-post", "subject", "from"):
                    headers_lower[lk] = hv.strip()

    if not subject:
        subject = headers_lower.get("subject", "")
    if not from_val:
        from_val = headers_lower.get("from", "")

    if subject:
        check_subject_spam_triggers(subject, rel_path, findings)

    if from_val:
        for free_dom in SPAM_FROM_DOMAINS:
            if f"@{free_dom}" in from_val.lower() and inferred_type == "marketing":
                findings.append(
                    Finding(
                        severity="MINOR",
                        code="SUSPICIOUS_SENDER_HEADER",
                        path=rel_path,
                        evidence=f"Marketing From header uses consumer domain '{free_dom}'.",
                        recommendation="Send authenticated campaigns from a dedicated custom domain aligned with SPF/DKIM.",
                    )
                )
                break

    has_header_context = bool(headers_lower) or (isinstance(raw_json, dict) and "headers" in raw_json)
    if inferred_type == "marketing" and (has_header_context or (isinstance(raw_json, dict) and "message_type" in raw_json)):
        if "list-unsubscribe" not in headers_lower:
            findings.append(
                Finding(
                    severity="MODERATE",
                    code="MISSING_LIST_UNSUBSCRIBE",
                    path=rel_path,
                    evidence="Marketing email metadata is missing the List-Unsubscribe header.",
                    recommendation="Add List-Unsubscribe (HTTPS URL and/or mailto:) for mailbox-provider compliance.",
                )
            )
        elif "list-unsubscribe-post" not in headers_lower:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="MISSING_ONE_CLICK_UNSUBSCRIBE",
                    path=rel_path,
                    evidence="List-Unsubscribe is present without List-Unsubscribe-Post one-click header.",
                    recommendation="Add 'List-Unsubscribe-Post: List-Unsubscribe=One-Click' alongside HTTPS unsubscribe URL.",
                )
            )


def extract_spf_and_dmarc(strings: Sequence[str]) -> Tuple[List[str], List[str]]:
    spf_records: List[str] = []
    dmarc_records: List[str] = []
    seen_spf: set[str] = set()
    seen_dmarc: set[str] = set()

    for raw in strings:
        for line in raw.splitlines():
            # Extract quoted TXT chunks if present (zone file style)
            quoted = re.findall(r'"([^"]+)"', line)
            candidates = quoted if quoted else [line]
            for cand in candidates:
                cleaned = cand.strip().strip('"').strip("'")
                if re.search(r"(?i)\bv=spf1\b", cleaned):
                    match = re.search(r"(?i)(v=spf1[^\"]*)", cleaned)
                    val = match.group(1).strip() if match else cleaned
                    if val not in seen_spf:
                        seen_spf.add(val)
                        spf_records.append(val)
                if re.search(r"(?i)\bv=dmarc1\b", cleaned):
                    match = re.search(r"(?i)(v=dmarc1[^\"]*)", cleaned)
                    val = match.group(1).strip() if match else cleaned
                    if val not in seen_dmarc:
                        seen_dmarc.add(val)
                        dmarc_records.append(val)

    return spf_records, dmarc_records


def looks_like_dns_file(path: Path, raw_text: str, raw_json: object | None) -> bool:
    name_low = path.name.lower()
    if any(tok in name_low for tok in ("dns", "spf", "dmarc", "dkim", "zone")):
        return True
    if path.suffix.lower() == ".zone":
        return True
    low = raw_text.lower()
    if any(tok in low for tok in ("v=spf1", "v=dmarc1", "v=dkim1", "._domainkey", "txt ")):
        return True
    if isinstance(raw_json, dict):
        keys_low = {str(k).lower() for k in raw_json.keys()}
        if keys_low & {"spf", "dkim", "dmarc", "records", "dns", "txt_records"}:
            return True
    return False


def audit_dns_file(
    path: Path,
    rel_path: str,
    message_type: str,
    findings: List[Finding],
) -> None:
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNREADABLE_FILE",
                path=rel_path,
                evidence=str(exc),
                recommendation="Verify file permissions and encoding before re-running.",
            )
        )
        return

    raw_json: object | None = None
    if path.suffix.lower() == ".json":
        try:
            raw_json = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            findings.append(
                Finding(
                    severity="CRITICAL",
                    code="INVALID_JSON",
                    path=rel_path,
                    evidence=f"Failed to parse JSON DNS export: {exc}",
                    recommendation="Fix JSON syntax before running deliverability checks.",
                )
            )
            return

    strings = flatten_strings(raw_json) if raw_json is not None else [raw_text]
    if looks_like_dns_file(path, raw_text, raw_json):
        spf_records, dmarc_records = extract_spf_and_dmarc(strings)
        has_dkim_selector, dkim_records = extract_dkim_values(strings, raw_json)
        check_spf_records(spf_records, rel_path, findings)
        check_dmarc_records(dmarc_records, rel_path, findings)
        check_dkim_records(has_dkim_selector, dkim_records, rel_path, findings)

    check_metadata_headers(raw_json, raw_text, rel_path, message_type, findings)


def audit_html_file(
    path: Path,
    rel_path: str,
    message_type: str,
    findings: List[Finding],
) -> None:
    try:
        raw_html = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        findings.append(
            Finding(
                severity="CRITICAL",
                code="UNREADABLE_FILE",
                path=rel_path,
                evidence=str(exc),
                recommendation="Verify file permissions and encoding before re-running.",
            )
        )
        return

    inspector = EmailHTMLInspector()
    inspector.feed(raw_html)
    inspector.close()

    inferred_type = infer_message_type(rel_path, raw_html[:500], message_type)

    if inspector.blocked_tags:
        unique_tags = sorted(set(inspector.blocked_tags))
        findings.append(
            Finding(
                severity="CRITICAL",
                code="HTML_BLOCKED_TAG",
                path=rel_path,
                evidence=f"Blocked email HTML tag(s) found: {', '.join(f'<{t}>' for t in unique_tags)}.",
                recommendation="Remove <script>, <iframe>, and <form> elements; link to hosted web pages instead.",
            )
        )

    subject = inspector.meta_subject or inspector.title_text
    if subject:
        check_subject_spam_triggers(subject, rel_path, findings)

    if inferred_type == "marketing" and not inspector.has_unsubscribe_link:
        findings.append(
            Finding(
                severity="MODERATE",
                code="MISSING_UNSUBSCRIBE_LINK",
                path=rel_path,
                evidence="Marketing HTML template lacks a visible unsubscribe or preferences link.",
                recommendation="Add a clear '<a href=\"...\">Unsubscribe</a>' link in the email footer.",
            )
        )

    visible_text = inspector.visible_text
    has_plain_fallback = path.with_suffix(".txt").is_file()
    if inspector.images and len(visible_text) < 40 and not has_plain_fallback:
        findings.append(
            Finding(
                severity="MODERATE",
                code="IMAGE_ONLY_HTML_EMAIL",
                path=rel_path,
                evidence=(
                    f"Template contains {len(inspector.images)} image(s) with only "
                    f"{len(visible_text)} visible text character(s) and no sibling .txt fallback."
                ),
                recommendation="Add meaningful HTML body copy and provide a matching plain-text MIME part.",
            )
        )

    for idx, img in enumerate(inspector.images, start=1):
        src = (img.get("src") or f"image-{idx}")[:60]
        if img.get("alt") is None:
            findings.append(
                Finding(
                    severity="MINOR",
                    code="IMG_MISSING_ALT",
                    path=rel_path,
                    evidence=f"<img> #{idx} ({src}) is missing an alt attribute.",
                    recommendation="Add descriptive alt text (or alt=\"\" for purely decorative images).",
                )
            )
        if not img.get("width") or not img.get("height"):
            missing_dims = [dim for dim in ("width", "height") if not img.get(dim)]
            findings.append(
                Finding(
                    severity="MINOR",
                    code="IMG_MISSING_DIMENSIONS",
                    path=rel_path,
                    evidence=f"<img> #{idx} ({src}) is missing {', '.join(missing_dims)} attribute(s).",
                    recommendation="Specify explicit numeric width and height attributes to stabilize rendering.",
                )
            )


def collect_target_files(target: Path) -> Tuple[List[Path], List[Path], Path]:
    if target.is_file():
        ext = target.suffix.lower()
        dns_files = [target] if ext in DNS_EXTENSIONS else []
        html_files = [target] if ext in HTML_EXTENSIONS else []
        return dns_files, html_files, target.parent

    dns_files: List[Path] = []
    html_files: List[Path] = []
    for item in sorted(target.rglob("*")):
        if not item.is_file():
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in item.relative_to(target).parts):
            continue
        ext = item.suffix.lower()
        if ext in DNS_EXTENSIONS:
            dns_files.append(item)
        elif ext in HTML_EXTENSIONS:
            html_files.append(item)
    return dns_files, html_files, target


def run_audit(target: Path, message_type: str, dry_run: bool) -> Dict[str, object]:
    dns_files, html_files, base_dir = collect_target_files(target)
    findings: List[Finding] = []

    for fpath in dns_files:
        rel = fpath.relative_to(base_dir).as_posix()
        audit_dns_file(fpath, rel, message_type, findings)

    for fpath in html_files:
        rel = fpath.relative_to(base_dir).as_posix()
        audit_html_file(fpath, rel, message_type, findings)

    findings.sort(key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.code, item.path))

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
        "target": target.as_posix(),
        "message_type": message_type,
        "summary": {
            "files_scanned": len(dns_files) + len(html_files),
            "dns_files": len(dns_files),
            "html_files": len(html_files),
            "total_findings": len(findings),
            "critical": counts["CRITICAL"],
            "moderate": counts["MODERATE"],
            "minor": counts["MINOR"],
        },
        "findings": [asdict(item) for item in findings],
        "exit_code": exit_code,
    }


def format_text_report(report: Dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        f"Email Deliverability Audit: {report['target']}",
        (
            f"Status: {report['status']} | Dry-run: {report['dry_run']} | "
            f"Message type: {report['message_type']} | "
            f"Files: {summary['files_scanned']} (dns={summary['dns_files']}, html={summary['html_files']})"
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
                f"{item['severity']} | {item['code']} | {item['path']} | {item['evidence']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.target).resolve()
    if not target.exists():
        sys.stderr.write(f"error: target path does not exist: {args.target}\n")
        return 2

    report = run_audit(target=target, message_type=args.message_type, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text_report(report))
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
