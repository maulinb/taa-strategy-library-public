#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhu & Zhou (2009), SSRN 968216: estimated generalized-MA allocation.

Rule reconstruction of Section 6, equations (55)-(59), not a numerical
replication of the paper's continuous-time calibrated-model utility tables.
The GMA combines a fixed risky-asset allocation and an incremental allocation
when the close is above its geometric moving average. Coefficients are
estimated from expanding sample moments without specifying the true return
predictability model.

The close-t signal is applied to the next return. Moment estimates through t
use the lagged signal paired with return t, so every signal/return pair is
observable at close t. The base AlgoResult convention applies B[t-1] over
return t; this module returns unshifted close-t weights.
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


def validate_panel(panel: pd.DataFrame, asset_col: str) -> pd.DataFrame:
    required = [asset_col, "RF"]
    missing = [c for c in required if c not in panel.columns]
    if missing:
        raise ValueError("Panel missing columns: %s" % missing)
    out = panel.loc[:, required].copy().sort_index()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("Panel dates must be unique.")
    for col in required:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna()
    if (out <= 0).any().any():
        raise ValueError("Asset and RF total-return indices must be positive.")
    return out


def geometric_ma_signal(prices: pd.Series, lookback: int = 200) -> pd.Series:
    """Binary close-t signal using geometric mean of the latest L closes."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    p = pd.to_numeric(prices, errors="coerce")
    gma = np.exp(np.log(p).rolling(lookback, min_periods=lookback).mean())
    return (p > gma).astype(float).where(gma.notna()).rename("ma_signal")


def estimate_gma_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    min_observations: int = 252,
    degeneracy_tolerance: float = 1e-6,
) -> pd.DataFrame:
    """Expanding, causal sample-moment estimates of xi_fix and xi_mv.

    b0 = E[excess return]
    b1 = E[lagged MA signal * excess return]
    b2 = E[lagged MA signal]
    xi_mv = (b1 / b2 - b0) / (variance * (1 - b2))
    xi_fix = b0 / variance - b2 * xi_mv

    Signal is lagged for the return pairing: the signal known at the prior
    close is paired with the current completed return.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be >= 2.")
    r = pd.to_numeric(excess_returns, errors="coerce")
    eta = pd.to_numeric(signal, errors="coerce").shift(1)
    pair = pd.concat({"excess": r, "lagged_signal": eta}, axis=1).dropna()
    b0 = pair["excess"].expanding(min_periods=min_observations).mean()
    b1 = (pair["excess"] * pair["lagged_signal"]).expanding(min_periods=min_observations).mean()
    b2 = pair["lagged_signal"].expanding(min_periods=min_observations).mean()
    variance = pair["excess"].expanding(min_periods=min_observations).var(ddof=1)

    valid = (
        b0.notna() & b1.notna() & b2.notna() & variance.notna()
        & (variance > 0.0)
        & (b2 > degeneracy_tolerance)
        & (b2 < 1.0 - degeneracy_tolerance)
    )
    xi_mv = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_fix = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_mv.loc[valid] = (
        (b1.loc[valid] / b2.loc[valid] - b0.loc[valid])
        / (variance.loc[valid] * (1.0 - b2.loc[valid]))
    )
    xi_fix.loc[valid] = b0.loc[valid] / variance.loc[valid] - b2.loc[valid] * xi_mv.loc[valid]

    # Degenerate MA state: fall back to the estimated fixed mean/variance rule.
    fixed_only = (
        b0.notna() & variance.notna() & (variance > 0.0) & ~valid
    )
    xi_fix.loc[fixed_only] = b0.loc[fixed_only] / variance.loc[fixed_only]
    xi_mv.loc[fixed_only] = 0.0
    return pd.DataFrame({"xi_fix": xi_fix, "xi_mv": xi_mv, "b0": b0, "b1": b1, "b2": b2, "variance": variance})


def gma_weights(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
) -> pd.DataFrame:
    """Return close-date risky asset and cash weights for the estimated GMA."""
    data = validate_panel(panel, asset_col)
    signal = geometric_ma_signal(data[asset_col], lookback)
    asset_returns = data[asset_col].pct_change()
    rf_returns = data["RF"].pct_change()
    excess = (asset_returns - rf_returns).rename("excess")
    coeff = estimate_gma_coefficients(excess, signal, min_observations=min_observations)
    coeff = coeff.reindex(data.index)
    risky = coeff["xi_fix"] + coeff["xi_mv"] * signal
    risky = risky.where(signal.notna() & coeff["xi_fix"].notna(), 0.0)
    # Cash is the explicit warm-up allocation until both signal and moments exist.
    return pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)



def daily_strategy_returns(
    panel: pd.DataFrame, asset_col: str = "SPY", lookback: int = 200,
    min_observations: int = 252,
) -> pd.Series:
    """Daily portfolio returns using prior-close GMA weights."""
    data = validate_panel(panel, asset_col)
    held = gma_weights(data, asset_col, lookback, min_observations).shift(1)
    relatives = data.pct_change().add(1.0)
    return (((relatives - 1.0) * held).sum(axis=1, min_count=2)).rename("gma_return")


def performance(returns: pd.Series) -> dict[str, float]:
    """CAGR, annualized volatility/Sharpe, and initial-wealth maximum drawdown."""
    r = pd.to_numeric(returns, errors="coerce").dropna()
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 and wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    sharpe = float(r.mean() * 252.0 / vol) if vol and np.isfinite(vol) and vol > 0 else np.nan
    drawdown = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(drawdown.min())}


class EstimatedGeneralizedMATiming(Algo):
    """Rolling estimated GMA from Zhu & Zhou (2009), Section 6."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(self, asset_col: str = "SPY", lookback: int = 200, min_observations: int = 252):
        super().__init__()
        self.asset_col = asset_col
        self.lookback = lookback
        self.min_observations = min_observations
        if lookback < 2 or min_observations < 2:
            raise ValueError("lookback and min_observations must be >= 2.")

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_panel(prices, self.asset_col)
        weights = gma_weights(data, self.asset_col, self.lookback, self.min_observations)
        # No leverage cap is imposed: the source's theoretical GMA is unconstrained.
        result = AlgoResult(self._convert_prices(data, "ratio"), weights)
        self._last_result = result
        return result


def main() -> None:
    candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "ssrn_968216_daily.csv"),
        os.path.join(ROOT, "data", "ssrn_968216_daily.csv"),
    ]
    path = next((p for p in candidates if os.path.exists(p)), None)
    if path is None:
        print("Missing input: CSV with Date, SPY, RF total-return price indices.")
        print("See docs/research/ssrn_968216_rule_sheet.md.")
        return
    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    EstimatedGeneralizedMATiming().run(panel, log_progress=False)
    stats = performance(daily_strategy_returns(panel))
    print("Loaded %s (%s rows)" % (path, len(panel)))
    print("CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} Vol={vol_ann:.2%}".format(**stats))


if __name__ == "__main__":
    main()
