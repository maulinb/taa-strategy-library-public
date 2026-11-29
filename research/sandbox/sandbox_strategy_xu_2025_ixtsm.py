#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Paper-specific reconstruction of Xu, Li, Singh & Park (2025) I-XTSM.

This module is deliberately separate from strategy_ixtsm.py. The latter's
OVX gate is not the 2025 paper's rule. The paper uses the S&P 500 and the
S&P GSCI Industrial Metals index (GSCI-IND), with a four-state regime map.

Input panel: daily total-return/index levels with columns SPY, METALS, CASH.
METALS should be the GSCI-IND index for a paper replication; DBB is only a
tradable proxy and must be labeled as an adaptation. CASH is a daily
risk-free total-return index, not an ETF price series.

The exact GSCI-IND history is not currently in this repository. The included
DBB adaptation therefore begins no earlier than the ETF's 2007 inception.
It is not a 1990-2023 paper replication.

At each month-end:
- stock signal: K-month S&P 500 return, skipping the most recent month;
- cross-asset signal: prior completed 1-month GSCI-IND return, fixed at 1m
  for every K;
- (+ stock) => long, regardless of metals sign;
- (- stock, - metals) => short;
- (- stock, + metals) => risk-free/cash.
For holding horizon H, the monthly strategy averages the active H monthly
signal vintages, as in an overlapping Jegadeesh-Titman construction.

The short sleeve is represented with SPY weight -1 and CASH weight 2, so
weights sum to one and short-sale proceeds plus investor capital earn the
risk-free return. A long sleeve is SPY 1 / CASH 0; a cash sleeve is SPY 0 /
CASH 1. This is a transparent financing convention; compare to paper
tables before asserting exact replication.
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

LOOKBACKS = (1, 3, 6, 12, 24)
HOLDING_PERIODS = (1, 3, 6, 12, 24)

