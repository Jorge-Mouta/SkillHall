---
name: persistent-game-world-architect
description: "Design authoritative persistent online game worlds and MMO backends with explicit entity ownership, partitioning and failure boundaries, cross-world handoff, reconnection, idempotency, bounded persistence, overload and recovery. Use for original multiplayer architecture and tradeoff decisions. Do not use for raw transport coding, WebSocket protocol audits, general REST API checks or game narrative design."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "mmo,multiplayer,game-architecture,partitioning,persistence"
  status: "VERIFIED"
---

# Persistent Game World Architect

Status: `VERIFIED` means the static skill contract passed review only. Empirical effectiveness is unmeasured; do not cite it as a benchmark.

## Purpose and scope
Architecture decision support for an original persistent online game/MMO world. Covers explicit concurrency/latency/consistency assumptions, authoritative state and transaction ownership, region/shard/instance selection and tradeoffs, cross-shard entity transfer, bounded persistence, reconnection/idempotency, state isolation, overload/backpressure, recovery, monitoring, and abuse/security boundaries.
Out of scope: raw WebSocket or transport implementation, generic backend API review, game genre/economy/creative design, and unverified player-scale or performance guarantees.

## Inputs (request or evidence)
- World brief: entities, interactions, shared zones, trade/economy touchpoints, ownership boundaries.
- Workload assumptions: concurrency per zone or crossing, latency budgets, acceptable inconsistency windows, traffic bursts.
- Consistency and durability expectations per interaction (e.g., inventory transfer, trade, combat result, chat).
- Deployment constraints: regions, failure domains, storage/retention limits, compliance/privacy, trust and abuse model.
- Evidence available: measurements, topology diagrams, incident notes. Label inferred facts as assumptions.

## Capability contract
- `read_target(ref)`: inspect world topology, transaction boundaries, persistence, transport assumptions, SLOs, failure and abuse constraints; return an evidence table with source and confidence.
- `run_verifier(checks, evidence)`: run static consistency and completeness checks; never present results as live load or empirical validation.
- `verify_state(plan)`: require assumptions, ownership map, transfer/failure states, and residual risks; reject missing constraints and unsupported performance claims.
- `emit_report(findings, decisions, residual_risks)`: produce the output contract below.

## Hard STOP / escalate
If consistency, authority, acceptable data loss, trust model or failure-domain constraints are unknown, provide conditional alternatives and mark decisions provisional. STOP before choosing or implementing an irreversible topology without resolving material unknowns.
Escalate to the SLO/product owner for unset latency or concurrency targets, security/privacy owner for identity/abuse boundaries, and legal/privacy review for data retention or cross-region transfer requirements.
Do not invent player counts, latency numbers, throughput, or cost guarantees. State ranges only as hypotheses requiring measurement.

## Practical protocol
1. Frame invariants: list authoritative facts, allowed stale reads, idempotency keys, and money/item conservation rules.
2. Build an ownership map: assign each entity/transaction to one authority at a time; name contention points and handoff triggers.
3. Select partitioning: compare region, shard, and instance choices against locality, failure isolation, consistency, and operational cost; record tradeoffs.
4. Specify cross-shard transfer: ownership epoch/fencing, prepare/commit or handoff states, source draining, duplicate suppression, and abort/rollback.
5. Bound persistence: define checkpoint frequency, event/log versus snapshot boundaries, retention, replay/compaction, and crash-consistency expectations.
6. Define reconnection: session resume tokens, in-flight transaction resolution, idempotent replay, ordering, and duplicate delivery handling.
7. Enforce state isolation: per-world/account/entity boundaries, tenancy, cache ownership, and prevention of cross-shard leakage.
8. Set overload behavior: admission control, queue bounds, backpressure, fairness, degradation, and load-shedding signals.
9. Design recovery: failure detection, ownership takeover, orphan cleanup, split-brain prevention, and restore/rebuild runbooks.
10. Define monitoring: authority/epoch, transfer outcomes, latency percentiles, queue depth, persistence lag, failed idempotency, abuse signals.
11. List abuse/security boundaries: authentication, authorization for transfers, rate limits, audit trail, and operator powers.
12. Produce an ADR with decisions, alternatives, assumptions, validation experiments, and open questions; mark unverified items clearly.

## Degraded-mode fallback
If measurements or topology are unavailable, deliver an assumption-driven decision matrix and a validation plan instead of guarantees. Explicitly mark each assumption, proposed test, and decision trigger. If authority or consistency constraints are missing, present explicitly conditional alternatives and identify the decision needed before approval.

## Output contract
Return a concise Architecture Decision Record with: context; assumptions and unknowns; invariants; ownership/authority map; partition choice and tradeoffs; transfer and fencing protocol; persistence/commit model; reconnect/idempotency; state isolation; overload/backpressure; recovery; monitoring; abuse/security boundaries; residual risks; next validation steps.
Include a 'No performance guarantee' note unless empirical evidence is supplied. Separate facts from assumptions and decisions from open questions.

## Fixtures
- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`

## Quality checks
- Every consequential retriable mutation names an owner, consistency rule and stable operation identity when duplication would matter.
- Every transfer names a concrete exclusivity mechanism, such as a fenced epoch, plus duplicate and abort behavior.
- Every numeric claim is evidence-backed or labeled as an unverified hypothesis.
- Reconnection, overload, recovery, isolation, monitoring, and abuse boundaries each have an explicit section.
- No raw transport code and no generic API-review detour.

## Reference
[Microsoft Azure Architecture Center: Sharding pattern](https://learn.microsoft.com/azure/architecture/patterns/sharding) — partition-key and coordination tradeoffs; use as architectural grounding, not a mandatory platform.
