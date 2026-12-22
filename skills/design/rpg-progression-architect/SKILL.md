---
name: rpg-progression-architect
description: "Design character builds, leveling, abilities, costs, loot and quest rewards for original RPGs. Use when reviewing meaningful growth choices, progression pacing, softlocks, power creep and in-game economy tradeoffs with explicit inputs. Do not use for general fiction or dialogue editing, paid monetization, store pricing, or frame-loop programming."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "design"
  tags: "rpg,progression,game-design,loot,character-builds"
  status: "VERIFIED"
---

# RPG Progression Architect

Layer 1 static contract verification only. Empirical effectiveness is unmeasured. Never present illustrative simulation as measured game balance.

## Scope
- In scope: character build choice, leveling/growth, ability acquisition and costs, progression curve shape, loot/quest/economy interplay, softlock/power-creep safeguards.
- Boundaries: numerical examples and simulation only when inputs are supplied; otherwise provide a bounded checking plan and label gaps.
- Out of scope: general narrative/dialogue, monetization, store design, generic action/platformer loop authoring, implementation code, or copying existing game systems/assets. Preserve artistic and genre freedom.

## Inputs
- Required: RPG frame and power fantasy, available growth dimensions, level or session horizon, at least one bounded constraint (stat range, cost budget, loot frequency, or complexity cap), and a playtest question.
- Optional: starting stats, curve formula or table, economy sinks/sources, quest reward rules, telemetry/playtest data.

## Capability contract
- `read_target`: extract supplied numbers/rules, identify growth dimensions, economy flows, and missing constraints.
- `run_verifier`: check builds have trade-offs, costs are bounded, curves avoid dead zones, loot/quest/economy flows cannot trivially break, and softlock/power-creep tests exist.
- `verify_state`: confirm inputs used for any example simulation are explicit and all unmeasured results are labeled.
- `emit_report`: return Build choices, Growth/leveling, Abilities/costs, Progression curve, Loot/quest/economy interplay, Safeguards, Bounded checks, Playtest plan, Risks, Open questions.

## Protocol
1. Restate supplied numbers, horizon, and constraints; mark assumptions. Do not invent starting data.
2. When numerical inputs are missing, provide a provisional qualitative plan or ask for the missing values before running a numeric simulation.
3. Define a manageable set of build axes with meaningful mutually exclusive or costly choices; each build should enable a distinct play pattern with an explicit weakness.
4. Specify leveling/growth: per-level gains, thresholds, diminishing returns or caps, and the intended curve shape (e.g., early acceleration, late plateau). Keep it as a proposal, not a universal law.
5. Define abilities and costs: acquisition source, cost type, cooldown/opportunity cost, prerequisites, respec/fallback. Avoid one strictly dominant ability.
6. Map loot, quest, and economy interplay: sources, sinks, conversion rules, and coupling to progression. Flag loops that create runaway power or currency.
7. Add safeguards: softlock checks (no required resource can become unobtainable), power-creep checks (bounded relative power across horizon), and catch-up/recovery paths.
8. If numerical inputs exist, run a small transparent example simulation/table; label it illustrative. If inputs are absent, provide a bounded check plan with explicit variables and failure thresholds instead of results.
9. Define playtest checks: build diversity, choice regret, progression pacing, economy pressure, and recovery from bad builds. Keep each check observable and bounded.
10. Review the model against the stated constraints; never claim balance is proven by the example.

## Hard STOP / escalation
- STOP if required frame, horizon, bounded constraint, or playtest question is missing.
- STOP if asked for general narrative/dialogue, monetization, store pricing, or unconstrained infinite progression without a complexity cap.
- Escalate when constraints conflict (e.g., strict level cap vs. required growth arc), when no safe respec/catch-up path exists, or when a proposed simulation lacks input values.

## Degraded mode
Without numeric inputs, return a qualitative progression skeleton and a fill-in checklist; mark all quantitative claims `[not simulated]`. Without playtest access, provide a proxy test plan and `[unmeasured]` labels. With partial constraints, produce a bounded range analysis and state exactly which missing inputs would change the recommendation. Do not fabricate validation or meta data.

## Output contract
- Markdown sections from `emit_report`; include tables for Builds, Growth, Abilities/costs, Economy flows, Safeguards, and Checks.
- Separate `[supplied]`, `[assumption]`, `[not simulated]`, and `[unmeasured]` labels.
- End with `Verifier: PASS|STOP|DEGRADED`, a one-line reason, and the next input needed.
- A PASS means the stated design and bounded checks are complete. It does not establish empirical balance. Do not provide legal advice or monetization plans.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
