---
name: forecast-validation-auditor
description: "Reviews supplied forecasts and backtests for window consistency, target leakage, baseline comparison, recomputed error metrics, slice performance, uncertainty, and drift. Use when a forecast accuracy claim or backtest needs validity review. Do not use for investment or trading backtests, model tuning, or forecasting from scratch."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "forecast-validation,backtesting,leakage,error-metrics,drift"
  status: "VERIFIED"
---

# Forecast Validation Auditor

Audit forecast backtests, leakage, baselines, error metrics and slices, uncertainty, and drift without investment advice. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Forecast and actual series with forecast origins and horizons
- Backtest window definition and feature or preprocessing notes
- Baseline forecast or benchmark specification
- Error metrics, uncertainty intervals, and slice definitions

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Map forecast origins, horizons, backtest windows, and target series; verify no test-period actuals enter features or preprocessing.
2. Recompute error metrics from supplied forecast and actual pairs; check per-period and aggregate MAE, RMSE, or MAPE with zero handling noted.
3. Identify the baseline (naive, seasonal, or pre-specified) and compare on identical windows; flag if none is supplied.
4. Inspect slices such as seasonality, recent period, and segment; do not let overall averages hide tail or recent error.
5. Assess uncertainty and stability from supplied intervals or error dispersion; label provisional if absent.
6. Report validity limits and verification status; exclude investment or trading recommendations.

## STOP and escalation

- Backtest windows, leakage, baseline, and error slices are reviewed; deliver a validated or provisional assessment.
- If baseline is missing, report error only and mark comparative skill unverified.
- If leakage is found, stop any comparative claim and require a clean rerun; a provisional diagnostic is acceptable.

## Output contract

- Leakage and backtest-window audit
- Recomputed error table overall and by slice
- Baseline comparison or missing-baseline flag
- Uncertainty, drift, and deployability caveat

## Degraded-mode fallback

- If forecast origins are undocumented, treat the backtest as leakage-risk and report provisional findings.
- When intervals are absent, use error dispersion if supplied; otherwise mark uncertainty unassessed.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
