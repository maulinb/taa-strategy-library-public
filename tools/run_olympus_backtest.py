#!/usr/bin/env python3
"""Run and report the live-ETF Olympus next-open backtest.

Build the adjusted OHLC cache first with:
    python data/pull_olympus_ohlc.py

Then run:
    python tools/run_olympus_backtest.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from strategy_olympus import Olympus  # noqa: E402


def main():
    cache = ROOT / "data" / "olympus_ohlc.parquet"
    if not cache.exists():
        raise FileNotFoundError(
            f"Missing {cache}. First run: python data/pull_olympus_ohlc.py"
        )

    panel = pd.read_parquet(cache)
    opens, _ = Olympus.normalize_ohlc(panel)
    result = Olympus.from_registry().run_daily_direct(panel)

    # AlgoResult records the initial flat alignment row at 1.0. Subsequent
    # rows are net open-to-open portfolio returns, with costs embedded once.
    daily = result.r.iloc[1:].astype(float) - 1.0
    if daily.empty or not np.isfinite(daily.to_numpy()).all():
        raise RuntimeError("Olympus produced empty or non-finite daily returns.")

    first_signal_date = result.B.index[0]
    start_pos = opens.index.get_loc(first_signal_date) + 1
    start_date = opens.index[start_pos]
    end_date = opens.index[-1]
    elapsed_years = (end_date - start_date).days / 365.25
    if elapsed_years <= 0:
        raise RuntimeError("Backtest date range is too short to annualize.")

    wealth = float(result.total_wealth)
    cagr = wealth ** (1.0 / elapsed_years) - 1.0
    daily_std = float(daily.std(ddof=1))
    sharpe = (
        float(daily.mean() / daily_std * np.sqrt(252))
        if daily_std > 0 else float("nan")
    )
    annualized_vol = daily_std * np.sqrt(252)
    equity = (1.0 + daily).cumprod()
    drawdown = equity / equity.cummax().clip(lower=1.0) - 1.0
    max_drawdown = float(drawdown.min())
    annual_turnover = float(result.turnover_by_day.iloc[1:].sum() / (len(daily) / 252))
    total_cost_bps = float(
        (1.0 - result.transaction_costs.iloc[1:]).prod()
    )
    total_cost_bps = (1.0 - total_cost_bps) * 10_000

    print("OLYMPUS — LIVE ETF / NEXT-OPEN")
    print(f"Execution: {result.execution}")
    print(f"Assets: {', '.join(opens.columns)}")
    print(f"Period: {start_date.date()} -> {end_date.date()} ({len(daily)} return intervals)")
    print(f"Final wealth: {wealth:.4f}x")
    print(f"CAGR: {cagr:.2%}")
    print(f"Sharpe (daily, rf=0): {sharpe:.3f}")
    print(f"Annualized volatility: {annualized_vol:.2%}")
    print(f"Maximum drawdown: {max_drawdown:.2%}")
    print(f"Annualized gross turnover (two-sided): {annual_turnover:.2f}x")
    print(f"Compounded transaction-cost drag: {total_cost_bps:.1f} bps")
    print(f"Assumptions: {result.assumptions}")


if __name__ == "__main__":
    main()
