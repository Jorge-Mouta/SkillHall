# Backtest Bias Rules Reference

Deterministic static-analysis rules and causal remediation patterns for `backtest-bias-auditor`.

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Lookahead and Temporal Leakage Rules](#lookahead-and-temporal-leakage-rules)
- [Transaction Costs and Execution Realism](#transaction-costs-and-execution-realism)
- [Survivorship Bias and Universe Construction](#survivorship-bias-and-universe-construction)
- [Reproducibility and Randomness](#reproducibility-and-randomness)
- [Notebook Cell Handling](#notebook-cell-handling)

## Severity Taxonomy

| Severity | Definition | Typical Findings | Default Action |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Causal violations that leak future prices, labels, or full-sample statistics into historical decisions, invalidating simulated performance. | `LOOKAHEAD_SHIFT`, `CENTERED_ROLLING_WINDOW`, `FULL_DATASET_SCALING`, `SAME_BAR_EXECUTION`. | Block sign-off (`BLOCKED`); fix causal timing and re-run backtest before interpreting metrics. |
| `MODERATE` | Economic or universe distortions that systematically overstate profitability or understate drawdown. | `ZERO_EXECUTION_COST`, `MISSING_COST_MODEL`, `STATIC_TICKER_UNIVERSE`. | Return `BIASED-WARN`; add realistic friction and document point-in-time universe provenance. |
| `MINOR` | Reproducibility gaps affecting stochastic tests or parameter-stability simulations. | `UNSEEDED_RANDOMNESS`. | Pin explicit seeds for reproducible reruns. |

## Lookahead and Temporal Leakage Rules

### 1. Negative Shift (`LOOKAHEAD_SHIFT` — `CRITICAL`)
- **Pattern:** `.shift(-1)`, `.shift(periods=-5)`, or any negative literal passed to `.shift(...)`.
- **Why it breaks validity:** Pulls future bar values into the current timestamp, giving the strategy clairvoyance.
- **Fix:** Use causal lags (`shift(1)`, `shift(k)` with `k >= 1`). If used strictly to build a supervised target label `y`, isolate it inside the label-only pipeline and verify no feature or trading signal reads `y`.

### 2. Centered Rolling Window (`CENTERED_ROLLING_WINDOW` — `CRITICAL`)
- **Pattern:** `.rolling(..., center=True)`.
- **Why it breaks validity:** Includes `window // 2` future observations when computing the statistic at time `t`.
- **Fix:** Remove `center=True` (default `False`) so rolling statistics depend strictly on `[t - w + 1, t]`.

### 3. Full-Dataset Scaling / Normalization (`FULL_DATASET_SCALING` — `CRITICAL`)
- **Pattern:** Calling `.fit_transform(...)`, `zscore(...)`, or `normalize(...)` on full series/dataframes (`df`, `prices`, `returns`, `features`, `X`) before splitting or without an expanding/walk-forward window.
- **Why it breaks validity:** Leaks future mean, variance, min, and max into earlier trades.
- **Fix:**
  - For ML models: use `TimeSeriesSplit` or walk-forward folds; call `scaler.fit(X_train)` and `scaler.transform(X_test)`.
  - For time-series signals: use `df.expanding().mean()` / `df.expanding().std()` or strictly backward `rolling(window)`.

### 4. Same-Bar Execution Without Signal Lag (`SAME_BAR_EXECUTION` — `CRITICAL`)
- **Pattern:** Computing `signal * returns` (or `position * pct_change`) where the signal is derived from bar `t` close and multiplied by bar `t` return with no `.shift(1)` lag.
- **Why it breaks validity:** Assumes executing at bar `t` open/close using information only known after bar `t` closes.
- **Fix:** Lag trading positions by at least one bar (`signal.shift(1) * returns`) or model next-bar open fills explicitly.

## Transaction Costs and Execution Realism

- **`ZERO_EXECUTION_COST` (`MODERATE`):** Explicit `commission=0`, `commission_bps=0`, `fee=0`, `fees=0`, `transaction_cost=0`, `slippage=0`, `slippage_bps=0`, or `spread=0`.
- **`MISSING_COST_MODEL` (`MODERATE`):** Strategy computes portfolio returns, equity curve, PnL, or Sharpe ratio without referencing any commission, fee, spread, or slippage term.
- **Fix:** Model explicit per-trade commission/fees, bid-ask spread, and slippage proportional to turnover (e.g., `turnover * (commission_bps + slippage_bps) / 10_000`) and report both gross and net performance.

## Survivorship Bias and Universe Construction

- **`STATIC_TICKER_UNIVERSE` (`MODERATE`):** Hardcoded list, tuple, or set of 3+ uppercase ticker symbols (e.g., `["AAPL", "MSFT", "GOOGL", "AMZN"]`) with no `point_in_time`, `pit_universe`, `delisted`, or `survivorship` note in the module.
- **Why it breaks validity:** Selecting today's liquid survivors omits bankrupt, acquired, and delisted tickers, inflating historical CAGR and masking tail losses.
- **Fix:** Load constituents from a point-in-time historical universe table that retains delisted securities and includes delisting returns.

## Reproducibility and Randomness

- **`UNSEEDED_RANDOMNESS` (`MINOR`):** Uses Python `random` or `numpy.random` (`np.random`) without calling `seed(...)` or constructing `default_rng(<seed>)`.
- **Fix:** Pass an explicit integer seed (e.g., `rng = np.random.default_rng(42)`) so Monte Carlo and bootstrap results reproduce across runs.

## Notebook Cell Handling

- Parse `.ipynb` JSON read-only and extract only cells where `cell_type == "code"`.
- Join `source` lists cleanly and mask IPython magic lines (`%...`, `!...`) with leading `# ` comments so line numbers stay aligned with the original notebook cell.
- Never execute notebook cells, pickle loads, or dynamic code strings during bias auditing.
