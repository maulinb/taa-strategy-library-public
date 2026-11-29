#!/usr/bin/env python3
"""Zakamulin (2023) lag-5 return predictability: causal SPY strategy adaptation.

Paper: A New Predictability Pattern in the US Stock Market Returns,
Journal of Portfolio Management 49(3), 169-183, DOI 10.3905/jpm.2022.1.437.

The public abstract establishes that monthly market returns are related to
market returns five months earlier, with predictability varying by calendar
month. The complete article equations and portfolio rule were not available
for this implementation. This is a paper-inspired trading adaptation, not a
numerical paper replication.

At the end of month t-1, estimate an expanding OLS model using only completed
monthly observations through t-1. Forecast month t from the market return at
t-5. Compare a pooled model with twelve calendar-month-specific models. A
positive forecast holds SPY; otherwise hold BIL. The signal for month t is
available at t-1 because both the predictor and estimation sample are known.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "taa_prices.csv"
LAG_MONTHS = 5
POOLED_MIN_HISTORY = 60
MONTHLY_MIN_HISTORY = 8
COST_BPS = 5.0


def monthly_price_panel(prices: pd.DataFrame) -> pd.DataFrame:
    """Convert daily adjusted prices into month-end SPY/BIL returns."""
    required = {"SPY", "BIL"}
    missing = required.difference(prices.columns)
    if missing:
        raise ValueError(f"Missing required price columns: {sorted(missing)}")
    px = prices[["SPY", "BIL"]].copy().sort_index()
    if not isinstance(px.index, pd.DatetimeIndex):
        raise TypeError("prices must have a DatetimeIndex")
    px = px.apply(pd.to_numeric, errors="coerce").replace(0.0, np.nan)
    month_end = px.resample("ME").last().dropna(how="all").ffill()
    returns = month_end.pct_change(fill_method=None)
    returns.columns = ["SPY", "BIL"]
    return returns.dropna(subset=["SPY", "BIL"])


def _ols_forecast(x_train: np.ndarray, y_train: np.ndarray, x_next: float) -> float:
    """OLS forecast with intercept; return NaN for degenerate predictor data."""
    if len(x_train) < 2 or not np.isfinite(x_next):
        return np.nan
    x_mean = float(np.mean(x_train))
    y_mean = float(np.mean(y_train))
    centered = x_train - x_mean
    denom = float(centered @ centered)
    if denom <= 1e-14:
        return np.nan
    beta = float(centered @ (y_train - y_mean) / denom)
    alpha = y_mean - beta * x_mean
    return float(alpha + beta * x_next)


def lag5_forecasts(
    monthly_returns: pd.Series,
    mode: str = "pooled",
    lag: int = LAG_MONTHS,
    min_history: int | None = None,
) -> pd.Series:
    """Expanding-window one-step forecasts from r[t-lag] to r[t]."""
    if mode not in {"pooled", "calendar_month"}:
        raise ValueError("mode must be pooled or calendar_month")
    if lag < 1:
        raise ValueError("lag must be >= 1")
    y = monthly_returns.astype(float).sort_index()
    if not isinstance(y.index, pd.DatetimeIndex):
        raise TypeError("monthly_returns must have a DatetimeIndex")
    x = y.shift(lag)
    required = min_history if min_history is not None else (
        POOLED_MIN_HISTORY if mode == "pooled" else MONTHLY_MIN_HISTORY
    )
    forecasts = pd.Series(np.nan, index=y.index, name=f"forecast_{mode}", dtype=float)

    for i in range(len(y)):
        if not np.isfinite(x.iloc[i]):
            continue
        hist = pd.DataFrame({"x": x.iloc[:i], "y": y.iloc[:i]}).dropna()
        if mode == "calendar_month":
            hist = hist.loc[hist.index.month == y.index[i].month]
        if len(hist) < required:
            continue
        forecasts.iloc[i] = _ols_forecast(
            hist["x"].to_numpy(dtype=float),
            hist["y"].to_numpy(dtype=float),
            float(x.iloc[i]),
        )
    return forecasts


def run_backtest(
    prices: pd.DataFrame,
    mode: str = "calendar_month",
    cost_bps: float = COST_BPS,
    lag: int = LAG_MONTHS,
    min_history: int | None = None,
) -> dict:
    """Backtest long-only SPY/BIL switching with one-way turnover costs."""
    panel = monthly_price_panel(prices)
    forecast = lag5_forecasts(panel["SPY"], mode=mode, lag=lag, min_history=min_history)
    weight = (\n        forecast.gt(0.0).astype(float).where(forecast.notna()).rename("equity_weight")\n    )
    # Forecast row t is formed using information available at t-1.
    held = weight
    gross = held * panel["SPY"] + (1.0 - held) * panel["BIL"]
    turnover = held.diff().abs().fillna(0.0)
    net = gross - turnover * (cost_bps / 10_000.0)
    result = pd.DataFrame({
        "return": net,
        "gross_return": gross,
        "equity_weight": held,
        "forecast": forecast,
        "lag5_return": panel["SPY"].shift(lag),
        "turnover": turnover,
    }).dropna(subset=["return", "equity_weight"])
    result["equity"] = (1.0 + result["return"]).cumprod()
    return {"results": result, "panel": panel, "forecast": forecast, "weights": weight}


def buy_and_hold(prices: pd.DataFrame) -> pd.DataFrame:
    panel = monthly_price_panel(prices)
    out = panel[["SPY"]].rename(columns={"SPY": "return"}).dropna()
    out["equity"] = (1.0 + out["return"]).cumprod()
    return out


def performance_metrics(returns: pd.Series) -> dict[str, float]:
    r = returns.dropna().astype(float)
    if r.empty:
        return {"cagr": np.nan, "sharpe": np.nan, "max_drawdown": np.nan}
    equity = (1.0 + r).cumprod()
    years = max((equity.index[-1] - equity.index[0]).days / 365.25, 1.0 / 12.0)
    cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(12.0)) if len(r) > 1 else np.nan
    sharpe = (\n        float(r.mean() / r.std(ddof=1) * np.sqrt(12.0))\n        if len(r) > 1 and r.std(ddof=1) > 0\n        else np.nan\n    )
    maxdd = float((equity / equity.cummax() - 1.0).min())
    return {\n        "cagr": cagr,\n        "sharpe": sharpe,\n        "annualized_vol": vol,\n        "max_drawdown": maxdd,\n    }


def load_prices(path: Path = DATA_PATH) -> pd.DataFrame:
    prices = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    return prices[["SPY", "BIL"]]


if __name__ == "__main__":
    prices = load_prices()
    for mode in ("pooled", "calendar_month"):
        out = run_backtest(prices, mode=mode)
        metrics = performance_metrics(out["results"]["return"])
        print(f"{mode:15s} n={len(out['results']):4d} "
              f"CAGR={metrics['cagr']:7.2%} Sharpe={metrics['sharpe']:5.2f} "
              f"Vol={metrics['annualized_vol']:7.2%} "
              f"MaxDD={metrics['max_drawdown']:7.2%}")
    bh = buy_and_hold(prices)
    metrics = performance_metrics(bh["return"])
    print(f"{'buy_hold':15s} n={len(bh):4d} "
          f"CAGR={metrics['cagr']:7.2%} Sharpe={metrics['sharpe']:5.2f} "
          f"Vol={metrics['annualized_vol']:7.2%} "
          f"MaxDD={metrics['max_drawdown']:7.2%}")
