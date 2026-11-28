#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Han, Yang & Zhou (2013), SSRN 1656460: volatility-decile MA timing.

Rule reconstruction, not a numerical replication. The paper forms ten
NYSE/Amex volatility deciles annually from prior-year daily volatility,
equal-weights constituents, and applies 10/20/50/100/200-day moving averages.
This module consumes a prepared decile total-return index and a 30-day T-bill
total-return index. It does not fabricate CRSP deciles or claim replication.

At close t, hold the decile if P[t] exceeds the mean of the latest L closes;
otherwise hold RF. Returned weights are close-t decisions; AlgoResult applies
the repository's single next-session lag. The MAP is timing return minus
buy-and-hold decile return, a zero-cost difference, not an investable NAV.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

PAPER_LOOKBACKS = (10, 20, 50, 100, 200)
PAPER_DECILES = tuple("DECILE_%d" % i for i in range(1, 11))
RF_COLUMN = "RF"


def validate_price_panel(panel: pd.DataFrame, asset_col: str) -> pd.DataFrame:
    required = [asset_col, RF_COLUMN]
    missing = [c for c in required if c not in panel.columns]
    if missing:
        raise ValueError("Panel missing required columns: %s" % missing)
    out = panel.loc[:, required].copy().sort_index()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("Price panel index must not contain duplicate dates.")
    for col in required:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna()
    if (out <= 0).any().any():
        raise ValueError("Price indices must be positive.")
    return out


def moving_average_signal(prices: pd.Series, lookback: int = 10) -> pd.Series:
    """Close-t signal: 1 iff P[t] > mean of the latest L closes."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    close = pd.to_numeric(prices, errors="coerce")
    ma = close.rolling(lookback, min_periods=lookback).mean()
    return (close > ma).astype(float).where(ma.notna()).rename("asset_signal")


def timing_weights(panel: pd.DataFrame, asset_col: str, lookback: int = 10) -> pd.DataFrame:
    data = validate_price_panel(panel, asset_col)
    signal = moving_average_signal(data[asset_col], lookback).fillna(0.0)
    # Until the MA is defined, remain in the T-bill asset rather than emitting
    # NaN weights; this also keeps AlgoResult fully invested through warm-up.
    return pd.DataFrame({asset_col: signal, RF_COLUMN: 1.0 - signal}, index=data.index)


def daily_strategy_returns(panel: pd.DataFrame, asset_col: str, lookback: int = 10) -> pd.Series:
    """Daily returns using prior-close decisions (B[t-1] held over return t)."""
    data = validate_price_panel(panel, asset_col)
    relatives = data.pct_change().add(1.0)
    held = timing_weights(data, asset_col, lookback).shift(1)
    return (((relatives - 1.0) * held).sum(axis=1, min_count=2)).rename("timing_return")


def performance(returns: pd.Series) -> dict[str, float]:
    r = pd.to_numeric(returns, errors="coerce").dropna()
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    sharpe = float(r.mean() * 252.0 / vol) if vol > 0 else np.nan
    dd = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(dd.min())}


class VolatilityDecileMATiming(Algo):
    """One selected paper-style volatility decile versus the T-bill index."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(self, asset_col: str = "DECILE_10", lookback: int = 10):
        super().__init__()
        if asset_col not in PAPER_DECILES:
            raise ValueError("asset_col must be a volatility decile column.")
        if lookback not in PAPER_LOOKBACKS:
            raise ValueError("lookback must be one of %s" % (PAPER_LOOKBACKS,))
        self.asset_col = asset_col
        self.lookback = lookback

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_price_panel(prices, self.asset_col)
        weights = timing_weights(data, self.asset_col, self.lookback)
        result = AlgoResult(self._convert_prices(data, "ratio"), weights)
        self._last_result = result
        return result


def run_sensitivity(panel: pd.DataFrame, asset_col: str = "DECILE_10") -> pd.DataFrame:
    data = validate_price_panel(panel, asset_col)
    bh = data[asset_col].pct_change()
    rows = []
    for lookback in PAPER_LOOKBACKS:
        timing = daily_strategy_returns(data, asset_col, lookback)
        idx = timing.dropna().index
        map_returns = timing.loc[idx] - bh.loc[idx]
        t = performance(timing)
        rows.append({
            "asset": asset_col, "lookback": lookback,
            "timing_cagr": t["cagr"], "timing_maxdd": t["maxdd"],
            "timing_sharpe": t["sharpe"],
            "map_mean_ann": float(map_returns.mean() * 252.0),
            "map_vol_ann": float(map_returns.std(ddof=1) * np.sqrt(252.0)),
            "map_sharpe": float(map_returns.mean() * 252.0 / (map_returns.std(ddof=1) * np.sqrt(252.0))) if map_returns.std(ddof=1) > 0 else np.nan,
        })
    return pd.DataFrame(rows).set_index(["asset", "lookback"])


def main() -> None:
    candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "ssrn_1656460_daily.csv"),
        os.path.join(ROOT, "data", "ssrn_1656460_daily.csv"),
    ]
    path = next((p for p in candidates if os.path.exists(p)), None)
    if path is None:
        print("Missing input: CSV with Date, DECILE_1..DECILE_10, RF.")
        print("See docs/research/ssrn_1656460_rule_sheet.md.")
        return
    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    print("Loaded %s (%s rows)" % (path, len(panel)))
    for decile in ("DECILE_8", "DECILE_9", "DECILE_10"):
        print("\n%s\n%s" % (decile, run_sensitivity(panel, decile).round(4).to_string()))


if __name__ == "__main__":
    main()
