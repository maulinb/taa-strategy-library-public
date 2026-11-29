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
    "yahoo": ["SPY", "^SPGSIN", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


def validate_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Validate daily index levels; CASH must be a risk-free total-return index."""
    panel = panel.copy()
    if "METALS" not in panel.columns and "^SPGSIN" in panel.columns:
        panel["METALS"] = panel["^SPGSIN"]
    if "METALS" not in panel.columns and "DBB" in panel.columns:
        panel["METALS"] = panel["DBB"]
    if "CASH" not in panel.columns and "BIL" in panel.columns:
        panel["CASH"] = panel["BIL"]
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

    # At month t close, exclude the most recent completed month's stock return
    # (month t-1), per paper footnote 2. The K-month stock lookback ends at
    # t-2; for K=1 this is the single return from t-3 to t-2.
    stock_momentum = spy.shift(2).div(spy.shift(lookback + 2)).sub(1.0)
    # Unlike the stock lookback, the GSCI-IND cross-asset signal is explicitly
    # the most recent completed one-month return (t-2 -> t-1).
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
    """Build drift-aware daily holdings and close-of-month rebalance targets.

    B[t] is the actual post-close weight after any rebalance at t. Between
    month-ends it drifts with asset returns; it is not reset daily. Therefore
    AlgoResult's B.shift(1) convention earns the next-session return without
    look-ahead, and its turnover-based fee applies only to actual monthly
    rebalances (plus any required initial position).
    """
    p = validate_panel(panel)
    monthly = month_end_levels(p)
    signals = monthly_regime_signals(monthly, lookback)
    exposure = overlapping_exposure(signals["signal"], holding_period)

    relatives = p[["SPY", "CASH"]].pct_change(fill_method=None).add(1.0)
    relatives.iloc[0] = 1.0
    relatives = relatives.replace([np.inf, -np.inf], np.nan).fillna(1.0)

    month_ends = set(p.groupby(p.index.to_period("M")).tail(1).index)
    weights = pd.DataFrame(0.0, index=p.index, columns=["SPY", "CASH"])
    weights.iloc[0] = [0.0, 1.0]

    for i in range(1, len(p)):
        prior = weights.iloc[i - 1].to_numpy(dtype=float)
        day_relatives = relatives.iloc[i].to_numpy(dtype=float)
        marked = prior * day_relatives
        portfolio_relative = float(marked.sum())
        if not np.isfinite(portfolio_relative) or portfolio_relative <= 0.0:
            raise ValueError(f"non-positive portfolio value on {p.index[i]}")
        drifted = marked / portfolio_relative

        dt = p.index[i]
        if dt in month_ends:
            next_period = dt.to_period("M") + 1
            next_month_end = next_period.to_timestamp(how="end").normalize()
            target = exposure.get(next_month_end, np.nan)
            if pd.notna(target):
                weights.iloc[i] = [float(target), 1.0 - float(target)]
            else:
                weights.iloc[i] = [0.0, 1.0]
        else:
            weights.iloc[i] = drifted

    diagnostics = signals.join(exposure)
    return weights, diagnostics


def apply_one_way_transaction_costs(
    result: AlgoResult,
    weights: pd.DataFrame,
    relatives: pd.DataFrame,
    cost_rate: float,
) -> AlgoResult:
    """Apply costs to actual close-time rebalance turnover.

    One-way turnover is half the sum of absolute target-minus-drifted weights.
    Costs are charged after the session return on the close when the new
    target is established. This avoids the base AlgoResult fee helper's
    legacy turnover alignment and avoids charging daily drift as trading.
    """
    if not np.isfinite(cost_rate) or cost_rate < 0.0:
        raise ValueError("cost_rate must be a finite non-negative rate")
    costs = pd.Series(0.0, index=weights.index, name="transaction_cost")
    turnover = pd.Series(0.0, index=weights.index, name="one_way_turnover")
    gross = result.r.copy()

    for i in range(1, len(weights)):
        held = weights.iloc[i - 1].to_numpy(dtype=float)
        day_rel = relatives.iloc[i].to_numpy(dtype=float)
        gross_factor = float(1.0 + np.sum(held * (day_rel - 1.0)))
        if not np.isfinite(gross_factor) or gross_factor <= 0.0:
            raise ValueError(f"non-positive gross return on {weights.index[i]}")
        drifted = held * day_rel / gross_factor
        target = weights.iloc[i].to_numpy(dtype=float)
        traded = 0.5 * float(np.abs(target - drifted).sum())
        turnover.iloc[i] = traded
        costs.iloc[i] = cost_rate * traded

    net = (gross * (1.0 - costs)).clip(lower=1e-10)
    # Keep portfolio-level analytics internally consistent after the custom
    # execution-cost deduction. AlgoResult computes excess return and asset
    # attribution before this strategy-specific cost layer is applied.
    net_drag = gross - net
    if hasattr(result, "r_ex_cash"):
        result.r_ex_cash = result.r_ex_cash - net_drag
    if hasattr(result, "asset_r") and "CASH" in result.asset_r.columns:
        # Treat execution costs as a portfolio cash expense so asset-level
        # contributions still sum to the net portfolio return.
        result.asset_r.loc[:, "CASH"] = result.asset_r["CASH"] - net_drag
    if hasattr(result, "fees") and "CASH" in result.fees.columns:
        # Keep AlgoResult's fee ledger consistent with the custom post-close
        # execution-cost deduction (the generic fee helper is not used here).
        result.fees.loc[:, "CASH"] = net_drag
    result.r = net
    result.r_log = np.log(net)
    result.transaction_costs = costs
    result.one_way_turnover = turnover
    result.cost_rate = float(cost_rate)
    return result


class IXTSM2025(Algo):
    """Xu, Li, Singh & Park (2025) four-state cross-asset momentum rule."""

    PRICE_TYPE = "absolute"

    def __init__(self, lookback: int = 12, holding_period: int = 3, transaction_cost: float = 0.0, **kwargs):
        super().__init__(min_history_months=lookback + 2, **kwargs)
        if lookback not in LOOKBACKS:
            raise ValueError(f"lookback must be one of {LOOKBACKS}")
        if holding_period not in HOLDING_PERIODS:
            raise ValueError(f"holding_period must be one of {HOLDING_PERIODS}")
        if not np.isfinite(transaction_cost) or transaction_cost < 0.0:
            raise ValueError("transaction_cost must be a finite non-negative rate")
        self.lookback = lookback
        self.holding_period = holding_period
        self.transaction_cost = float(transaction_cost)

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
        if self.transaction_cost:
            result = apply_one_way_transaction_costs(
                result, weights, relatives, self.transaction_cost
            )
        result.mode = (
            f"ixtsm_{self.lookback}_{self.holding_period}"
        )
        result.paper = "Xu, Li, Singh & Park (2025), DOI 10.1111/acfi.70001"
        return result


IXTSM2025_MODE_REGISTRY = {
    f"ixtsm_{k}_{h}": {"lookback": k, "holding_period": h}
    for k in LOOKBACKS
    for h in HOLDING_PERIODS
}

MODES = {"IXTSM2025": list(IXTSM2025_MODE_REGISTRY)}
