---
name: accessibility-claim-auditor
description: "Audits public accessibility statements, VPAT/ACR summaries, and 'fully accessible' marketing claims against supplied audit reports for scope coverage, evaluation method, dates, and open barriers Use when you need to verify whether a product or vendor's public accessibility claims match their supplied WCAG audit report or accessibility conformance report Do not use for auditing live UI code or components for WCAG defects directly (route to design/wcag-a11y-auditor), remediation coding of CSS ARIA issues, or legal ADA compliance rulings."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "accessibility-claims,vpat-review,wcag-conformance,statement-audit,claim-scope"
  status: "VERIFIED"
---

# Accessibility Claim Auditor

Accessibility statements often say 'WCAG compliant' when the underlying audit tested 6 templates on desktop Chrome with automated tools and left 20 high issues open. Match every claim to report scope, method, and open findings. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Public accessibility statement, marketing claim, or VPAT/ACR summary text with URL/locator and claimed standard version (e.g., WCAG 2.1 AA, WCAG 2.2 AA)
- Supplied accessibility audit report (manual/assistive-tech test report, VPAT ACR full document, or test summary)
- Scope inventory of product surfaces claimed covered (marketing site, authenticated web app, iOS/Android apps, PDF documents, embedded widgets)
- Stated freshness window for conformance claims (e.g., audit within last 12 months)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate evaluation method sections, tested URL lists, assistive technologies, open issue counts, and scope exclusions in audit reports.
- - `propose_diff` to rewrite public claims with honest conformance and scope qualifiers.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Separate claim levels precisely: `Full Conformance` (all applicable criteria met with zero open Level A/AA non-conformances in tested scope), `Partial Conformance` (some criteria not met — must list exceptions), `Supports` (VPAT terminology where product supports feature for criterion), and 'Committed to accessibility' (aspirational policy statement, NOT conformance claim). Flag any claim using 'fully compliant', '100% accessible', or 'WCAG certified' without independent certification body evidence — note W3C/WAI does not issue official WCAG certification badges.
2. Map tested artifact coverage: compare claimed surface list against report's exact tested sample (e.g., marketing site tested but authenticated dashboard, mobile iOS app, native PDF invoices, and third-party checkout iframe excluded from report scope) -> tag unlisted surfaces `OUTSIDE_REPORT_SCOPE`.
3. Inspect evaluation method mix: distinguish automated-only scan (axe/WAVE — catches subset of WCAG issues, cannot verify cognitive/navigation focus order/captions meaningfully) vs manual expert review vs assistive-technology testing (NVDA/JAWS/VoiceOver, keyboard-only, screen magnification) — flag automated-only evidence behind strong compliance claim as `METHOD_INSUFFICIENT_FOR_CLAIM`.
4. Check standard & level version exactness: WCAG 2.0 AA vs 2.1 AA vs 2.2 AA (2.2 adds criteria like Focus Not Obscured, Target Size Minimum 24x24 CSS px, Accessible Authentication — report claiming only 2.0 AA cannot prove 2.2 AA); verify Level A vs AA vs AAA distinction and non-web document (PDF/UA) scope.
5. Inspect open issues and VPAT tables: count open Level A / Level AA failures or VPAT rows marked `Partially Supports` / `Does Not Support` / `Not Applicable` — flag claims of 'all criteria met' when report lists open A/AA defects or VPAT 'Partially Supports' rows as `OPEN_BARRIERS_CONTRADICTION` with exact criterion IDs (e.g., SC 1.4.3 Contrast, SC 2.1.1 Keyboard).
6. Verify report date and freshness against claim ('current', 'compliant today', dated statement) and check whether remediation claims ('all reported issues fixed') are backed by a re-test/verification letter rather than internal assertion.
7. Assign per-claim verdict (`SUPPORTED_IN_SCOPE`, `PARTIAL_CONFORMANCE_REQUIRED`, `OVERSTATED_CONFORMANCE`, `METHOD_INSUFFICIENT`, `STALE_OR_UNVERIFIED_DATE`, `[SOURCE-MISSING]` report) and emit corrected public statement wording preserving tested scope, method, date, and known limitations.

## STOP and escalation
- STOP before declaring a product legally compliant with ADA, EAA, Section 508, or local accessibility law — legal compliance determinations belong to legal counsel.
- Do not treat 'automated scan found 0 errors' as proof of WCAG conformance — state explicitly that automated tools alone cannot establish full conformance.
- Never invent WCAG criterion numbers or issue counts; verify each criterion ID from supplied report.
- ESCALATE to accessibility lead when critical barrier (keyboard trap SC 2.1.2, inaccessible checkout/payment flow) exists in scope of public 'fully accessible' claim.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Claim Verification Matrix (claim, source locator, verdict tag, mismatched dimension)
- Scope & Method Coverage table (surfaces tested vs claimed, evaluation method types, assistive technologies used, standard version/level)
- Open Barrier Summary (open A/AA issues or VPAT Partial/Does Not Support rows with criterion IDs and counts)
- Corrected public accessibility statement `propose_diff` (accurate scope, method, last-evaluated date, known gaps, feedback contact) with `[LEGAL-VERIFY]` legal label notes
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If full report is proprietary and only summary PDF supplied, state summary-only limitation and mark untested criteria status `[UNVERIFIED]`.
- When evaluation method is not stated in report, mark method mix `NOT_STATED` rather than assuming manual testing occurred.
- If statement claims an accessibility feedback email/contact missing from report, carry supplied public contact verbatim without inventing one.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
