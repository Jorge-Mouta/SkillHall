---
name: shoot-call-sheet-auditor
description: "Audits location shoot call sheets for timing infeasibility across travel turnarounds, daylight windows, permit limits, and weather contingency Use when you have a draft shoot schedule, location move plan, and shot-list durations and need to check whether the planned day is physically executable Do not use for planning creative shot composition or focal lengths (route to arts/photography-shot-planner), booking crews or vehicles, or giving legal permit advice."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "call-sheet,shoot-logistics,daylight-window,turnover-time,contingency-plan"
  status: "VERIFIED"
---

# Shoot Call Sheet Auditor

A call sheet fails on geography and clock math, not on camera taste. Audit movement, setup, teardown, and daylight against real windows, and make the weather trigger quantitative. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Draft call sheet with crew call time, wrap time, meal timing, and location blocks
- Location-to-location travel times and load-in/load-out durations supplied by production
- Shot list with estimated setup + shoot duration per setup and lighting dependency (daylight, golden hour, night)
- Permit windows, curfews, weather forecast triggers, and backup interior location options

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `check_ref` to verify cumulative schedule math (travel + load-in + setups + meals + wrap) against permit and daylight windows.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Lay out the day sequentially on a single timeline starting from crew call time, including load-in, camera/lighting setup, shot execution, load-out, and inter-location travel for every block.
2. Enforce non-negotiable welfare and rule blocks: required meal break duration and latest meal start, turnaround windows from prior day wrap, and permit start/end limits — flag any violation as RULE_CONFLICT.
3. Check light-dependent setups against supplied sunrise/sunset/golden-hour times: compute whether golden-hour or exterior daylight setups land inside their valid light windows and label early/late spillover as LIGHT_MISS.
4. Compute setup density: sum (setup time + shoot duration) per setup plus changeover overhead; flag any block where planned setups exceed available window time by computing exact minute shortfall (TIME_OVERBOOKED).
5. Audit weather contingency triggers: require measurable trigger thresholds (for example sustained wind >= 25 mph, rain probability >= 70% at 06:00 check, lightning within 10 miles) plus a decision time and named decider (1st AD / producer), and verify backup location/shot list can actually cover scheduled hours.
6. Check crew and equipment single points of failure on call sheet: one camera operator scheduled on two locations 30 minutes apart, generator power not allocated for night setups, or vehicle count insufficient for crew transport.
7. Deliver prioritized call-sheet repairs with exact time shifts and explicit trade-offs (drop setup IDs X, move location block to day 2, or swap interior backup earlier) without booking or editing vendor contracts.

## STOP and escalation
- STOP if travel times, sunrise/sunset times, or permit windows are missing for time-critical moves; mark those windows [UNRESOLVED] rather than inventing geography or astronomy numbers.
- Never shorten legally/contractually mandated meal or rest breaks to make math fit; flag RULE_CONFLICT and require producer decision.
- STOP before booking locations, cancelling crew, or authorizing overtime spend — deliver feasibility findings only.
- ESCALATE to producer and 1st AD when mandatory hero shots cannot fit inside daylight and permit windows even after dropping optional setups.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Sequential audited timeline (start-end, block, duration, cumulative buffer, status tag)
- Infeasibility findings with minute shortfalls (TIME_OVERBOOKED, LIGHT_MISS, RULE_CONFLICT, TRAVEL_SQUEEZE)
- Weather go/no-go trigger table (measurable threshold, decision time, decision owner, verified backup plan)
- Repair options with exact time changes and dropped/relocated setup IDs for producer decision
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If setup durations are rough estimates from directors rather than measured crew benchmarks, label durations [ASSUMED] and add a stated sensitivity check (+25% duration scenario).
- When traffic conditions are unknown for inter-location travel, flag travel time as base estimate without traffic buffer and recommend adding contingency margin rather than assuming zero traffic.
- If weather forecast is not supplied, audit only trigger logic and backup plan completeness — mark actual weather probability [UNRESOLVED].
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
