---
name: backtest-bias-auditor
description: Audit quantitative trading and strategy backtest scripts (.py, .ipynb) for silent statistical biases that inflate simulated returns, including lookahead bias (negative shift, centered rolling windows, full-dataset scaling before splits, same-bar execution without signal lag), zero or missing transaction and slippage cost models, static survivorship-biased ticker universes, and unseeded stochastic simulations. Use when reviewing trading strategies, quant research notebooks, or historical performance simulations before paper or live deployment. Do not use for executing live brokerage orders or giving personal investment advice, auditing SaaS revenue financial models, auditing ML image/text classification JSONL splits, or auditing SQL query indexes.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "quant,backtest,lookahead,survivorship,slippage,notebook,trading,statistics"
  status: "VERIFIED"
---

# backtest-bias-auditor

Audit quantitative trading and strategy backtest code deterministically before trusting simulated Sharpe ratios, drawdowns, or cumulative returns. Detect lookahead leakage, missing execution friction, survivorship bias, and unseeded randomness without executing untrusted strategy code or placing orders.

## Inputs Expected

- Target script, Jupyter notebook, or directory path (`<target-path>`): `.py`, `.ipynb`, or folder containing backtest code.
- Optional strategy description noting execution timing (open vs. close), rebalance cadence, and universe source (point-in-time vs. current index constituents).
- Optional inline code snippet or notebook cell dump when local verifier execution is unavailable.

## Abstract Capability Contract

- `list_workspace`: enumerate `.py` and `.ipynb` backtest files without executing strategy code.
- `read_target`: inspect imports, feature transforms, signal lagging, split boundaries, cost assumptions, and universe definitions read-only.
- `search_corpus`: check companion configs, fee schedules, or universe metadata referencing delisted assets and point-in-time snapshots.
- `run_verifier`: execute `scripts/audit_backtest_bias.py` in `--dry-run` or strict mode to collect deterministic AST findings.
- `verify_state`: confirm exact file/cell/line locations, offending AST patterns, and raw verifier JSON output before finalizing verdicts.
- `emit_report`: output a prioritized bias verdict (`CLEAN`, `BIASED-WARN`, `BLOCKED`) with minimal leak-free remediation diffs.

## Execution Protocol

1. Load `references/backtest-bias-rules.md` for the `CRITICAL` / `MODERATE` / `MINOR` bias taxonomy, lookahead patterns, execution-cost defaults, and point-in-time universe checks.
2. Run the deterministic read-only AST verifier first via `run_verifier`:
   - `python scripts/audit_backtest_bias.py <target-path> --dry-run --format json`
   - Never execute candidate trading scripts or notebooks directly during audit; inspect statically via AST.
   - To enforce a non-zero exit gate on `CRITICAL` lookahead findings in CI or research sign-off, re-run without `--dry-run`: `python scripts/audit_backtest_bias.py <target-path> --format json`.
3. Inspect lookahead and temporal leakage findings via `verify_state`:
   - Reject negative shifts (`shift(-N)`), centered rolling windows (`rolling(..., center=True)`), and full-series scaling (`fit_transform`, `zscore`, `normalize`) applied outside expanding or walk-forward splits.
   - Verify trade signals are lagged before multiplying same-bar returns (`signal.shift(1) * returns`).
4. Review execution realism and universe bias:
   - Flag explicit zero friction (`commission=0`, `fee=0`, `slippage=0`) or strategies computing returns/Sharpe with no cost model.
   - Flag hardcoded static ticker lists lacking delisted or point-in-time universe documentation.
   - Check stochastic simulations (Monte Carlo, bootstrap) for explicit random seeds (`seed(...)`, `default_rng(...)`).
5. Emit the structured audit report using the Output Contract below with concrete point-in-time fixes.

## STOP and Escalation Rules

Emit `[ESCALATE]` and halt deployment-readiness sign-off instead of guessing when:

1. **Missing or unparseable source**: No `.py` or `.ipynb` file or code excerpt is supplied, or syntax errors prevent reliable AST inspection.
2. **Live brokerage or personal advice request**: The user asks to execute live orders, connect brokerage credentials, or give personalized investment advice.
3. **Unverifiable external data feed**: Strategy loads precomputed features/signals from an opaque binary or remote feed whose temporal alignment and point-in-time lineage cannot be audited.
4. **Silent override of critical bias**: The user asks to suppress `LOOKAHEAD_SHIFT`, `CENTERED_ROLLING_WINDOW`, or `FULL_DATASET_SCALING` findings without fixing the causal leak or documenting why the call is strictly label-only evaluation.
5. **Post-compaction drift**: During multi-notebook audits or after context compaction, stop before issuing a clean verdict until notebook cell state and verifier JSON are re-anchored from disk.

Escalation payload:
`[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`

## Degraded-Mode Fallbacks

- **No local script execution (`run_verifier` unavailable):** Apply `references/backtest-bias-rules.md` manually to the supplied code or notebook cells, print `python scripts/audit_backtest_bias.py <target-path> --dry-run --format json`, and tag verifier status `[UNVERIFIED-LOCAL-RUN]`.
- **Large notebook or multi-file research repo:** Audit one file or cell batch per pass and emit plain lines:
  `SEV: <CRITICAL|MODERATE|MINOR> | CODE: <id> | LOC: <file#cell:line> | FIX: <minimal causal fix>`
- **Post-compaction re-anchoring:** After compaction or session reset on a multi-notebook audit, re-anchor via `read_target` on the target file list and offending cells, and re-run `verify_state` on the latest verifier JSON output on disk before summarizing verdicts.

## Output Contract

```markdown
## Backtest Bias Audit - <target>

### Verdict & Summary
- Verdict: `CLEAN` | `BIASED-WARN` | `BLOCKED`
- Verifier status: `PASS` | `FAIL` | `[UNVERIFIED-LOCAL-RUN]`
- Counts: `files_checked=<n> | cells_checked=<n> | critical=<n> | moderate=<n> | minor=<n>`

### Findings
| Severity | Code | Location | Evidence | Minimal Causal Fix |
| :--- | :--- | :--- | :--- | :--- |

### Remediation Priority
1. **Eliminate future leakage**: remove negative shifts, centered windows, and full-sample scaling; apply walk-forward or expanding splits.
2. **Enforce execution realism**: add explicit commission, spread, and slippage parameters and lag signals to next-bar execution.
3. **Control universe & reproducibility**: switch to point-in-time constituents including delistings and seed stochastic routines.

### Escalations & Gaps
- Any `[ESCALATE]` items, unparseable cells, or external feature-lineage assumptions.
```

## Gotchas

- **Label construction vs. feature generation:** Calling `shift(-1)` strictly to create a supervised target label `y` is valid only if `y` is never fed into features, thresholds, or signal logic; verify downstream usage before waiving.
- **IPython magics in `.ipynb` cells:** Lines starting with `%` or `!` break raw `ast.parse`; comment them out while preserving line numbers so reported locations match the notebook cell.
- **Scaling inside loops vs. globally:** `StandardScaler().fit_transform(X_train)` inside a walk-forward fold is leak-free, whereas fitting on the entire `df` before splitting leaks future mean and variance.
- **Survivorship hides tail risk:** Backtesting today's S&P 500 tickers over 15 years drops bankrupt and delisted firms, systematically inflating returns and understating drawdowns.
