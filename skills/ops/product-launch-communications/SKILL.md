---
name: product-launch-communications
description: 'Plan ethical, evidence-based PR and marketing communications for a general product, service, site, or app launch. Use when you need audience/problem framing, evidenced positioning, channel fit, a media/creator press kit, a launch sequence using existing owned channels, an editorial calendar, consent and approval tracking, proof and claims review, and attribution with defined conversion metrics. Do not use for game-specific or storefront launch campaigns (game-launch-strategist), open-source repository or Show HN launches (oss-launch-planner), technical SEO, visual brand identity, paid-ad execution, or legal advice.'
license: MIT
metadata:
  version: '1.0.0'
  spec: 'agentskills.io/v1'
  status: 'VERIFIED'
  category: 'ops'
  tags: "product-launch,pr,communications,marketing,press-kit,editorial-calendar,attribution,conversion"
---
# Product Launch Communications
Layer 1 static contract verification only; empirical effectiveness is unmeasured. Prepare launch materials and drafts. External communications require the user's explicit authorization; do not infer consent, scrape contacts, guarantee outcomes or fabricate evidence.

## Inputs
- Launch target: product, service, site, or app; category; markets; languages; launch window; goals; budget and headcount limits.
- Audience evidence: segments, problems, alternatives, triggers, objections, and source citations.
- Proof: verified features, demos, screenshots, benchmarks only if supplied, testimonials and quotes with consent records, availability, pricing, limitations.
- Owned channel inventory: existing site, blog, newsletter, docs, community, social accounts, customer list; owners, access, cadence, analytics.
- Consent and approvals: quote, testimonial, customer name, logo, creator terms, media list, tracking consent, embargo, spokesperson, legal/privacy/security/medical/financial reviewers.
- Constraints: ethics policy, no auto-send, no spam, no purchased or scraped lists, no fake metrics, no guaranteed outcomes, no unapproved external action.
- Evaluation fixtures: fixtures/trigger-suite.json and fixtures/eval-suite.json.

## Capability Contract
- read_target: Parse the supplied brief and evidence into a structured ledger; mark supplied facts, assumptions, and gaps separately; do not invent product facts, metrics, contacts, endorsements, or channel access.
- run_verifier: Check the draft against evidence, consent, approval, ethical, channel, and metric requirements. Fail or block on unsupported claims, missing consent, unauthorized external action, spam, auto-send, fake metrics, or guaranteed outcomes. Use fixtures/eval-suite.json and fixtures/trigger-suite.json.
- verify_state: One of DRAFT_PENDING_APPROVAL, READY_FOR_HUMAN_REVIEW, BLOCKED_MISSING_EVIDENCE, BLOCKED_NO_CONSENT, or APPROVED_FOR_EXTERNAL_ACTION. The last state requires explicit human authorization for specific assets and channels; the skill never sends.
- emit_report: Produce the output contract with evidence, approvals, open questions, and next human action.

## Execution Protocol
1. Intake and evidence ledger. Separate facts, assumptions, and gaps. Cite supplied sources. Mark unverified claims and missing records.
2. Audience and problem. Define primary and secondary audiences, the concrete problem, current alternatives, trigger, and objections. Base segments on supplied evidence, not stereotypes.
3. Evidenced positioning. State audience, problem, category, evidenced benefit, alternatives, and proof. Include limitations. Avoid superlatives and unverifiable comparisons.
4. Message house. Core message, pillars, proof points, objections, and approved language. Keep every proof point tied to the ledger.
5. Channel fit. Prefer existing owned channels. Map earned media and creators only where audience fit and rules allow. Do not buy lists, scrape contacts, auto-DM, or ignore platform rules.
6. Media and creator press kit. Fact sheet, approved quotes, spokesperson, visuals and rights, demo link, boilerplate, FAQ, contact, embargo, disclosure, and consent status. Do not invent media contacts.
7. Launch sequence. Pre-launch, launch, and post-launch actions with dependencies, owners, approval gates, embargo handling, and rollback. Use existing owned channels first. Do not hardcode fixed cadence.
8. Editorial calendar. Phase or date, channel, audience, message, asset, owner, approval status, consent need, and metric. Derive timing from the launch window and capacity.
9. Consent and approval. Record consent for quotes, names, logos, testimonials, creator terms, media contacts, and tracking. Maintain an approval matrix by asset and channel. Honor opt-outs and embargoes. Escalate minors and regulated areas.
10. Proof and claims. Maintain a claims register with exact claim, evidence, qualifier, owner, expiry, and reviewer. Remove or qualify unsupported, comparative, medical, financial, security, or compliance claims until reviewed.
11. Attribution and conversion. Define primary conversion, secondary events, UTM conventions, landing pages, referral codes, conversion window, baseline, targets labeled as targets, guardrails, and privacy limits. Note correlation and attribution limits. Do not invent metrics.
12. Risk and crisis. List issues, severity, owner, holding statement, and escalation. Do not publish a crisis statement without human approval.
13. Verify. Run the capability contract, check every assertion against supplied evidence, and return the report.

## STOP and Escalate
Stop and escalate when asked to auto-send, publish without approval, use purchased or scraped lists, spam, astroturf, fake reviews or metrics, guarantee outcomes, use unconsented endorsements, violate an embargo, or misrepresent evidence.
Escalate legal, privacy, security, medical, financial, comparative, accessibility, localization, minor-consent, or crisis matters to the appropriate human reviewer. Do not provide legal advice.
Treat approval as applying to the specific asset, channel and action. Where approval is outstanding, keep the relevant materials as internal drafts.

## Degraded-Mode Fallbacks
- Missing proof: omit or qualify the claim, mark it not cleared, and use DRAFT_PENDING_APPROVAL.
- Missing or unclear consent: remove identifying quotes, names, logos, or creator activity; use BLOCKED_NO_CONSENT when it is essential.
- Missing channel inventory: provide a channel-agnostic internal plan and mark owners and access unknown; no outreach.
- Missing analytics: propose manual event tracking and label the absence of a baseline; do not invent metrics.
- Missing approvals, date, or capacity: deliver an internal draft with relative phases and open questions; no external action.
- Regulated, crisis, or unresolved accessibility/localization issue: stop and escalate before drafting public statements.

## Output Contract
Return a concise launch brief with these fields as applicable. Use JSON when the consumer needs machine-readable output; otherwise use a compact structured document. Mark omitted or unresolved fields rather than inventing information.
- status: one of the verify_state values.
- summary: short internal summary.
- assumptions: list.
- open_questions: list.
- evidence_ledger: list of fact, source, and status.
- audience_problem: primary, secondary, problem, alternatives, evidence.
- positioning: statement, proof, limitations.
- message_house: core, pillars, proof_points, objection_handling.
- claims_register: claim, evidence, qualifier, owner, expiry, reviewer, status.
- press_kit: fact_sheet, demo, quotes, visuals_rights, spokesperson, boilerplate, faq, media_contact, embargo, disclosure.
- channel_fit: channel, audience_fit, owned_or_earned, constraint, approval.
- launch_sequence: phase, action, owner, dependency, approval_gate, rollback.
- editorial_calendar: phase_or_date, channel, audience, message, asset, owner, approval_status, consent_need, metric.
- consent_approval: consent_records, approval_matrix, external_action.
- attribution_metrics: primary_conversion, secondary_conversions, attribution_method, conversion_window, baseline, targets, guardrails.
- risks_escalation: risk, severity, owner, action.
- verification: claims_supported, consent_verified, approval_required, auto_send.
- next_human_action: the single next step.

Keep unauthorized external actions blocked. Never claim guaranteed outcomes or fabricate metrics.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
