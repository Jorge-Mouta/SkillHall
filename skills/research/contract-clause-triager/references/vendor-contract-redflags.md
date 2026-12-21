# Vendor Contract Red-Flags Reference

Operational triage taxonomy, clause checklist, and escalation rules for `contract-clause-triager`.

> **Mandatory Disclaimer:** Automated operational triage only; not legal advice. Escalate findings to qualified legal counsel.

## Table of Contents

- [Non-Legal-Advice Boundary](#non-legal-advice-boundary)
- [Severity Taxonomy](#severity-taxonomy)
- [Critical Red-Flag Clauses](#critical-red-flag-clauses)
- [Moderate Operational Clauses](#moderate-operational-clauses)
- [Agreement-Type Baseline Expectations](#agreement-type-baseline-expectations)
- [Escalation Decision Table](#escalation-decision-table)

## Non-Legal-Advice Boundary

This reference supports preliminary commercial and operational intake only:

- It surfaces common phrasing patterns that warrant closer reading by a licensed attorney.
- It does **not** interpret enforceability, governing-law nuances, statutory privacy obligations, or tax implications.
- Never replace qualified legal counsel review with automated triage output, even when `critical=0` and `moderate=0`.
- Always preserve the exact disclaimer in exported JSON and Markdown reports:
  `Automated operational triage only; not legal advice. Escalate findings to qualified legal counsel.`

## Severity Taxonomy

| Severity | Meaning | Typical Triggers | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Major commercial, IP, privacy, or execution exposure requiring immediate counsel escalation prior to signature. | Unlimited/uncapped customer liability or indemnity; unilateral modification of terms at any time without notice; perpetual/irrevocable license to train models on customer confidential data; unfilled placeholders/blanks (`[CLIENT NAME]`, `TBD`, `____`). | Return `ESCALATE-TO-COUNSEL`; exit code `1` without `--dry-run`. |
| `MODERATE` | Operational lock-in or baseline structural omission that should be clarified or confirmed in companion schedules. | Automatic renewal / short opt-out windows; missing termination-for-cause clause; missing governing law; missing confidentiality clause; missing DPA or breach-notification window (MSA/SaaS). | Return `NEEDS-CLARIFICATION` (or `ESCALATE-TO-COUNSEL` if unaddressed before signing). |
| `MINOR` | Non-blocking hygiene notes worth mentioning in the counsel intake memo. | Referenced external URL schedules not archived locally; formatting anomalies or inconsistent defined terms. | Document for completeness. |

## Critical Red-Flag Clauses

### 1. Uncapped / Unlimited Liability and Indemnity
- Watch for: `unlimited liability`, `uncapped liability`, `liability shall not be limited`, `uncapped indemnification`, or broad carve-outs leaving the customer exposed without a fee-multiple cap.
- Operational note: verify whether caps are mutual, whether super-caps apply narrowly to confidentiality/IP/data breaches, and flag any asymmetric uncapped obligation for counsel.

### 2. Unilateral Terms Modification Without Notice
- Watch for: `modify these terms at any time without notice`, `change these terms at any time`, `amend this agreement unilaterally`, or unilateral price/feature changes effective immediately upon web posting.
- Operational note: ask counsel to evaluate advance written notice requirements (for example, 30 days) and termination-for-objection rights with pro-rata refund.

### 3. Broad Customer-IP or Data-Training Assignment
- Watch for: `perpetual` or `irrevocable` license grants covering customer content or confidential data, especially paired with `train`, `machine learning`, `AI models`, `derived models`, or `algorithm`.
- Operational note: distinguish anonymized aggregate service telemetry from customer confidential inputs/outputs, and escalate any broad model-training license to counsel and privacy review.

### 4. Unfilled Template Blanks and Execution Placeholders
- Watch for: `[CLIENT NAME]`, `[VENDOR NAME]`, `[COMPANY NAME]`, `[INSERT ...]`, `[EFFECTIVE DATE]`, `TBD`, `TODO`, or repeated underscore fill-in blanks (`____`).
- Operational note: agreements with unresolved blanks are not execution-ready and risk ambiguous obligations or unintended defaults.

## Moderate Operational Clauses

### 5. Silent Auto-Renewal and Short Opt-Out Windows
- Watch for: `automatically renew`, `auto-renew`, `auto renewal`, `renew automatically`, paired with notice windows (for example, 15, 30, 60, or 90 days before expiration).
- Operational note: record renewal notice lead time in procurement tracking so teams do not miss cancellation windows inadvertently.

### 6. Missing Baseline Clauses
- **Termination for cause:** right to terminate upon uncured material breach (commonly with a 30-day cure period) and exit/data-export terms.
- **Governing law:** stated jurisdiction and dispute forum.
- **Confidentiality:** mutual protection, permitted disclosures, and survival period covering non-public business/technical information.
- **DPA / breach-notification window (MSA/SaaS):** reference to a Data Processing Addendum/Agreement and an explicit security-incident or data-breach notification timeframe (for example, 48–72 hours).

## Agreement-Type Baseline Expectations

| Baseline Term | `msa` / `saas` | `nda` | Notes |
| :--- | :--- | :--- | :--- |
| Termination clause | Expected (`MODERATE` if missing) | Expected (`MODERATE` if missing) | Verify cure period or term expiration rules. |
| Governing law | Expected (`MODERATE` if missing) | Expected (`MODERATE` if missing) | Confirm jurisdiction aligns with company policy. |
| Confidentiality | Expected (`MODERATE` if missing) | Expected (`MODERATE` if missing) | Core protection in NDAs and SaaS deals. |
| Data-breach notice / DPA | Expected (`MODERATE` if missing) | Optional unless data processed | May live in a linked/sibling DPA exhibit. |

## Escalation Decision Table

| Situation | Action |
| :--- | :--- |
| One or more `CRITICAL` findings | Emit `[ESCALATE]`, mark verdict `ESCALATE-TO-COUNSEL`, halt sign-off assumptions. |
| Zero `CRITICAL`, one or more `MODERATE` | Mark verdict `NEEDS-CLARIFICATION`; list missing exhibits and questions for counsel. |
| Zero automated findings | Mark verdict `NO-FLAGS-FOUND`; still state triage is not legal advice and recommend counsel review per company policy. |
| Scanned / encrypted / unreadable `.docx` | Emit `[ESCALATE]`; request a text-searchable copy or PDF/TXT export. |
| User asks "is this safe to sign?" | Emit `[ESCALATE]`; provide clause triage only and defer sign-off judgment to licensed legal counsel. |
