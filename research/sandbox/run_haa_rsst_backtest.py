#!/usr/bin/env python3
"""Run live-ETF HAA + return-stacking comparisons from Yahoo Finance.

Examples:
    python research/sandbox/run_haa_rsst_backtest.py
    python research/sandbox/run_haa_rsst_backtest.py --start 2018-01-01

The US RSST window begins only when RSST has live prices and HAA signals are
warmed up. The UCITS window begins only when both London-listed USD share
classes (XS2D.L and DBMF.L) have live prices. It reuses the shared
data/taa_prices.csv for existing signal/defensive prices and fetches missing
ETF legs from Yahoo. No synthetic pre-inception data is generated.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from research.sandbox.sandbox_strategy_haa_rsst import HAAReturnStacking
from strategy_haa_simple2x import HAASimple2x, HAA_SIMPLE2X_MODE_REGISTRY

TICKERS = ["SPY", "TIP", "IEF", "BIL", "RSST", "XS2D.L", "DBMF.L"]
TURNOVER_FEE = 0.001


def _download_yahoo(tickers: list[str], start: str) -> pd.DataFrame:
    raw = yf.download(
        tickers,
        start=start,
        auto_adjust=True,
        progress=False,
        group_by="column",
        threads=True,
    )
    if raw.empty or "Close" not in raw:
        raise RuntimeError(f"Yahoo Finance returned no adjusted-close data for {tickers}.")
    close = raw["Close"]
    if isinstance(close, pd.Series):
        if len(tickers) != 1:
            raise RuntimeError("Yahoo Finance returned an unexpected single-series response.")
        close = close.to_frame(name=tickers[0])
    if isinstance(close.columns, pd.MultiIndex):
        levels = [
            list(close.columns.get_level_values(i))
            for i in range(close.columns.nlevels)
        ]
        for level in range(close.columns.nlevels):
            if set(tickers).issubset(set(levels[level])):
                close.columns = close.columns.get_level_values(level)
                break
    missing = [ticker for ticker in tickers if ticker not in close.columns]
    if missing:
        raise RuntimeError(f"Yahoo Finance did not return required tickers: {missing}")
    close = close[tickers].copy()
    close.index = pd.to_datetime(close.index)
    if close.index.tz is not None:
        close.index = close.index.tz_localize(None)
    return close


def download_prices(start: str) -> pd.DataFrame:
    cache_path = Path("data/taa_prices.csv")
    parts = []
    if cache_path.exists():
        header = pd.read_csv(cache_path, nrows=0).columns
        usecols = ["Date"] + [ticker for ticker in TICKERS if ticker in header]
        cached = pd.read_csv(
            cache_path,
            usecols=usecols,
            parse_dates=["Date"],
            index_col="Date",
        )
        cached.index = pd.to_datetime(cached.index)
        if cached.index.tz is not None:
            cached.index = cached.index.tz_localize(None)
        cached = cached.loc[cached.index >= pd.Timestamp(start)]
        if not cached.empty:
            parts.append(cached)

    present = set()
    if parts:
        present = {
            ticker
            for ticker in TICKERS
            if ticker in parts[0].columns and parts[0][ticker].notna().any()
        }
    missing = [ticker for ticker in TICKERS if ticker not in present]
    if missing:
        parts.append(_download_yahoo(missing, start))

    if not parts:
        raise RuntimeError("No local price cache or Yahoo price data was available.")
    prices = pd.concat(parts, axis=1).sort_index()
    prices = prices.loc[:, ~prices.columns.duplicated(keep="last")]
    missing = [ticker for ticker in TICKERS if ticker not in prices.columns]
    if missing:
        raise RuntimeError(f"Price panel is missing required tickers: {missing}")
    prices = prices[TICKERS].ffill()
    absent = [ticker for ticker in TICKERS if prices[ticker].notna().sum() == 0]
    if absent:
        raise RuntimeError(f"No usable observations for: {absent}")
    return prices


def baseline_haa() -> HAASimple2x:
    # Reuse the repository's established HAA-Simple signal engine, but hold
    # SPY itself rather than QLD. This is the unstacked comparison sleeve.
    cfg = {
        **HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"],
        "tickers": dict(HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"]["tickers"]),
    }
    cfg["tickers"]["hold"] = "SPY"
    algo = HAASimple2x(mode="haa_simple_unstacked", config=cfg)
    return algo


def metrics(relative_returns: pd.Series) -> dict:
    r = relative_returns.astype(float).replace([np.inf, -np.inf], np.nan).dropna()
    if len(r) < 2:
        raise ValueError("At least two daily return observations are required.")
    daily = r - 1.0
    equity = r.cumprod()
    elapsed_days = max((r.index[-1] - r.index[0]).days, 1)
    cagr = float(equity.iloc[-1] ** (365.25 / elapsed_days) - 1.0)
    vol = float(daily.std(ddof=1))
    sharpe_daily = (
        float(daily.mean() / vol * np.sqrt(252.0)) if vol > 0 else float("nan")
    )
    month_end_equity = equity.groupby(equity.index.to_period("M")).last()
    monthly_returns = month_end_equity.pct_change(fill_method=None).dropna()
    monthly_vol = float(monthly_returns.std(ddof=1))
    sharpe_monthly = (
        float(monthly_returns.mean() / monthly_vol * np.sqrt(12.0))
        if monthly_vol > 0
        else float("nan")
    )
    max_dd_daily = float((equity / equity.cummax() - 1.0).min())
    max_dd_month_end = float(
        (month_end_equity / month_end_equity.cummax() - 1.0).min()
    )
    return {
        "start": str(r.index[0].date()),
        "end": str(r.index[-1].date()),
        "observations": int(len(r)),
        "CAGR": cagr,
        "Sharpe_daily_rf0": sharpe_daily,
        "Sharpe_monthly_rf0": sharpe_monthly,
        "MaxDD_daily": max_dd_daily,
        "MaxDD_month_end": max_dd_month_end,
        "final_growth_of_1": float(equity.iloc[-1]),
    }


def align_returns(result, start: pd.Timestamp) -> pd.Series:
    r = result.r.loc[result.r.index >= start].copy()
    if r.empty:
        raise ValueError("Comparison window does not overlap the baseline result.")
    # The first X row is intentionally 1.0 because no prior price is present
    # inside the result object. Apply the same convention to every comparator.
    r.iloc[0] = 1.0
    return r


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2018-01-01")
    parser.add_argument("--output", default="research/sandbox/haa_rsst_live_metrics.json")
    args = parser.parse_args()

    prices = download_prices(args.start)
    base = baseline_haa()
    base_result = base.run_daily_direct(prices)
    base_result.fee = TURNOVER_FEE

    rows = []
    for mode in ("haa_rsst_us", "haa_rsst_ucits"):
        algo = HAAReturnStacking.from_registry(mode)
        result = algo.run_daily_direct(prices)
        start = result.r.index[0]

        rows.append({"strategy": mode, **metrics(result.r)})
        rows.append(
            {
                "strategy": "haa_simple_unstacked",
                **metrics(align_returns(base_result, start)),
            }
        )

        spy = prices["SPY"].pct_change(fill_method=None).add(1.0).loc[start:].copy()
        if not spy.empty:
            spy.iloc[0] = 1.0
            rows.append({"strategy": "SPY_buy_and_hold", **metrics(spy)})

    out = pd.DataFrame(rows)
    print(out.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"\nWrote metrics to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
