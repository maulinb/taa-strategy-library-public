#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhou, Zhu & Qiang (2012): causal constant-volatility GMA allocation.

Source: "Asset allocation: can technical analysis add value?",
International Journal of Portfolio Analysis and Management 1(1), 43-58.
DOI: 10.1504/IJPAM.2012.046908.

This is a point-in-time adaptation of the paper's constant-conditional-
variance closed form, not a replication of its GARCH(1,1) empirical tables.
At close t, expanding estimates use completed returns through t paired with
the MA signal known at t-1. The current close-t arithmetic-MA signal then
sets the unshifted decision weight for the next session. Algo.run applies
the library's single execution lag.

The paper's empirical equity constraint [0,1] is applied by default.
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


def validate_panel(panel: pd.DataFrame, asset_col: str = "SPY") -> pd.DataFrame:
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


def arithmetic_ma_signal(prices: pd.Series, lookback: int = 200) -> pd.Series:
    """Binary close-t signal: ex-dividend close above its L-day arithmetic MA."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    p = pd.to_numeric(prices, errors="coerce")
    ma = p.rolling(lookback, min_periods=lookback).mean()
    return (p > ma).astype(float).where(ma.notna()).rename("ma_signal")


def estimate_constant_vol_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    min_observations: int = 252,
    degeneracy_tolerance: float = 1e-6,
) -> pd.DataFrame:
    """Causal expanding estimates of the paper's constant-volatility GMA.

    Each completed excess return r[t] is paired with eta[t-1]. For p=E[eta],
    m1=E[r], m2=E[eta*r], and sigma2=Var(r), the paper's simplification is:
      xi_fix = (m1-m2)/(gamma*sigma2*(1-p))
      xi_mv  = (m2-p*m1)/(gamma*sigma2*p*(1-p))
    Here gamma is applied by the caller; this function returns unit-risk-
    aversion coefficients. Degenerate p falls back to the fixed rule m1/sigma2.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be >= 2.")
    r = pd.to_numeric(excess_returns, errors="coerce")
    eta = pd.to_numeric(signal, errors="coerce").shift(1)
    pair = pd.concat({"excess": r, "lagged_signal": eta}, axis=1).dropna()
    m1 = pair["excess"].expanding(min_periods=min_observations).mean()
    m2 = (pair["excess"] * pair["lagged_signal"]).expanding(
        min_periods=min_observations
    ).mean()
    p = pair["lagged_signal"].expanding(min_periods=min_observations).mean()
    sigma2 = pair["excess"].expanding(min_periods=min_observations).var(ddof=1)

    valid = (
        m1.notna() & m2.notna() & p.notna() & sigma2.notna()
        & (sigma2 > 0.0)
        & (p > degeneracy_tolerance)
        & (p < 1.0 - degeneracy_tolerance)
    )
    xi_fix = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_mv = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_fix.loc[valid] = (
        (m1.loc[valid] - m2.loc[valid])
        / (sigma2.loc[valid] * (1.0 - p.loc[valid]))
    )
    xi_mv.loc[valid] = (
        (m2.loc[valid] - p.loc[valid] * m1.loc[valid])
        / (sigma2.loc[valid] * p.loc[valid] * (1.0 - p.loc[valid]))
    )

    fixed_only = m1.notna() & sigma2.notna() & (sigma2 > 0.0) & ~valid
    xi_fix.loc[fixed_only] = m1.loc[fixed_only] / sigma2.loc[fixed_only]
    xi_mv.loc[fixed_only] = 0.0
    return pd.DataFrame({
        "xi_fix": xi_fix, "xi_mv": xi_mv, "m1": m1, "m2": m2,
        "p": p, "variance": sigma2,
    })


def gma_weights(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    gamma: float = 4.0,
    constrain: bool = True,
) -> pd.DataFrame:
    """Return close-date risky/cash weights; no extra execution shift."""
    if not np.isfinite(gamma) or gamma <= 0:
        raise ValueError("gamma must be positive and finite.")
    data = validate_panel(panel, asset_col)
    signal = arithmetic_ma_signal(data[asset_col], lookback)
    asset_ret = data[asset_col].pct_change()
    rf_ret = data["RF"].pct_change()
    excess = (asset_ret - rf_ret).rename("excess")
    coeff = estimate_constant_vol_coefficients(
        excess, signal, min_observations=min_observations
    ).reindex(data.index)
    risky = (coeff["xi_fix"] + coeff["xi_mv"] * signal) / gamma
    # Warm-up is explicitly invested in the risk-free asset.
    risky = risky.where(signal.notna() & coeff["xi_fix"].notna(), 0.0)
    if constrain:
        risky = risky.clip(0.0, 1.0)
    return pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)


def daily_strategy_returns(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    gamma: float = 4.0,
    constrain: bool = True,
) -> pd.Series:
    """Daily returns with prior-close weights applied to the next session."""
    data = validate_panel(panel, asset_col)
    held = gma_weights(
        data, asset_col, lookback, min_observations, gamma, constrain
    ).shift(1)
    returns = data.pct_change()
    return (returns.mul(held).sum(axis=1, min_count=2)).rename("gma_return")


def performance(returns: pd.Series) -> dict[str, float]:
    r = pd.to_numeric(returns, errors="coerce").dropna()
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    sharpe = float(r.mean() * 252.0 / vol) if np.isfinite(vol) and vol > 0 else np.nan
    dd = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(dd.min())}


class ZhouZhuQiang2012GMA(Algo):
    """Sandbox causal GMA adaptation of Zhou, Zhu & Qiang (2012)."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self, asset_col: str = "SPY", lookback: int = 200,
        min_observations: int = 252, gamma: float = 4.0,
        constrain: bool = True,
    ):
        super().__init__()
        if lookback < 2 or min_observations < 2:
            raise ValueError("lookback and min_observations must be >= 2.")
        if not np.isfinite(gamma) or gamma <= 0:
            raise ValueError("gamma must be positive and finite.")
        self.asset_col = asset_col
        self.lookback = lookback
        self.min_observations = min_observations
        self.gamma = gamma
        self.constrain = constrain

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_panel(prices, self.asset_col)
        weights = gma_weights(
            data, self.asset_col, self.lookback, self.min_observations,
            self.gamma, self.constrain,
        )
        result = AlgoResult(self._convert_prices(data, "ratio"), weights)
        self._last_result = result
        return result


def main() -> None:
    candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "zhou_zhu_qiang_2012_daily.csv"),
        os.path.join(ROOT, "data", "zhou_zhu_qiang_2012_daily.csv"),
    ]
    path = next((p for p in candidates if os.path.exists(p)), None)
    if path is None:
        print("Missing CSV: Date, SPY (ex-dividend price index), RF (total-return index).")
        print("See docs/research/zhou_zhu_qiang_2012_gma_rule_sheet.md.")
        return
    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    ZhouZhuQiang2012GMA().run(panel, log_progress=False)
    stats = performance(daily_strategy_returns(panel))
    print("Loaded %s (%s rows)" % (path, len(panel)))
    print("CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} Vol={vol_ann:.2%}".format(**stats))


if __name__ == "__main__":
    main()
