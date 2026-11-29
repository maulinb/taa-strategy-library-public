#!/usr/bin/env python3
"""Zakamulin (2014) unexpected-volatility allocation: digest-based adaptation.

The original article full text is not currently accessible. The linear and
switching policies follow the CFA Institute digest. Expected volatility is an
explicit rolling historical proxy, NOT the article's verified forecast model.
Signals are formed at month-end and applied to the NEXT month.
"""
from __future__ import annotations
from pathlib import Path
from statistics import NormalDist
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "taa_prices.csv"
LOOKBACK = 60
MIN_HISTORY = 24
COST_BPS = 5.0


def monthly_realized_volatility(daily_returns: pd.Series) -> pd.Series:
    """Annualized monthly realized volatility from daily squared returns."""
    r = daily_returns.dropna().astype(float)
    sums = r.pow(2).groupby(r.index.to_period("M")).sum()
    out = np.sqrt(sums * 12.0)
    out.index = out.index.to_timestamp("M")
    return out


def unexpected_volatility(realized_vol: pd.Series, expected_vol: pd.Series) -> pd.Series:
    """u_t = realized volatility_t - expected volatility_t."""
    return (realized_vol - expected_vol).rename("unexpected_vol")


def allocation_weights(unexpected: pd.Series, mode: str, lookback: int = LOOKBACK,
                       min_history: int = MIN_HISTORY) -> pd.Series:
    """Month-end risky-asset weights; trailing estimates exclude month t.

    linear: CFA digest mapping: 50% at mean, +/-34 percentage points per SD.
    switch: 100% equity below trailing mean surprise, else 100% cash.
    normal_cdf: related thesis-documented reconstruction, not claimed as the
                original article's exact equation.
    """
    u = unexpected.astype(float)
    prior = u.shift(1)
    mean = prior.rolling(lookback, min_periods=min_history).mean()
    std = prior.rolling(lookback, min_periods=min_history).std(ddof=1)
    z = (u - mean) / std.replace(0.0, np.nan)
    if mode == "linear":
        w = (0.50 - 0.34 * z).clip(0.0, 1.0)
    elif mode == "switch":
        w = (u < mean).astype(float).where(mean.notna())
    elif mode == "normal_cdf":
        vals = [
            NormalDist().cdf(float((m - x) / s))
            if np.isfinite(x) and np.isfinite(m) and np.isfinite(s) and s > 0 else np.nan
            for x, m, s in zip(u.to_numpy(), mean.to_numpy(), std.to_numpy(), strict=True)
        ]
        w = pd.Series(vals, index=u.index, dtype=float)
    else:
        raise ValueError(f"Unknown unexpected-volatility mode: {mode}")
    return w.rename("equity_weight")


def build_monthly_panel(prices: pd.DataFrame) -> pd.DataFrame:
    """Build monthly SPY/BIL returns and a prior-only expected-volatility proxy."""
    missing = {"SPY", "BIL"}.difference(prices.columns)
    if missing:
        raise ValueError(f"Missing required price columns: {sorted(missing)}")
    px = prices[["SPY", "BIL"]].sort_index().replace(0.0, np.nan).ffill().dropna()
    daily = px.pct_change(fill_method=None)
    rv = monthly_realized_volatility(daily["SPY"])
    monthly = (1.0 + daily).groupby(daily.index.to_period("M")).prod() - 1.0
    monthly.index = monthly.index.to_timestamp("M")
    panel = monthly.join(rv.rename("realized_vol"), how="inner")
    panel["expected_vol"] = panel["realized_vol"].shift(1).rolling(
        LOOKBACK, min_periods=MIN_HISTORY
    ).mean()
    panel["unexpected_vol"] = unexpected_volatility(panel["realized_vol"], panel["expected_vol"])
    return panel.dropna(subset=["SPY", "BIL", "unexpected_vol"])


def run_backtest(prices: pd.DataFrame, mode: str, cost_bps: float = COST_BPS) -> dict:
    """Apply month-t signal to month-(t+1) returns; deduct one-way turnover cost."""
    panel = build_monthly_panel(prices)
    weights = allocation_weights(panel["unexpected_vol"], mode)
    held = weights.shift(1).rename("equity_weight")
    gross = held * panel["SPY"] + (1.0 - held) * panel["BIL"]
    turnover = held.diff().abs().fillna(0.0)
    net = gross - turnover * (cost_bps / 10_000.0)
    result = pd.DataFrame({
        "return": net, "gross_return": gross, "equity_weight": held,
        "unexpected_vol": panel["unexpected_vol"], "turnover": turnover,
    }).dropna(subset=["return"])
    result["equity"] = (1.0 + result["return"]).cumprod()
    return {"results": result, "weights": weights, "panel": panel}


def load_prices(path: Path = DATA_PATH) -> pd.DataFrame:
    px = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    return px[["SPY", "BIL"]]


if __name__ == "__main__":
    for mode in ("linear", "switch", "normal_cdf"):
        out = run_backtest(load_prices(), mode)
        r, eq = out["results"]["return"], out["results"]["equity"]
        years = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1.0 / years) - 1.0
        sharpe = r.mean() / r.std(ddof=1) * np.sqrt(12.0)
        maxdd = (eq / eq.cummax() - 1.0).min()
        print(f"{mode:12s} CAGR={cagr:7.2%} Sharpe={sharpe:5.2f} MaxDD={maxdd:7.2%}")
