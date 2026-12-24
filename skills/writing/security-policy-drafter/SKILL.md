---
name: security-policy-drafter
description: "Drafts or rewrites internal security policies into testable normative rules with named owners, system scope, verification signals, and explicit exception procedures Use when an organization has vague security guidelines or fragmented control expectations that employees cannot follow consistently and auditors cannot verify Do not use for threat-modeling a specific software architecture (route to security/threat-model-facilitator), giving formal legal regulatory opinions, or writing vendor contract clauses."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "security-policy,policy-drafting,testable-controls,exception-process,clear-governance"
  status: "VERIFIED"
---

# Security Policy Drafter

Replace 'strive to protect sensitive data' with verifiable rules: who must do what, on which systems, by when, verified by what signal, and how exceptions are approved and expire. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Existing draft policy, guidelines, or security principles to rewrite (if starting from scratch: control topic and objectives)
- Applicable system/data scope (production cloud, corporate laptops, customer PII tier) and in-scope roles/teams
- Normative source constraints supplied (compliance obligations, internal risk appetite, incident lessons)
- Named policy owner role, approver body, review cadence requirement, and exception authority

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to convert vague statements in an existing draft into testable normative clauses.
- - `write_artifact` to save the policy draft Markdown for stakeholder review.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Define policy header block before clauses: Policy ID/title, Policy Owner (named role — mark `[OWNER-PENDING]` if unknown rather than inventing person), Approver body, Effective date (use 'upon approval' if not approved), Review cadence (e.g., annual or upon material incident/regulatory change), and Scope (in-scope systems, data classes, personnel, and explicit out-of-scope boundaries).
2. Write normative clauses with RFC-style keywords consistently: **MUST / MUST NOT** for non-negotiable requirements, **SHOULD / SHOULD NOT** only when valid deviation reasons exist and require documented justification — flag every `SHOULD` so leadership knowingly accepts flexibility.
3. Convert each vague aspiration into a testable clause containing four parts: Actor + Obligation + Concrete parameter/boundary (e.g., 'within 24 hours of role change', 'TLS 1.2 or higher', 'MFA required on all admin accounts') + Verification Signal (log source, config check, ticket record, or audit report that proves compliance).
4. Specify Exception Procedure per policy: who may approve an exception (named role separate from person requesting exception — separation of duties), maximum exception duration (propose bounded default like <= 90 days marked for owner approval if not given), required compensating controls during exception, and automatic expiry/review date stored in exception register.
5. Add Non-Compliance & Escalation handling stating how unapproved deviations or violations are reported, severity escalation owner (security team / CISO / HR or legal for deliberate policy violation without overreaching into legal discipline claims), and remediation timeline tiers by severity.
6. Include Roles & Responsibilities mini-RACI for Policy Owner, Control Operators (IT/platform/security teams), Employees/Contractors, and Exception Approver so no rule has ambiguous ownership.
7. Run Policy Lint self-check via `verify_state`: flag clauses containing vague unmeasurable words (`appropriately`, `best-in-class`, `where feasible`, `timely`, `as needed`, `strong` without parameter) and rewrite them with measurable parameters or explicitly tag them as principles rather than rules.

## STOP and escalation
- STOP before citing specific legal statutes, regulatory retention periods, or breach-notice hour deadlines unless supplied by user/counsel — mark regulatory citations `[LEGAL-VERIFY]` for counsel.
- Do not invent effective dates that backdate policy or name real individuals without supplied authority — use role titles.
- STOP if policy asks employees to take illegal action or bypass required safety controls — refuse and flag for legal/security leadership.
- ESCALATE to executive approver when proposed `MUST` control is technically impossible for a stated in-scope system (surface conflict explicitly instead of drafting unenforceable rule silently).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Policy Header & Scope block (owner role, approver, effective/review cadence, in/out-of-scope)
- Numbered Normative Clauses (POL-01, POL-02...) using MUST/MUST NOT/SHOULD with Verification Signal per clause
- Exception & Compensating Controls Procedure (approver role, max duration, register location, expiry rule)
- Non-Compliance Escalation & RACI block plus Policy Lint report of any remaining unquantified SHOULD clauses (`[LEGAL-VERIFY]` notes separate)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If owner or approver not named, use role placeholders like `[OWNER-ROLE-PENDING]` clearly visible in review draft metadata (not hidden inside public normative text).
- When numeric control thresholds (session timeout minutes, key rotation days) are not supplied by security team, propose industry-common starting values explicitly tagged `[PROPOSED-THRESHOLD]` for CISO approval rather than presenting them as mandated.
- For multi-jurisdiction organizations, draft baseline global policy and flag jurisdiction-specific legal review appendices as required.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
