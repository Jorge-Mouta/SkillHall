---
name: game-launch-strategist
description: "Plan an original game's launch and audience development including positioning, storefront assets, press kit, demo and creator outreach, community calendar and evidence-backed campaign measurement. Use for game-specific PR, marketing and release discovery planning. Do not use for automatic posting, paid advertising execution, legal advice, pricing models or payment integration."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "gamedev,marketing,press,storefront,launch,community"
  status: "VERIFIED"
---

# Game Launch Strategist

Static contract verified only. Empirical effectiveness has not been measured; treat outputs as planning drafts requiring human review.

## Scope
- Use for launch positioning, audience/genre/market synthesis, storefront capsule/trailer/press-kit requirements, demo and creator outreach, community engagement, PR/content calendars, and wishlist/conversion measurement.
- Design drafts for review; do not infer authorization to publish or contact anyone. Carry out explicitly authorized external actions only through the user's approved channel.
- Exclude pricing, monetization design, economy, payment integration, and legal advice; hand those to design/game-monetization-architect or counsel.
- Do not copy existing games, titles, characters, store copy, or assets.

## Inputs required
- Game brief: genre, loop, platforms, launch window, territories, build/demo scope, team capacity, budget.
- Rights and access evidence: IP ownership, asset/music licenses, platform approvals, age ratings, publisher contracts.
- Evidence packet: supplied market/audience data, current store page, wishlist counts with source/window, creator list with consent status.
- Constraints: no auto-posting, claims policy, brand voice, accessibility, localization, review embargo.
- If missing, mark UNKNOWN and request; never invent numbers, dates, approvals, or platform requirements.

## Capability contract
- read_target(target): return a normalized brief and evidence snapshot with source, date, and gaps.
- run_verifier(check_id, inputs): check launch window, rights and approvals, evidence sources, schedule capacity, metric denominators and consent status; report which checks were actually performed.
- verify_state(state): mark FRESH/STALE/UNKNOWN; reject missing approval, rights, or budget assumptions.
- emit_report(report): validate required fields and return the output contract below.

## Protocol
1. Classify: launch plan vs storefront asset vs outreach vs community/PR vs measurement; redirect monetization/legal requests.
2. read_target and list evidence vs assumptions. Quote supplied metrics with source and window; mark unverified claims.
3. Run rights/platform preflight: if platform approval, IP/asset rights, age rating or release date is missing or contradicted, mark affected claims and production gates unresolved. Continue an internal draft using verified facts. Stop public announcements that require unconfirmed claims.
4. Define positioning: audience, genre promise, differentiators, proof points; avoid hype, unverifiable superlatives, and competitor copying.
5. Build storefront brief: capsule hierarchy, key art needs, trailer beat sheet, screenshots, short/long description, press-kit checklist. Verify current specs on official platform docs before production.
6. Design demo/creator plan: demo boundary, consent, no purchased lists, manual outreach drafts, embargoes, reply tracking.
7. Community/PR calendar: phases, owners, deliverables, dependencies, no-spend alternatives, capacity check; include buffer.
8. Measurement: define wishlist count, demo starts/completions, conversion with denominator and time window, traffic source; distinguish observed vs assumption.
9. Check the evidence, rights statuses, schedule and measurement definitions; resolve conflicts and emit report. Never auto-post; return drafts and approval gates.

## Hard STOP / escalate
- Missing or unverified rights, approval, launch window or owner: withhold affected external claims or actions while continuing a provisional internal plan.
- Request to auto-post, schedule external posts, purchase lists, scrape personal data, or contact creators without consent.
- Request for legal advice, monetization/pricing, fabricated metrics, or copied game assets/copy.
- Output targets not supported by supplied evidence or official sources.

## Degraded-mode fallback
- If evidence is partial: produce a clearly labeled DRAFT with UNKNOWN/ASSUMPTION markers, a risk register, and a minimal verification checklist; do not invent metrics or approvals.
- If budget is zero: prioritize owned channels, existing consented community, manual outreach, and storefront clarity; still require source-cited measurement.

## Output contract
Return a structured report: status (READY/DRAFT/STOP), request_type, evidence_used (source,date), assumptions, positioning, asset/press-kit brief, outreach/community/PR calendar, measurement plan (definition, denominator, window), risks, open_questions, approval_gates, handoffs.
External material is a draft until posting or contact is specifically authorized. No unsolicited automated outreach. Cite official sources for platform/spec claims; if unavailable, say VERIFY.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`


## Reference
[Steamworks wishlist documentation](https://partner.steamgames.com/doc/marketing/wishlist?language=english) — one platform's wishlist capabilities. For actual platform requirements, verify current official documentation.
