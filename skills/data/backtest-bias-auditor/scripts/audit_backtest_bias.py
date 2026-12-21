#!/usr/bin/env python3
"""Deterministic, offline, AST-based quantitative backtest bias auditor.

Python 3.10+ stdlib only. Inspects .py scripts and .ipynb code cells statically.
Never executes candidate strategy code, accesses network, or reads environment variables.

Checks:
  - LOOKAHEAD_SHIFT (CRITICAL): .shift(-N) or negative periods lookahead
  - CENTERED_ROLLING_WINDOW (CRITICAL): .rolling(..., center=True)
  - FULL_DATASET_SCALING (CRITICAL): fit_transform/zscore/normalize without walk-forward/train-split scoping
  - SAME_BAR_EXECUTION (CRITICAL): signal * returns with no .shift(1) lag
  - ZERO_EXECUTION_COST (MODERATE): explicit commission/fee/slippage/spread set to 0
  - MISSING_COST_MODEL (MODERATE): backtest return logic with no fee/commission/slippage/spread model
  - STATIC_TICKER_UNIVERSE (MODERATE): hardcoded 3+ uppercase ticker list without delisted/PIT note
  - UNSEEDED_RANDOMNESS (MINOR): random/np.random usage without seed() or default_rng(seed)

Exit codes:
  0 = --dry-run enabled OR zero CRITICAL findings
  1 = one or more CRITICAL findings (when --dry-run is not set)
  2 = invalid arguments or missing/unreadable target
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, List, Optional, Sequence, Set, Tuple

SEVERITY_RANK = {"CRITICAL": 0, "MODERATE": 1, "MINOR": 2}
TICKER_RE = re.compile(r"^[A-Z]{1,5}(?:\.[A-Z]{1,2}|-USD)?$")

NON_TICKER_TOKENS: Set[str] = {
    "OPEN", "HIGH", "LOW", "CLOSE", "ADJ", "VOL", "OHLC", "OHLCV", "DATE", "TIME",
    "BUY", "SELL", "HOLD", "LONG", "SHORT", "FLAT", "CASH", "USD", "EUR", "GBP", "JPY",
    "TRUE", "FALSE", "NONE", "NULL", "NAN", "INF",
    "GET", "POST", "PUT", "PATCH", "HEAD", "INFO", "WARN", "ERROR", "DEBUG",
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
    "MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN",
    "UTF", "ASCII", "JSON", "YAML", "HTML", "HTTP", "HTTPS", "SQL", "CSV", "TSV",
    "CRITICAL", "MODERATE", "MINOR", "PASS", "FAIL", "BLOCKED", "CLEAN",
    "MIN", "MAX", "MEAN", "STD", "SUM", "VAR", "MEDIAN", "COUNT", "INDEX", "SYMBOL",
}

COST_IDENTIFIERS: Set[str] = {
    "commission", "commission_bps", "commission_rate", "commissions",
    "fee", "fees", "fee_bps", "fee_rate", "trading_fee",
    "slippage", "slippage_bps", "slippage_rate",
    "spread", "spread_bps", "bid_ask", "transaction_cost", "transaction_costs", "tcost", "cost_bps",
}

BACKTEST_INDICATORS: Set[str] = {
    "returns", "ret", "strategy_returns", "strat_ret", "signal", "signals",
    "position", "positions", "pnl", "equity", "equity_curve", "sharpe", "backtest",
    "cumprod", "cumsum", "portfolio_returns",
}

SIGNAL_NAME_HINTS = ("signal", "pos", "position", "weight", "alloc", "trade", "side")
RETURN_NAME_HINTS = ("return", "returns", "ret", "pct_change", "pnl")
SAFE_TRAIN_VAR_HINTS = ("train", "fold", "window", "is_sample", "expanding")
SPLIT_CONTEXT_RE = re.compile(r"(?i)(TimeSeriesSplit|train_test_split|walk_forward|expanding\s*\(|purged|kfold)")
PIT_NOTE_RE = re.compile(r"(?i)(point[-_ ]in[-_ ]time|pit_universe|delisted|survivorship)")
COST_PRESENCE_RE = re.compile(
    r"(?i)\b(commission|commission_bps|fee|fees|fee_bps|slippage|slippage_bps|spread|spread_bps|transaction_cost|tcost|cost_bps|bid_ask)\b"
)


@dataclass
class Finding:
    severity: str
    code: str
    location: str
    message: str
    suggestion: str


def dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def eval_signed_number(node: ast.AST) -> Optional[float]:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = eval_signed_number(node.operand)
        return -inner if inner is not None else None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return eval_signed_number(node.operand)
    return None


def mask_notebook_magics(source: str) -> str:
    out: List[str] = []
    for line in source.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("%") or stripped.startswith("!") or stripped.startswith("?"):
            out.append("# " + line)
        else:
            out.append(line)
    return "\n".join(out)


def is_shifted_expr(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "shift":
            return True
    return False


def expr_hints(node: ast.AST, hints: Tuple[str, ...]) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            low = sub.id.lower()
            if any(h in low for h in hints):
                return True
        elif isinstance(sub, ast.Attribute):
            low = sub.attr.lower()
            if any(h in low for h in hints):
                return True
        elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            low = sub.value.lower()
            if any(h in low for h in hints):
                return True
    return False


def looks_like_ticker_list(node: ast.AST) -> Optional[List[str]]:
    if not isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return None
    if len(node.elts) < 3:
        return None
    symbols: List[str] = []
    for elt in node.elts:
        if not isinstance(elt, ast.Constant) or not isinstance(elt.value, str):
            return None
        val = elt.value.strip()
        if not TICKER_RE.match(val):
            return None
        base = val.split(".")[0].split("-")[0]
        if base in NON_TICKER_TOKENS:
            return None
        symbols.append(val)
    if len(set(symbols)) < 3:
        return None
    return symbols


def analyze_source(
    code: str,
    full_file_text: str,
    loc_prefix: str,
    findings: List[Finding],
    file_state: dict[str, Any],
) -> None:
    try:
        tree = ast.parse(code, filename=loc_prefix)
    except SyntaxError as exc:
        findings.append(
            Finding(
                "MODERATE",
                "PARSE_ERROR",
                f"{loc_prefix}:{exc.lineno or 1}",
                f"Python syntax error prevented full AST analysis: {exc.msg}",
                "Fix syntax error or mask non-Python cell magic before re-running the audit.",
            )
        )
        return

    has_split_context = bool(SPLIT_CONTEXT_RE.search(full_file_text))
    has_pit_note = bool(PIT_NOTE_RE.search(full_file_text))

    for node in ast.walk(tree):
        line = getattr(node, "lineno", 1)
        loc = f"{loc_prefix}:{line}"

        # Track imports / indicators
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "random":
                    file_state["uses_random"] = True
        elif isinstance(node, ast.ImportFrom):
            if node.module == "random":
                file_state["uses_random"] = True

        if isinstance(node, ast.Name):
            low = node.id.lower()
            if low in BACKTEST_INDICATORS:
                file_state["has_backtest_signals"] = True
            if low in COST_IDENTIFIERS:
                file_state["has_cost_model"] = True
        elif isinstance(node, ast.Attribute):
            low = node.attr.lower()
            if low in BACKTEST_INDICATORS:
                file_state["has_backtest_signals"] = True
            if low == "random":
                file_state["uses_random"] = True

        # Check explicit zero costs in assignments: commission = 0, slippage_bps = 0.0
        if isinstance(node, ast.Assign):
            val = eval_signed_number(node.value)
            if val == 0.0:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.lower() in COST_IDENTIFIERS:
                        file_state["has_cost_model"] = True
                        findings.append(
                            Finding(
                                "MODERATE",
                                "ZERO_EXECUTION_COST",
                                loc,
                                f"Execution cost parameter `{tgt.id}` is explicitly set to 0.",
                                "Use realistic non-zero commission, spread, and slippage assumptions.",
                            )
                        )
            # Check static ticker universe assigned to variable
            tickers = looks_like_ticker_list(node.value)
            if tickers and not has_pit_note:
                preview = ", ".join(tickers[:5])
                findings.append(
                    Finding(
                        "MODERATE",
                        "STATIC_TICKER_UNIVERSE",
                        loc,
                        f"Hardcoded static ticker list ({len(tickers)} symbols: {preview}) without point-in-time/delisted universe note.",
                        "Load historical point-in-time constituents including delisted securities to avoid survivorship bias.",
                    )
                )

        # Check annotated assignments: fee: float = 0.0
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            val = eval_signed_number(node.value)
            if val == 0.0 and isinstance(node.target, ast.Name) and node.target.id.lower() in COST_IDENTIFIERS:
                file_state["has_cost_model"] = True
                findings.append(
                    Finding(
                        "MODERATE",
                        "ZERO_EXECUTION_COST",
                        loc,
                        f"Execution cost parameter `{node.target.id}` is explicitly set to 0.",
                        "Use realistic non-zero commission, spread, and slippage assumptions.",
                    )
                )

        # Check BinOp same-bar execution: signal * returns without .shift()
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            left_sig = expr_hints(node.left, SIGNAL_NAME_HINTS)
            right_ret = expr_hints(node.right, RETURN_NAME_HINTS)
            left_ret = expr_hints(node.left, RETURN_NAME_HINTS)
            right_sig = expr_hints(node.right, SIGNAL_NAME_HINTS)
            if (left_sig and right_ret and not is_shifted_expr(node.left)) or (
                right_sig and left_ret and not is_shifted_expr(node.right)
            ):
                if not file_state.get("has_prior_signal_shift"):
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "SAME_BAR_EXECUTION",
                            loc,
                            "Strategy signal appears multiplied by same-bar returns without an explicit .shift(1) lag.",
                            "Lag positions by at least one bar (`signal.shift(1) * returns`) to prevent close-bar lookahead.",
                        )
                    )

        # Check function/method calls
        if isinstance(node, ast.Call):
            full_name = dotted_name(node.func)
            attr = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")

            # Track seeding
            if attr == "seed":
                file_state["has_seed"] = True
            elif attr == "default_rng" and node.args:
                file_state["has_seed"] = True

            # Track prior positive shift (for same-bar context)
            if attr == "shift":
                shift_val: Optional[float] = None
                if node.args:
                    shift_val = eval_signed_number(node.args[0])
                for kw in node.keywords:
                    if kw.arg == "periods":
                        shift_val = eval_signed_number(kw.value)
                if shift_val is not None and shift_val < 0:
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "LOOKAHEAD_SHIFT",
                            loc,
                            f"Negative `.shift({shift_val:g})` leaks future observations into the current bar.",
                            "Replace with causal lag (`.shift(1)` or greater), or isolate strictly for target label creation.",
                        )
                    )
                elif shift_val is None or shift_val >= 1:
                    file_state["has_prior_signal_shift"] = True

            # Centered rolling window
            if attr == "rolling":
                for kw in node.keywords:
                    if kw.arg == "center" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        findings.append(
                            Finding(
                                "CRITICAL",
                                "CENTERED_ROLLING_WINDOW",
                                loc,
                                "`.rolling(..., center=True)` peeks into future bars inside the window.",
                                "Remove `center=True` (use default backward-looking `center=False`).",
                            )
                        )

            # Full-dataset scaling / zscore / normalize
            if attr in ("fit_transform", "zscore", "normalize"):
                arg_text = " ".join(dotted_name(a).lower() for a in node.args)
                scoped_train = has_split_context and any(h in arg_text for h in SAFE_TRAIN_VAR_HINTS)
                if not scoped_train:
                    findings.append(
                        Finding(
                            "CRITICAL",
                            "FULL_DATASET_SCALING",
                            loc,
                            f"`{full_name or attr}(...)` scales/normalizes data without verified train-split or expanding-window scoping.",
                            "Fit scalers strictly on training folds inside walk-forward/TimeSeriesSplit, or use `.expanding()` statistics.",
                        )
                    )

            # Zero execution cost keyword args: Backtest(..., commission=0, slippage=0)
            for kw in node.keywords:
                if kw.arg and kw.arg.lower() in COST_IDENTIFIERS:
                    file_state["has_cost_model"] = True
                    kw_val = eval_signed_number(kw.value)
                    if kw_val == 0.0:
                        findings.append(
                            Finding(
                                "MODERATE",
                                "ZERO_EXECUTION_COST",
                                loc,
                                f"Keyword argument `{kw.arg}=0` disables execution friction.",
                                "Set non-zero commission, spread, and slippage matching target market liquidity.",
                            )
                        )

            # Static ticker list passed directly as call argument (e.g., download(["AAPL","MSFT","GOOGL"]))
            if not has_pit_note:
                for arg in node.args:
                    tickers = looks_like_ticker_list(arg)
                    if tickers:
                        preview = ", ".join(tickers[:5])
                        findings.append(
                            Finding(
                                "MODERATE",
                                "STATIC_TICKER_UNIVERSE",
                                loc,
                                f"Inline static ticker list ({len(tickers)} symbols: {preview}) without point-in-time/delisted universe note.",
                                "Replace with a point-in-time historical constituent loader retaining delisted assets.",
                            )
                        )


def finalize_file_findings(file_label: str, full_text: str, findings: List[Finding], file_state: dict[str, Any]) -> None:
    if COST_PRESENCE_RE.search(full_text):
        file_state["has_cost_model"] = True
    if file_state["has_backtest_signals"] and not file_state["has_cost_model"]:
        findings.append(
            Finding(
                "MODERATE",
                "MISSING_COST_MODEL",
                file_label,
                "Backtest return/signal logic detected with no commission, fee, spread, or slippage model.",
                "Deduct realistic transaction costs and slippage proportional to turnover.",
            )
        )
    if file_state["uses_random"] and not file_state["has_seed"]:
        findings.append(
            Finding(
                "MINOR",
                "UNSEEDED_RANDOMNESS",
                file_label,
                "Random/stochastic simulation module used without an explicit seed (`seed(...)` or `default_rng(<seed>)`).",
                "Pin an explicit integer seed for reproducible backtest and Monte Carlo runs.",
            )
        )


def audit_python_file(path: Path, findings: List[Finding]) -> Tuple[int, int]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    code = raw.decode("utf-8", errors="replace")
    state: dict[str, Any] = {
        "has_backtest_signals": False,
        "has_cost_model": False,
        "uses_random": False,
        "has_seed": False,
        "has_prior_signal_shift": False,
    }
    analyze_source(code, code, path.as_posix(), findings, state)
    finalize_file_findings(path.as_posix(), code, findings, state)
    return 1, 0


def audit_notebook_file(path: Path, findings: List[Finding]) -> Tuple[int, int]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    nb = json.loads(raw.decode("utf-8"))
    cells = nb.get("cells", [])
    code_cells: List[Tuple[int, str]] = []
    for idx, cell in enumerate(cells):
        if isinstance(cell, dict) and cell.get("cell_type") == "code":
            src = cell.get("source", "")
            joined = "".join(src) if isinstance(src, list) else str(src)
            code_cells.append((idx, joined))

    full_text = "\n\n".join(src for _, src in code_cells)
    state: dict[str, Any] = {
        "has_backtest_signals": False,
        "has_cost_model": False,
        "uses_random": False,
        "has_seed": False,
        "has_prior_signal_shift": False,
    }
    for idx, src in code_cells:
        masked = mask_notebook_magics(src)
        analyze_source(masked, full_text, f"{path.as_posix()}#cell-{idx}", findings, state)
    finalize_file_findings(path.as_posix(), full_text, findings, state)
    return 1, len(code_cells)


def collect_targets(target: Path) -> List[Path]:
    if target.is_file():
        return [target]
    return sorted(
        p for p in target.rglob("*")
        if p.is_file() and p.suffix.lower() in (".py", ".ipynb") and "__pycache__" not in p.parts
    )


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only AST backtest bias auditor for .py and .ipynb files (Python 3.10+ stdlib)."
    )
    parser.add_argument("target", help="Path to a .py script, .ipynb notebook, or directory.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report findings without failing on CRITICAL items (exit 0).",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    target = Path(args.target)
    if not target.exists():
        err = {"error": f"Path not found: {target}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    if target.is_file() and target.suffix.lower() not in (".py", ".ipynb"):
        err = {"error": f"Unsupported file type {target.suffix!r}; expected .py, .ipynb, or directory"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    files = collect_targets(target)
    if not files:
        err = {"error": f"No .py or .ipynb files found under {target}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    findings: List[Finding] = []
    files_checked = 0
    cells_checked = 0

    try:
        for fpath in files:
            if fpath.suffix.lower() == ".ipynb":
                fc, cc = audit_notebook_file(fpath, findings)
            else:
                fc, cc = audit_python_file(fpath, findings)
            files_checked += fc
            cells_checked += cc
    except Exception as exc:
        err = {"error": f"Failed to audit {target}: {exc}"}
        print(json.dumps(err, indent=2) if args.format == "json" else f"ERROR: {err['error']}", file=sys.stderr)
        return 2

    # Deduplicate identical findings
    deduped: List[Finding] = []
    seen: Set[Tuple[str, str, str, str]] = set()
    for f in findings:
        key = (f.severity, f.code, f.location, f.message)
        if key not in seen:
            seen.add(key)
            deduped.append(f)
    deduped.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 9), f.code, f.location))

    critical = sum(1 for f in deduped if f.severity == "CRITICAL")
    moderate = sum(1 for f in deduped if f.severity == "MODERATE")
    minor = sum(1 for f in deduped if f.severity == "MINOR")
    verdict = "BLOCKED" if critical > 0 else ("BIASED-WARN" if moderate > 0 or minor > 0 else "CLEAN")

    payload = {
        "target": str(target),
        "dry_run": args.dry_run,
        "verdict": verdict,
        "summary": {
            "files_checked": files_checked,
            "cells_checked": cells_checked,
            "critical": critical,
            "moderate": moderate,
            "minor": minor,
        },
        "findings": [asdict(f) for f in deduped],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"VERDICT: {verdict} "
            f"(files={files_checked}, cells={cells_checked}, critical={critical}, moderate={moderate}, minor={minor})"
        )
        for f in deduped:
            print(f"  [{f.severity}] {f.code} @ {f.location}: {f.message}")

    if args.dry_run:
        return 0
    return 1 if critical > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
