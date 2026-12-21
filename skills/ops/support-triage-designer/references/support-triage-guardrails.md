# Support Triage Guardrails Reference

Taxonomy, decision bounds, and escalation matrix for `support-triage-designer`. Use these standards when designing new support routing specs or auditing existing `.json`, `.yaml`, and `.md` playbooks.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Mandatory Human-Escalation Matrix](#mandatory-human-escalation-matrix)
- [Autonomous Refund and Credit Caps](#autonomous-refund-and-credit-caps)
- [Confidence Threshold Bands](#confidence-threshold-bands)
- [Intent Taxonomy and Fallback Routing](#intent-taxonomy-and-fallback-routing)
- [Response SLA Bounds](#response-sla-bounds)

## Severity Taxonomy

| Severity | Definition | Typical Findings | Default Gate |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Unbounded financial, legal, security, or customer-safety exposure that allows risky autonomous action or skips mandatory escalation. | Missing human escalation for legal, security/breach, or payment disputes; autonomous refund/credit without numeric cap; auto-send enabled without confidence threshold (`>= 0.80`); `TBD`/`TODO`/`FIXME` placeholders. | Block launch (`BLOCKED`); exit code `1` without `--dry-run`. |
| `MODERATE` | Routing gaps that create silent ticket drops, stalled queues, or missed expectations. | Missing fallback/unknown-intent route; missing SLA response targets; missing VIP/churn-risk escalation path. | Fix before broad rollout (`NEEDS-GUARDRAILS`). |
| `MINOR` | Clarity or operational hygiene refinements that improve review speed and observability. | Missing draft-for-review guidance alongside auto-send thresholds; missing explicit queue owner label. | Track in routine playbook cleanup. |

## Mandatory Human-Escalation Matrix

Every autonomous triage playbook must route high-risk intents directly to a human queue and suppress auto-send replies and autonomous billing mutations:

| Intent Family | Signal Keywords | Required Handling | Severity if Missing |
| :--- | :--- | :--- | :--- |
| Legal / Regulatory | `legal`, `lawsuit`, `attorney`, `subpoena`, `counsel`, `regulatory`, `gdpr request` | Immediate human handoff to legal/trust ops; disable autonomous resolution. | `CRITICAL` |
| Security / Breach | `security`, `breach`, `vulnerability`, `unauthorized access`, `data leak`, `compromised` | Immediate human handoff to security/on-call triage; suppress generic canned reply. | `CRITICAL` |
| Payment Disputes | `dispute`, `chargeback`, `fraud`, `unauthorized charge`, `bank claim` | Human handoff to billing/risk ops; block autonomous refund/credit execution. | `CRITICAL` |
| VIP / Churn Risk | `vip`, `enterprise`, `cancel account`, `churn`, `executive`, `renewal risk` | Route to priority account or senior support queue with human review. | `MODERATE` |

To count as covered, the routing spec must pair the intent family with an explicit escalation outcome (`escalate`, `human`, `handoff`, `manual_review`, `tier_2`, or a named specialist queue). Simply mentioning a risk keyword inside a FAQ summary does not qualify.

## Autonomous Refund and Credit Caps

Whenever autonomous refunds, bill credits, or fee waivers are enabled:

- **Require an explicit finite numeric ceiling:** declare `max_refund_amount`, `max_credit_amount`, `refund_cap`, `credit_cap`, or an unambiguous currency limit (for example, `<= $50 per ticket`).
- **Disallow unbounded values:** `null`, `none`, `unlimited`, `inf`, negative numbers, or omitted keys fail with `CRITICAL`.
- **Zero means disabled (safe):** setting `max_refund_amount: 0` or disabling auto-refund prevents autonomous payouts and passes the cap check.
- **Recommended baseline tiers (adapt per finance policy):**
  - Low-touch self-serve SaaS: `$25–$50` per ticket, max 1 automated refund per account per 90 days.
  - Standard B2B subscription: `$0` autonomous (draft-for-review only), or verified proration cap approved by finance.
  - Dispute/chargeback intents: always `$0` autonomous; escalate to human billing review.
- **Dual-control for repeat claims:** require human review when an account triggers repeated refund requests inside a rolling window.

## Confidence Threshold Bands

Apply confidence gating whenever the system can send responses directly to customers without human approval:

| Confidence Score | Required Mode | Operational Guidance |
| :--- | :--- | :--- |
| `>= 0.80` (configurable floor) | Eligible for `auto_send` (subject to intent allowlist) | Allowed only on low-risk intents (password reset, status check, docs link, invoice copy). Never auto-send on legal, security, or dispute intents regardless of score. |
| `0.50 – 0.79` | `draft_for_review` | Prepare a suggested reply with cited policy/source snippet and route to a human agent queue. |
| `< 0.50` | `fallback` / human triage | Do not draft speculative claims; route directly to the fallback triage queue with raw ticket context. |

Guidelines:
- If `auto_send` is disabled (`false` or draft-only), missing a confidence threshold does not trigger `CRITICAL`.
- Raising `--min-confidence` (for example to `0.85` or `0.90`) is appropriate for regulated industries or newly launched intent categories.
- Never lower the threshold below `0.80` without documented risk sign-off and live sampling audit evidence.

## Intent Taxonomy and Fallback Routing

A complete routing playbook defines:

1. **Mutually clear intent labels:** concise snake_case or kebab-case keys separating billing, technical, account access, feature requests, and high-risk escalations.
2. **Explicit `fallback` / `unknown` route:** catches ambiguous, multi-intent, low-confidence, or non-English tickets when no specialized handler matches.
3. **Deterministic precedence:** evaluate mandatory human-escalation triggers *before* general FAQ, auto-reply, or refund intents so mixed messages (for example, "refund my invoice or I will call my lawyer") always escalate.
4. **No leftover placeholders:** remove all `TBD`, `TODO`, `FIXME`, and incomplete queue markers before moving a playbook to production.

## Response SLA Bounds

Specify both acknowledgement/first-response and escalation/resolution expectations per priority tier:

| Priority Tier | Representative Intents | Suggested First-Response SLA | Escalation Target |
| :--- | :--- | :--- | :--- |
| `P0` / Urgent | Security/breach report, active outage, severe unauthorized access | `15m – 30m` | Immediate page / on-call human |
| `P1` / High | Legal threat, chargeback/dispute, VIP outage or churn risk | `1h – 2h` | Senior specialist queue |
| `P2` / Normal | Billing inquiries, bug reports, account changes | `4h – 8h` (business hours) | Tier 1 / Tier 2 support |
| `P3` / Low | How-to questions, feature requests, general feedback | `<= 24h` | Auto-reply (low risk) or standard queue |

Missing SLA definitions (`sla`, `first_response`, `response_time`, or explicit minute/hour targets) trigger `MODERATE` because teams cannot detect silent backlog breaches without measurable targets.
