---
name: breach-notice-fact-checker
description: "Audits draft customer, employee, or regulator incident notifications against supplied forensic facts to flag premature certainty, unsupported scope claims, and unverified containment statements Use when you have a draft breach or security incident notice and an evidence/fact sheet from incident responders and need claim-by-claim fact verification before legal and comms review Do not use for drafting public software vulnerability advisories (route to security/vulnerability-advisory-writer), writing post-incident reliability retrospectives, or determining legal notification obligations (route to legal counsel)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "breach-notification,forensic-facts,premature-certainty,incident-communication,claim-verification"
  status: "VERIFIED"
---

# Breach Notice Fact Checker

Early breach notices go wrong when hope is written as fact. Separate what responders have proved from what they still suspect, and rewrite certainty claims to match evidence timestamps. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Draft notification text with paragraph/line locators (customer email, regulator form text, web banner, employee notice)
- Confirmed forensic fact sheet with timestamp UTC of last update, investigator lead, and evidence references
- Scope log of potentially affected vs confirmed-affected data types and estimated affected person counts with ranges
- Containment and remediation actions completed vs still in progress (with verification proof)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to replace overstated sentences in draft notice with calibrated, time-stamped phrasing.
- - `check_ref` to compare each draft claim against latest fact-sheet timestamp (not older drafts).
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record fact baseline timestamp (`Facts as of <YYYY-MM-DD HH:MM UTC>`) — breach investigations evolve hourly, so every fact check is anchored to a specific fact-sheet timestamp, never 'today' unbounded.
2. Extract every factual claim in draft (claim IDs N1, N2... with locator) covering: incident type, discovery date/time vs incident start date, affected systems, affected data categories, data exfiltration vs mere unauthorized access, affected person count or range, attacker identity/motive, containment status, and remediation steps completed.
3. Classify evidence status behind each claim on the fact sheet: CONFIRMED (supported by cited forensic artifact/log query), PARTIALLY_VERIFIED (bounded evidence supports part of claim), HYPOTHESIS_UNCONFIRMED (working theory or inference only), CONTRADICTED_BY_FACTS (fact sheet directly disagrees with draft), or NOT_IN_FACT_SHEET (no supporting evidence supplied -> `[SOURCE-MISSING]`).
4. Flag high-risk overstatement patterns: negative universal claims without full-telemetry coverage ('no data was exfiltrated' when egress logs incomplete -> `OVERSTATED_NEGATIVE`); point counts stated as exact when fact sheet gives range ('1,000 customers' vs fact sheet '1,000–5,000 estimated' -> `FALSE_PRECISION`); present-perfect containment claims when fact sheet says containment partial/in-progress ('we have contained the incident' -> `PREMATURE_CONTAINMENT`); attribution guesses stated as fact (`UNSUPPORTED_ATTRIBUTION`).
5. Draft narrowed `propose_diff` rewrites preserving exact time qualifiers ('As of <timestamp UTC>, our investigation has confirmed access to X, but we have not yet determined whether data was exfiltrated') — never add scary speculation either; keep unknowns factual and calm.
6. Check mandatory content completeness against supplied legal/comms checklist only (never invent statutory deadlines or required fields — mark legal-required fields `[LEGAL-VERIFY]` and route to counsel: e.g., DPO contact, supervisory authority contact, data protection officer email if supplied).
7. Deliver severity-ranked findings (`CRITICAL_MISSTATEMENT` for contradicted facts or unqualified false containment claims, `OVERSTATEMENT` for premature certainty, `MISSING_QUALIFIER` for omitted time/sample bounds) and clean recommended notice text or edit patches — explicitly stating human legal/comms approval is required before sending.

## STOP and escalation
- STOP before sending, publishing, or submitting any notification externally — deliver audit and edits only.
- Never state legal notification deadlines, regulator thresholds, or liability conclusions as fact — mark `[LEGAL-VERIFY]` and delegate to counsel.
- Do not soften a CONFIRMED harm fact (e.g., confirmed exfiltration of SSNs) into euphemistic vague language like 'may have accessed some information' — accuracy cuts both ways (understatement flagged as `UNDERSTATED_HARM` equally with overstatement!).
- ESCALATE to incident commander, General Counsel, and Communications lead (`[ESCALATE]`) when draft contradicts confirmed data exfiltration or ongoing compromise.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Fact Baseline Header (`Facts as of <UTC timestamp>` and accessible vs `[SOURCE-MISSING]` evidence count)
- Claim Verification Matrix (claim ID, draft locator+text, fact-sheet locator/evidence, verdict tag, severity, narrowed replacement via `propose_diff`)
- Must-Fix vs Advisory Edit split (CRITICAL_MISSTATEMENT and CONTRADICTED items separated from style tweaks)
- Counsel & Incident Commander Sign-Off checklist (`[LEGAL-VERIFY]` items and pre-send approval gate)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If fact sheet lacks timestamps, tag verification as time-unanchored `[UNRESOLVED]` and require timestamped incident-log export before release.
- When affected count is given as range, quote exact range verbatim and explain range basis in plain language if supplied.
- If forensic log coverage is partial (e.g., only 72h retention for auth logs), state coverage limitation explicitly in notice wording and editor notes rather than implying full historical certainty.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
