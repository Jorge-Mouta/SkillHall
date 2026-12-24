---
name: usability-evidence-triangulator
description: "Reconciles conflicting usability evidence from moderated tests, funnel analytics, session replays, and support tickets into a ranked hypothesis ledger before UX redesign Use when qualitative user feedback says one thing and behavioral funnel data or support tickets say another and you need to explain the discrepancy before changing screens Do not use for planning a new moderated usability study from scratch (route to design/usability-test-planner), checking WCAG contrast criteria, or critiquing static visual aesthetics."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "usability-triangulation,ux-evidence,funnel-conflicts,mixed-methods,hypothesis-ranking"
  status: "VERIFIED"
---

# Usability Evidence Triangulator

When test participants succeed but real funnel conversion drops, both signals can be true under different conditions. Reconcile sample, context, and task differences before redesigning a single screen. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Moderated or unmoderated usability test reports (task success rates, participant profiles, scripts, timestamps)
- Funnel/step analytics exports with event definitions, filters, and time windows
- Support tickets, chat logs, or survey verbatims with topic counts and tags
- Product release/version context and traffic acquisition changes during measurement windows

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `propose_diff` to suggest instrumented follow-up tracking events or targeted task scripts to falsify competing hypotheses.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Normalize each evidence stream into comparable scope facts: population sampled (target customers vs recruited panel vs all visitors), device/channel split, product version live during window, task scenario realism, and sample size `n`.
2. Extract overlapping claims about the SAME user step (e.g., 'users cannot find filter button' vs 'only 4% fail filter task in test') and pair them in a Contradiction Matrix.
3. Classify each divergence using explicit causes: `POPULATION_MISMATCH` (usability participants tech-savvy employees vs 70% first-time mobile shoppers in funnel), `ENVIRONMENT_ARTIFACT` (lab desktop prototype vs mobile web modal bug), `DEFINITION_MISMATCH` (funnel drop includes users who finish task via help chat or back-button return and buy next day vs strict single-session completion), `TIME_PERIOD_MISMATCH` (funnel covers pre-release version while test ran on new prototype), or `SIGNAL_NOISE` (support volume has no denominator tickets-per-1,000-sessions).
4. Normalize support signals by denominator when traffic or order volume available: convert raw complaint count to rate (tickets per 1,000 relevant step starts) and flag non-normalized volume trends as VOLUME_BIAS.
5. Build competing mechanism hypotheses for remaining unexplained gaps (each hypothesis states mechanism, evidence FOR, evidence AGAINST, and what observation would FALSIFY it).
6. Rank hypotheses by Evidence Convergence (number of independent streams supporting after population/window alignment) x Potential Impact (affected step traffic share) — never rank purely by loudest stakeholder.
7. Recommend minimal next diagnostic or falsification action per top hypothesis (specific funnel event split by device, replay sample filter, or targeted 5-person mobile task script) and label unresolved questions [UNRESOLVED].

## STOP and escalation
- STOP before redesigning UI based on one unverified anecdote or unnormalized support ticket count alone.
- Never fabricate conversion rates, ticket rates, or participant counts; mark missing denominators [UNRESOLVED].
- STOP if funnel event tracking is broken or double-firing — flag instrumentation failure and route to analytics instrumentation owner before interpreting drop-off.
- ESCALATE to product manager when funnel drop-off coincides with pricing/payment or outage changes confounding UX interpretation.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Scope & Context Normalization table per evidence stream (population, device, version, window, n)
- Contradiction Matrix (claim pair, values+locators, divergence classification tag, resolution status)
- Ranked Hypothesis Ledger (H1, H2... with mechanism, supporting evidence, counter-evidence, falsifier, priority rank)
- Next Diagnostic Actions with exact splits/scripts and `[UNRESOLVED]` open questions
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If funnel event definitions are undocumented, inspect query/filter strings and mark event semantics [UNVERIFIED] until analytics owner confirms.
- When only screenshots of analytics dashboards exist without raw data, transcribe visible axis values labeled approximate and flag export request.
- If usability participant profiles are not reported, assume representativeness unknown and do not project task success rates to general traffic.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
