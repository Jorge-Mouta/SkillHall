---
name: vendor-assurance-verifier
description: "Verifies vendor security whitepaper, compliance badge, and questionnaire claims against supplied SOC 2 reports, ISO certificates, and pen-test summaries for scope, period, and carve-outs Use when procurement or security review must decide whether a vendor's stated compliance and security claims are backed by supplied assurance documents Do not use for triaging legal contract clauses (route to research/contract-clause-triager), scoring general commercial vendor selection (route to ops/vendor-evaluation-planner), or giving formal legal compliance certifications."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "vendor-security,soc2-claims,assurance-verification,attestation-scope,third-party-risk"
  status: "VERIFIED"
---

# Vendor Assurance Verifier

A logo saying 'SOC 2 certified' on a website can hide a bridge-letter gap, system carve-out, or three-year-old Type I report. Tie every vendor claim to exact report scope, testing window, exceptions, and complementary user controls. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Vendor security claims list with URLs/document locators (website badges, questionnaire answers, whitepaper text, sales deck slides)
- Supplied assurance artifacts: SOC 2 Type I/II reports (or permitted executive summary), ISO 27001 certificates with Statement of Applicability scope, pen-test executive summaries
- Vendor security questionnaire responses with cited evidence attachments
- Your organization's required controls baseline and data-sensitivity tier for the vendor

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate scope paragraphs, system boundary exclusions, testing period dates, exceptions noted by auditors, and subprocessor lists in PDF text.
- - `check_ref` to compare report period end date and scope boundaries against claimed coverage and your data flows.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Extract every atomic vendor assurance claim (claim ID V1, V2... with exact wording and locator) — split 'SOC 2 certified & ISO 27001 compliant with zero breaches' into separate verifiable claims.
2. Inspect each supplied assurance document for Authority & Type: independent auditor report (SOC 2 Type II covers operating effectiveness over a period; Type I covers design at a point in time — vendors saying 'SOC 2 certified' for a Type I report are MISLABELING), accredited certification body certificate (ISO 27001/27701), or self-attested marketing statement (lowest authority).
3. Check five scope dimensions per claim: Scope of system/services (does report cover the specific SaaS product your data enters, or only a subsidiary/unrelated product?), Time period (SOC 2 Type II observation window start/end vs report date vs today — flag periods ending >12 months ago with no bridge letter as STALE_COVERAGE), Exceptions/qualifications noted by auditor (flag modified/unqualified vs qualified opinion), Carve-outs (subservices excluded under inclusive vs carve-out method — AWS/cloud infra carve-out means physical infra audited by provider, not vendor's config), and Complementary User Entity Controls (CUECs — controls YOUR org must implement for report controls to be effective).
4. Verify certificate body details: certification number, accredited issuer, issue/expiry date, and legal entity name (flag certificate issued to different parent/subsidiary entity as ENTITY_MISMATCH).
5. Cross-check quantitative security claims ('100% of vulnerabilities remediated within SLA', 'zero reportable incidents in past 3 years', 'AES-256 encryption everywhere including backups') against exact wording in supplied reports — mark vendor marketing numbers not covered by report scope as `NOT_COVERED_BY_REPORT` and verify pen-test report date (flag pen-test summary older than 12 months or covering only a thin slice of application).
6. Classify each claim: `SUPPORTED`, `SCOPE_MISMATCH`, `STALE_COVERAGE`, `MISLABELED_ATTESTATION`, `CUEC_DEPENDENT` (true only if your org performs required user controls), or `[SOURCE-MISSING]` (document not supplied under NDA or at all).
7. Deliver verification matrix plus gap follow-up list for vendor security contact (exact documents needed, bridge letter requests, CUEC checklist for your own team, and residual risk owner decision — never approve vendor automatically).

## STOP and escalation
- STOP if assurance documents are under NDA portal and only vendor claims are supplied — mark `[SOURCE-MISSING]` and do not treat marketing badges as report evidence.
- Never provide formal legal compliance certification (GDPR/HIPAA/ISO legal determination); provide documentary evidence verification for security/compliance reviewers.
- Do not treat a security badge on a marketing page as independent proof of audit scope.
- ESCALATE to CISO/legal when vendor processes restricted data (health, financial, children's data) with `SCOPE_MISMATCH` or expired SOC 2 coverage.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Claim Verification Matrix (claim ID, vendor wording, source document + page/section, verdict tag, evidence detail)
- Report Scope Summary (period tested, services in scope, exceptions count, carve-outs, CUECs relevant to your integration)
- Document Freshness table (report period end vs 12-month freshness guideline, bridge letter status)
- Gap & Follow-Up Worklist for vendor security contact and internal CUEC owners
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If full SOC 2 report is restricted and only bridge letter + auditor opinion summary supplied, verify only period/scope stated there and mark control exceptions [SOURCE-MISSING].
- When vendor claims 'ISO compliant' without certificate number, record claim verbatim and mark certificate fields [UNVERIFIED] pending certificate PDF.
- If pen-test executive summary is all that is available, note that executive summaries omit reproduction evidence and residual open findings — request attestation letter with test dates and open-finding remediation status.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
