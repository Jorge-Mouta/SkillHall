---
name: multiplayer-netcode-auditor
description: "Audits real-time multiplayer netcode for authority, input validation, prediction and reconciliation, interpolation, disconnect handling, and lag-simulation evidence. Use when reviewing game network state synchronization, authoritative input paths, or reconnect behavior in gameplay code. Do not use for transport or codec implementation, or for MMO persistence architecture."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "code"
  tags: "multiplayer,netcode,authority,reconciliation,lag-simulation"
  status: "VERIFIED"
---

# Multiplayer Netcode Auditor

Review real-time state sync and authoritative input validation with concrete evidence. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Netcode source and diffs for the affected path
- State schema, tick model, and latency configuration
- Lag-simulation, reconnect, or packet-loss logs
- Authority and protocol notes

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. State the authority model per entity and identify which client messages mutate state.
2. Trace each client input to server validation: finite values, range, rate budget, tick ownership, and rejection behavior.
3. Review prediction and reconciliation: snapshot acknowledgment tick, replay of unacknowledged inputs, and bounded error correction.
4. Review interpolation and extrapolation buffers, playout delay, extrapolation caps, and recovery smoothing under jitter.
5. Check disconnect and rejoin handling for session epochs, idempotent spawning, stale-input rejection, and state cleanup.
6. Verify lag simulation is deterministic and seeded, and covers latency, jitter, loss, reordering, and duplication.
7. Report findings ranked by player impact with code evidence and minimal fixes; mark missing runtime evidence as unverified.

## STOP and escalation

- Source or diff for the netcode path is missing; return a provisional audit with the evidence requested.
- Authority model is undocumented or contradictory; request clarification instead of inferring hidden server behavior.

## Output contract

- Findings ranked by player impact with file or symbol evidence
- Explicit authority and validation verdict for each input path
- Concrete lag, reconnect, and reconciliation test matrix
- Unverified claims and missing evidence listed separately

## Degraded-mode fallback

- If runtime logs are absent, provide a deterministic lag-test plan and mark runtime claims unverified.
- If only client code is available, audit client assumptions and flag server validation as unverified.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
