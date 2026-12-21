---
name: contract-clause-triager
description: Perform structured, non-legal-advice preliminary triage of SaaS or vendor agreements, NDAs, and MSAs (.md, .txt, .docx) to surface operational and commercial red-flag clauses for qualified legal counsel review, including silent auto-renewal, uncapped liability or indemnity, unilateral terms modification without notice, broad customer-IP or data-training rights, missing breach-notification or DPA terms, missing termination or governing-law clauses, and unfilled template blanks. Use when pre-screening vendor contracts, preparing counsel review briefs, or gating procurement intake drafts. Do not use for providing formal legal advice, drafting binding legal contracts without licensed counsel, auditing software open-source dependency licenses, or auditing cloud IAM JSON policies.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "contracts,triage,vendor,msa,nda,saas,procurement,redflags"
  status: "VERIFIED"
---

# contract-clause-triager

Perform structured, non-legal-advice preliminary triage of vendor agreements, SaaS subscriptions, MSAs, and NDAs to flag operational and commercial risk clauses before qualified legal counsel review.

> **Disclaimer:** Automated operational triage only; not legal advice. Escalate findings to qualified legal counsel.

## Inputs Expected

- Target contract file or directory (`<target-path>`), supporting `.txt`, `.md`, and `.docx` (parsed offline via standard-library archive and XML inspection).
- Optional agreement type override (`--agreement-type`: `auto`, `msa`, `saas`, or `nda`; default `auto`).
- Optional business context (contract term, data sensitivity, order form cross-references) when prioritizing review items for counsel.

## Abstract Capability Contract

- `read_target`: inspect contract text, order forms, schedules, and extracted `.docx` paragraphs without altering source files.
- `run_verifier`: execute `scripts/audit_contract_clauses.py` offline in `--dry-run` or strict mode to detect high-risk phrases, missing baseline clauses, and unfilled blanks.
- `search_corpus`: check companion addenda (such as a separate DPA or SLA schedule) before treating a clause as absent from the overall deal package.
- `propose_diff`: prepare non-binding commercial discussion points and questions for qualified legal counsel (never binding legal redlines or sign-off).
- `verify_state`: confirm target files, raw verifier JSON output, disclaimer inclusion, and cited clause excerpts on disk.
- `emit_report`: output a prioritized triage brief (`ESCALATE-TO-COUNSEL`, `NEEDS-CLARIFICATION`, `NO-FLAGS-FOUND`) with exact disclaimer and clause excerpts.

## Execution Protocol

1. Load `references/vendor-contract-redflags.md` for the mandatory non-legal-advice disclaimer, `CRITICAL` / `MODERATE` / `MINOR` taxonomy, clause patterns, and agreement-type checklist.
2. Run the deterministic offline verifier first via `run_verifier`:
   - `python scripts/audit_contract_clauses.py <target-path> --dry-run --format json`
   - Pass `--agreement-type msa`, `saas`, or `nda` when auto-detection is ambiguous or when triaging a specific template class.
   - To enforce a non-zero exit gate on `CRITICAL` red flags, re-run without `--dry-run`: `python scripts/audit_contract_clauses.py <target-path> --format json`.
3. Cross-check flagged and missing clauses via `read_target` and `search_corpus`:
   - Check `CRITICAL` exposures first: uncapped or unlimited customer liability/indemnity, unilateral modification without notice, perpetual/irrevocable rights to train models on customer confidential data, and unfilled blanks (`[CLIENT NAME]`, `TBD`, `____`).
   - Check `MODERATE` exposures next: automatic renewal / short opt-out windows, and missing termination-for-cause, governing-law, confidentiality, or DPA / data-breach notice terms (MSA/SaaS).
4. Always verify whether referenced schedules (DPA, security exhibit, order form) reside in sibling files before marking a term missing across the full agreement package.
5. Include the exact mandatory disclaimer in every report and package all findings as structured review items for qualified legal counsel.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt any "safe to sign" conclusion when:

1. **Formal legal advice or sign-off requested**: Never declare an agreement legally enforceable, compliant, or safe to execute, and never draft binding legal contract language on behalf of counsel.
2. **Missing, encrypted, or non-text document**: No agreement file/text is supplied, the `.docx` archive is corrupted/encrypted, or the document contains scanned images with no extractable text.
3. **High-severity risk clause detected**: Any `CRITICAL` finding (uncapped liability, unilateral modification without notice, perpetual AI/model training license on confidential data, or unfilled execution blanks) must be escalated to qualified legal counsel before signature.
4. **Incomplete agreement bundle**: Incorporated addenda (Order Form, DPA, Security Exhibit) are referenced in the text but missing from the workspace.
5. **Multi-document review drift**: During batch contract reviews or after context compaction, stop issuing consolidated triage summaries until findings are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Triage text manually against `references/vendor-contract-redflags.md`, print `python scripts/audit_contract_clauses.py <target-path> --dry-run --format json`, include the mandatory legal disclaimer, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Long MSA or tight context window:** Triage one section or file per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | FILE: <relpath> | EXCERPT: <short quote>`
- **Post-compaction re-anchoring:** After compaction or interrupted batch triage, re-anchor via `read_target` on the active agreement files and latest verifier JSON output on disk via `verify_state` before summarizing conclusions or issuing escalations.

## Output Contract

```markdown
## Contract Clause Triage - <target>

> Automated operational triage only; not legal advice. Escalate findings to qualified legal counsel.

### Verdict & Summary
- Verdict: `ESCALATE-TO-COUNSEL` | `NEEDS-CLARIFICATION` | `NO-FLAGS-FOUND`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Agreement type: `msa` | `saas` | `nda` | `auto`
- Counts: `files=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | File | Clause Excerpt / Evidence | Question for Qualified Counsel |
| :--- | :--- | :--- | :--- | :--- |

### Missing Package Artifacts & Questions
- Any missing addenda (DPA, Order Form, SLA exhibit), unfilled blanks, or commercial points to confirm with the vendor.

### Escalations & Disclaimer
- List `[ESCALATE]` items and restate: Automated operational triage only; not legal advice. Escalate findings to qualified legal counsel.
```

## Gotchas

- Finding `NO-FLAGS-FOUND` from keyword triage never means a contract is legally safe to sign; subtle jurisdiction, indemnity carve-out, and exclusivity clauses require qualified legal counsel.
- Separate DPA or Security Exhibit documents often hold breach-notification timelines; check sibling files before reporting a missing DPA on an MSA.
- Mutual NDAs normally omit data-breach notification clauses when no customer personal data is processed; pass `--agreement-type nda` to avoid false-positive noise.
- Automated `.docx` extraction reads XML paragraph text offline; review tracked changes, comments, or embedded images separately in the original document before counsel sign-off.