DATA_SOURCES = {
    "yahoo": ["SPY", "DBB"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [],
}


def validate_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Validate daily index levels; CASH must be a risk-free total-return index."""
    required = ["SPY", "METALS", "CASH"]
    missing = [c for c in required if c not in panel.columns]
    if missing:
        raise ValueError(f"panel missing required columns: {missing}")
    out = panel[required].copy().sort_index()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("panel index must be unique")
    for col in required:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=required)
    if out.empty or (out <= 0).any().any():
        raise ValueError("SPY, METALS and CASH index levels must be positive and non-empty")
    return out


def month_end_levels(panel: pd.DataFrame) -> pd.DataFrame:
    """Last observed level in each calendar month."""
    return panel.resample("ME").last().dropna(how="all")


def monthly_regime_signals(monthly: pd.DataFrame, lookback: int) -> pd.DataFrame:
    """Return paper signals known at each month-end; no current-month leakage.

    Stock momentum skips the most recent completed month. The metals signal
    is always the immediately preceding completed month, independent of K.
    Signal values are +1 (long), -1 (short), 0 (cash), or NaN (not ready).
    """
    if lookback not in LOOKBACKS:
        raise ValueError(f"lookback must be one of {LOOKBACKS}")
    required = {"SPY", "METALS"}
    if not required.issubset(monthly.columns):
        raise ValueError("monthly panel must contain SPY and METALS")
    spy = pd.to_numeric(monthly["SPY"], errors="coerce")
    metals = pd.to_numeric(monthly["METALS"], errors="coerce")

    # At month t close, use stock return ending at t-1, not the latest month.
    stock_momentum = spy.shift(1).div(spy.shift(lookback + 1)).sub(1.0)
    # Fixed one-month cross-asset signal, also using only a completed month.
    metals_momentum_1m = metals.pct_change().shift(1)

    signal = pd.Series(np.nan, index=monthly.index, dtype=float, name="signal")
    valid = stock_momentum.notna() & metals_momentum_1m.notna()
    positive_stock = stock_momentum > 0
    negative_stock = stock_momentum < 0
    negative_metals = metals_momentum_1m < 0
    signal.loc[valid & positive_stock] = 1.0
    signal.loc[valid & negative_stock & negative_metals] = -1.0
    signal.loc[valid & negative_stock & ~negative_metals] = 0.0
    # Exact-zero stock momentum is treated as cash, not as a short signal.
    signal.loc[valid & (stock_momentum == 0)] = 0.0

    return pd.DataFrame(
        {
            "stock_momentum": stock_momentum,
            "metals_momentum_1m": metals_momentum_1m,
            "signal": signal,
        },
        index=monthly.index,
    )


def overlapping_exposure(signal: pd.Series, holding_period: int) -> pd.Series:
    """Average active signal vintages over H months, applied after formation."""
    if holding_period not in HOLDING_PERIODS:
        raise ValueError(f"holding_period must be one of {HOLDING_PERIODS}")
    # The signal formed at t first earns the return in month t+1.
    return signal.shift(1).rolling(holding_period, min_periods=1).mean().rename("spy_exposure")


def build_daily_weights(
    panel: pd.DataFrame, lookback: int, holding_period: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build close-t weights for the next session's return.

    Returns (weights, diagnostics). The daily weight matrix contains SPY and
    CASH; CASH weight is 1 - SPY exposure. Negative SPY exposure is funded by
    a cash weight above one.
    """
    p = validate_panel(panel)
    monthly = month_end_levels(p)
    signals = monthly_regime_signals(monthly, lookback)
    exposure = overlapping_exposure(signals["signal"], holding_period)

    # Map each calendar month to the exposure earned during that month.
    month_exposure = exposure.copy()
    daily_months = p.index.to_period("M")
    next_months = pd.Series(daily_months, index=p.index).shift(-1)
    weights = pd.DataFrame(0.0, index=p.index, columns=["SPY", "CASH"])
    for i, dt in enumerate(p.index[:-1]):
        period = next_months.iloc[i]
        x = month_exposure.get(period.to_timestamp(how="end").normalize(), np.nan)
        if pd.notna(x):
            weights.loc[dt, "SPY"] = float(x)
            weights.loc[dt, "CASH"] = 1.0 - float(x)
        else:
            weights.loc[dt, "SPY"] = 0.0
            weights.loc[dt, "CASH"] = 1.0
    # Last row is not held over a subsequent return.
    weights.iloc[-1] = [0.0, 1.0]
    diagnostics = signals.join(exposure)
    return weights, diagnostics


class IXTSM2025(Algo):
    """Xu, Li, Singh & Park (2025) four-state cross-asset momentum rule."""

    PRICE_TYPE = "absolute"

    def __init__(self, lookback: int = 12, holding_period: int = 3, **kwargs):
        super().__init__(min_history_months=lookback + 2, **kwargs)
        if lookback not in LOOKBACKS:
            raise ValueError(f"lookback must be one of {LOOKBACKS}")
        if holding_period not in HOLDING_PERIODS:
            raise ValueError(f"holding_period must be one of {HOLDING_PERIODS}")
        self.lookback = lookback
        self.holding_period = holding_period

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IXTSM2025":
        parts = mode.lower().replace("ixtsm_", "").split("_")
        if len(parts) != 2:
            raise ValueError("mode format must be ixtsm_<lookback>_<holding>")
        return IXTSM2025(lookback=int(parts[0]), holding_period=int(parts[1]), **kwargs)

    def run(self, S: pd.DataFrame, n_jobs: int = 1, log_progress: bool = True) -> AlgoResult:
        p = validate_panel(S)
        weights, _ = build_daily_weights(p, self.lookback, self.holding_period)
        relatives = p[["SPY", "CASH"]].pct_change(fill_method=None).add(1.0)
        relatives.iloc[0] = 1.0
        relatives = relatives.replace([np.inf, -np.inf], np.nan).fillna(1.0)
        weights = weights.reindex(relatives.index).fillna(0.0)
        weights, relatives = self.align_weights_returns(weights, relatives)
        result = AlgoResult(relatives, weights, initial_wealth=1.0)
        result.mode = f"ixtsm_{self.lookback}_{self.holding_period}"
        result.paper = "Xu, Li, Singh & Park (2025), DOI 10.1111/acfi.70001"
        return result


IXTSM2025_MODE_REGISTRY = {
    f"ixtsm_{k}_{h}": {"lookback": k, "holding_period": h}
    for k in LOOKBACKS
    for h in HOLDING_PERIODS
}

MODES = {"IXTSM2025": list(IXTSM2025_MODE_REGISTRY)}
