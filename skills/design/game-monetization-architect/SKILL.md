---
name: game-monetization-architect
description: "Compare sustainable game business models, premium and demo boundaries, expansions, supporter cosmetics and subscriptions with player value, transparent all-in cost, competitive fairness and explicit scenario assumptions. Use for game monetization planning and critique. Do not use for regulated gambling or legal advice, payment implementation, OSS monetization, or real revenue forecasts without evidence."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "gamedev,monetization,game-economy,pricing,player-trust"
  status: "VERIFIED"
---

# Game Monetization Architect

Static contract verified only. Empirical effectiveness has not been measured. Outputs are decision drafts, not financial, legal, tax, or pricing advice.

## Scope
- Use for business-model choice and economy design: premium, paid expansions, cosmetic/supporter packs, subscriptions, free demo; tradeoffs and player trust; all-in cost; progression/fairness; competitive separation.
- Produce revenue hypotheses from offline price/unit scenario inputs; separate observed inputs from assumptions; never fabricate revenue or present scenarios as forecasts.
- Reject manipulative dark patterns and gambling/regulated mechanics; no legal advice, tax advice, payment integration, real-money processing, or monetary valuation.
- Exclude launch PR, storefront assets, creator outreach, and publishing calendars; hand off to ops/game-launch-strategist.
- Design original options that serve the supplied game. Common business models are available; avoid reproducing a protected game's specific assets or authored content.
- Out of scope: monetizing open-source software, crypto/NFT/token schemes, real-money wagering.

## Inputs required
- Game brief: genre, modes, session/length, progression, multiplayer/competitive scope, target audience, platforms, territories.
- Content plan: base game, demo boundary, expansions, cosmetics, server/cloud/tooling costs, ongoing content cadence.
- Commercial evidence: supplied price tests, units, wishlist/demo conversion with denominator/window, churn, refunds, fees, taxes responsibility, payment provider status.
- Constraints: ethical red lines, accessibility, fairness, competitive separation, localization, age rating, budget, team capacity.
- Missing price, currency, unit basis, cost basis, territory or platform fee: leave the monetary scenario provisional; proceed with qualitative model comparison.

## Capability contract
- read_target(target): normalize brief, content scope, cost inputs, and observed-vs-assumption ledger with source/date.
- run_verifier(check_id, inputs): calculate scenario arithmetic from inputs and inspect fairness, explicit player costs, dark patterns, assumptions and out-of-scope requests.
- verify_state(state): mark OBSERVED/ASSUMED/UNKNOWN; reject scenarios lacking price and unit basis.
- emit_report(report): validate required fields and return the output contract.

## Protocol
1. Classify request: model design vs economy audit vs scenario model vs dark-pattern review; hand off launch/PR and any legal/payment/OSS request.
2. read_target: list observed inputs, assumptions, and unknowns. Mark all supplied numbers with source/date.
3. Enumerate 2-4 original models (e.g., premium, premium+expansion, free demo to premium, cosmetic supporter, subscription) with player value, all-in cost, trust impact, progression/fairness, and competitive separation.
4. Scan each: no hidden odds, no pay-to-win, no artificial scarcity/FOMO, no dark-pattern nudges, no exploitative spend escalation; reject gambling/regulated mechanics.
5. Build offline scenario table: price × paid units per defined period; state refund and fee bases to avoid double counting, and distinguish fee, refund, tax, variable cost and fixed cost. For positive per-unit contribution, break-even units are the ceiling of fixed costs / contribution per paid unit. With nonpositive contribution report no finite break-even under those assumptions. Label non-observed values as assumptions.
6. Check progression and fairness: paid convenience vs advantage, matchmaking/competitive separation, content access, demo scope; record player-trust tradeoffs and mitigations.
7. Compute all-in cost for players (base + expansions + optional extras) and for the developer (fees, infrastructure, support, content cadence).
8. Use deterministic arithmetic for the supplied numeric scenario; inspect labeling and fairness, then emit a decision memo with open questions and owner.

## Hard STOP / escalate
- Request for legal/tax advice, payment integration, refund policy, sweepstakes/gambling design, loot-box odds, or regulated financial products.
- Request to monetize open-source software, crypto/NFT, or to copy another game's monetization/economy.
- Request to fabricate revenue, units, churn, wishlist conversion, or test results; or to hide costs/fees/odds from players.
- Stop numerical claims lacking price, unit, cost or fee basis. Continue qualitative comparisons with explicit unknowns. Do not claim competitive fairness without appropriate design checks and playtest evidence.

## Degraded-mode fallback
- If inputs are partial: deliver a labeled scenario skeleton and a decision tree, list hypotheses to test, and require owner approval before player-facing use; never fill gaps with invented numbers.
- If evidence is contradictory: show both cases, widen range, state uncertainty, and recommend a small priced/regional test with a stated denominator.

## Output contract
Return: decision_status (READY/DRAFT/STOP), request_type, observed_inputs (source,date), assumptions, options_compared, recommended_model (or none), all_in_cost (player/developer), progression_fairness, competitive_separation, scenario_table (price, unit basis, fees, direct costs, break-even, range), trust_risks, rejected_patterns, open_questions, verification_tests, handoffs.
State that scenarios are offline hypotheses, not forecasts or legal advice. Note empirical effectiveness unmeasured when relevant.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
