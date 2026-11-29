#!/usr/bin/env python3
"""Run the 25 I-XTSM portfolios on the repository's DBB/BIL/SPY proxy panel.

This is an investable-proxy diagnostic, not a paper replication: DBB is used
only for the industrial-metals signal, BIL for cash, and SPY close prices for
equity returns. The sample starts in 2007 because DBB/BIL data begin then.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def load_proxy_panel() -> pd.DataFrame:
    """Load SPY close, DBB close (signal only), and BIL adjusted close."""
    spy = pd.read_parquet(ROOT / "data" / "spy_ohlc_daily.parquet")
    spy.index = pd.to_datetime(spy.index).tz_localize(None)
    spy = spy["close"].rename("SPY")

    dbb = pd.read_csv(ROOT / "data" / "DBB_daily.csv", parse_dates=["Date"]).set_index("Date")
    metals = dbb["Close"].rename("METALS")

    cash = pd.read_csv(ROOT / "data" / "bil_cache.csv", parse_dates=["Date"]).set_index("Date")["BIL"]
    cash.index = pd.to_datetime(cash.index)
    cash = cash.rename("CASH")

    panel = pd.concat([spy, metals, cash], axis=1, join="inner").sort_index().dropna()
    if panel.empty:
        raise RuntimeError("SPY/DBB/BIL proxy panel has no overlapping observations")
    if panel.index.has_duplicates:
        raise RuntimeError("proxy panel contains duplicate dates")
    if (panel <= 0).any().any():
        raise RuntimeError("proxy panel contains non-positive index levels")
    return panel


def metrics(returns: pd.Series, cash_returns: pd.Series, start, end) -> dict[str, float]:
    r = pd.Series(returns, index=returns.index).astype(float)
    years = max((end - start).days / 365.25, 1.0 / 365.25)
    wealth = r.cumprod()
    terminal = float(wealth.iloc[-1])
    cagr = terminal ** (1.0 / years) - 1.0
    excess = r - 1.0 - cash_returns.reindex(r.index).fillna(0.0)
    vol_excess = float(excess.std(ddof=1) * np.sqrt(252.0))
    sharpe = float(excess.mean() / excess.std(ddof=1) * np.sqrt(252.0)) if excess.std(ddof=1) > 0 else np.nan
    maxdd = float((wealth / wealth.cummax() - 1.0).min())
    return {
        "terminal_wealth": terminal,
        "CAGR": cagr,
        "excess_sharpe": sharpe,
        "excess_volatility": vol_excess,
        "max_drawdown": maxdd,
        "years": years,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cost", type=float, default=0.005, help="single one-way turnover cost; default 0.5%%")
    parser.add_argument(
        "--cost-grid",
        type=float,
        nargs="+",
        default=None,
        help="one-way cost sensitivity grid, e.g. 0 0.0025 0.005 0.01",
    )
    parser.add_argument("--output", type=Path, default=None, help="optional CSV output path")
    args = parser.parse_args()
    cost_grid = args.cost_grid if args.cost_grid is not None else [args.cost]
    if any(not np.isfinite(cost) or cost < 0.0 for cost in cost_grid):
        parser.error("all costs must be finite and non-negative")

    from research.sandbox.sandbox_strategy_xu_2025_ixtsm import (
        HOLDING_PERIODS,
        IXTSM2025,
        LOOKBACKS,
    )

    panel = load_proxy_panel()
    start, end = panel.index[0], panel.index[-1]
    cash_returns = panel["CASH"].pct_change(fill_method=None).fillna(0.0)
    rows = []

    for cost in cost_grid:
        for lookback in LOOKBACKS:
            for holding in HOLDING_PERIODS:
                gross = IXTSM2025(lookback=lookback, holding_period=holding, transaction_cost=0.0).run(panel)
                net = IXTSM2025(
                    lookback=lookback,
                    holding_period=holding,
                    transaction_cost=cost,
                ).run(panel)
                row = {
                    "mode": f"ixtsm_{lookback}_{holding}",
                    "lookback": lookback,
                    "holding": holding,
                    "one_way_cost_rate": cost,
                    "sample_start": start.date().isoformat(),
                    "sample_end": end.date().isoformat(),
                    "observations": len(panel),
                    **metrics(net.r, cash_returns, start, end),
                    "gross_terminal_wealth": gross.total_wealth,
                    "transaction_cost_drag": gross.total_wealth - net.total_wealth,
                    "one_way_turnover_total": float(
                        getattr(net, "one_way_turnover", pd.Series(0.0, index=net.r.index)).sum()
                    ),
                }
                rows.append(row)

    # Same-window passive benchmarks; SPY uses the unadjusted close series
    # to match the paper's capital-gains-only ETF experiment more closely.
    spy_returns = panel["SPY"].pct_change(fill_method=None).add(1.0).fillna(1.0)
    bil_returns = panel["CASH"].pct_change(fill_method=None).add(1.0).fillna(1.0)
    benchmarks = (("SPY_buy_hold", spy_returns), ("BIL_buy_hold", bil_returns))
    for label, benchmark_returns in benchmarks:
        rows.append(
            {
                "mode": label,
                "lookback": np.nan,
                "holding": np.nan,
                "sample_start": start.date().isoformat(),
                "sample_end": end.date().isoformat(),
                "observations": len(panel),
                **metrics(benchmark_returns, cash_returns, start, end),
                "gross_terminal_wealth": np.nan,
                "transaction_cost_drag": 0.0,
                "one_way_turnover_total": 0.0,
                "one_way_cost_rate": np.nan,
            }
        )

    results = pd.DataFrame(rows).sort_values("terminal_wealth", ascending=False)
    print(f"PROXY SAMPLE: {start.date()} -> {end.date()} ({len(panel)} daily rows)")
    print("PROXY ONLY: DBB metals signal, SPY unadjusted close, BIL adjusted close.")
    print(f"One-way turnover cost grid: {[f'{cost:.2%}' for cost in cost_grid]}")
    print(results.to_string(index=False, float_format=lambda x: f"{x:.6f}"))

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        results.to_csv(args.output, index=False)
        print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
