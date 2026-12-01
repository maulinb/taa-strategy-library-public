#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared helpers for the 2026-11-28 G2 trend / valuation / calendar papers.

Paper-convention statistics live here and are never quoted as the library
headline. Canonical CAGR / vol / Sharpe / max drawdown come from
``taa_common.metrics.perf_stats``.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def ensure_offline() -> None:
    os.environ.setdefault("TAA_OFFLINE", "1")


def canonical_stats(simple_returns: pd.Series) -> dict:
    """Library stats. Sharpe is CAGR / vol with a zero risk-free rate."""
    from taa_common.metrics import perf_stats

    r = pd.Series(simple_returns).dropna().astype(float)
    if len(r) < 3:
        return {"CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan,
                "Start": None, "End": None}
    equity = (1.0 + r).cumprod()
    stats = perf_stats(equity)
    return {
        "CAGR": float(stats["CAGR"]),
        "Vol": float(stats["Vol"]),
        "Sharpe": float(stats["Sharpe"]),
        "MaxDD": float(stats["MaxDD"]),
        "Start": stats["Start"],
        "End": stats["End"],
    }


def paper_arithmetic_stats(
    simple_returns: pd.Series,
    periods_per_year: float,
    rf: pd.Series | None = None,
) -> dict:
    """PAPER-CONVENTION arithmetic mean, vol, and excess Sharpe.

    Mean and vol are arithmetic, annualised by ``periods_per_year`` (12, 252,
    or 365). Sharpe is mean(excess) / std(simple) * sqrt(periods), matching
    the Zakamulin and Detzel tables. This is not the library Sharpe.
    """
    r = pd.Series(simple_returns).astype(float)
    if rf is None:
        ex = r
    else:
        ex = r - pd.Series(rf).astype(float).reindex(r.index)
    pair = pd.concat([r.rename("r"), ex.rename("ex")], axis=1).dropna()
    if len(pair) < 3:
        return {"mean": np.nan, "vol": np.nan, "sharpe": np.nan, "n": int(len(pair))}
    vol = float(pair["r"].std(ddof=1) * np.sqrt(periods_per_year))
    mu = float(pair["r"].mean() * periods_per_year)
    sig = float(pair["r"].std(ddof=1))
    sharpe = float(pair["ex"].mean() / sig * np.sqrt(periods_per_year)) if sig > 0 else np.nan
    return {"mean": mu, "vol": vol, "sharpe": sharpe, "n": int(len(pair))}


def max_drawdown(simple_returns: pd.Series) -> float:
    r = pd.Series(simple_returns).dropna().astype(float)
    if r.empty:
        return np.nan
    equity = (1.0 + r).cumprod()
    peak = equity.cummax()
    return float((equity / peak - 1.0).min())


def drawdown_episodes(simple_returns: pd.Series, n: int = 3) -> list[dict]:
    """Largest peak-to-trough episodes on the compounded wealth path."""
    r = pd.Series(simple_returns).dropna().astype(float)
    if len(r) < 5:
        return []
    equity = (1.0 + r).cumprod()
    peak = equity.cummax()
    dd = equity / peak - 1.0
    episodes = []
    in_dd = False
    start = None
    trough = None
    for dt, val in dd.items():
        if val < 0 and not in_dd:
            in_dd = True
            start = dt
            trough = dt
        elif val < 0 and in_dd:
            if val < dd.loc[trough]:
                trough = dt
        elif val == 0 and in_dd:
            episodes.append((float(dd.loc[trough]), start, trough, dt))
            in_dd = False
    if in_dd:
        episodes.append((float(dd.loc[trough]), start, trough, equity.index[-1]))
    episodes.sort(key=lambda x: x[0])
    out = []
    for depth, start, trough, recover in episodes[:n]:
        out.append({
            "depth": depth,
            "start": str(pd.Timestamp(start).date()),
            "trough": str(pd.Timestamp(trough).date()),
            "recover": str(pd.Timestamp(recover).date()),
        })
    return out


def month_end_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last date present in ``index`` for each calendar month."""
    idx = pd.DatetimeIndex(index)
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(s.index.to_period("M")).tail(1).values)


def compound_months(daily_simple: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Compound daily simple returns. Label by the last session of the month."""
    is_series = isinstance(daily_simple, pd.Series)
    frame = daily_simple.to_frame() if is_series else daily_simple.copy()
    frame = frame.sort_index().astype(float)
    periods = frame.index.to_period("M")
    monthly = (1.0 + frame).groupby(periods, sort=True).prod(min_count=1) - 1.0
    last = frame.groupby(periods, sort=True).tail(1).index
    monthly.index = last
    if is_series:
        out = monthly.iloc[:, 0]
        out.name = daily_simple.name
        return out
    return monthly


def level_from_simple(simple: pd.Series, start: float = 100.0) -> pd.Series:
    """Level whose close-to-close relative equals 1 + the simple return.

    ``level[t] / level[t-1] - 1`` equals ``simple[t]`` wherever both levels
    are finite. An internal missing return makes the level missing from that
    date forward so a gap is not compounded across.
    """
    r = pd.Series(simple).astype(float)
    level = start * (1.0 + r).cumprod()
    level.name = getattr(simple, "name", None)
    return level


def french_ff3_monthly() -> pd.DataFrame:
    """French FF3 monthly factors as decimals, indexed by calendar month."""
    frame = pd.read_parquet(DATA / "french_ff3_monthly.parquet").astype(float) / 100.0
    frame.index = pd.DatetimeIndex(frame.index).to_period("M")
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    return frame


def french_rf_on_dates(dates: pd.DatetimeIndex, freq: str) -> pd.Series:
    """Risk-free simple return aligned to ``dates``.

    ``freq='M'`` uses the monthly French RF. ``freq='D'`` uses the daily
    French RF and forward-fills across weekends (Bitcoin's 7-day calendar).
    Values are decimals.
    """
    dates = pd.DatetimeIndex(dates)
    if freq == "M":
        rf = french_ff3_monthly()["RF"]
        out = pd.Series(rf.reindex(dates.to_period("M")).to_numpy(), index=dates, name="RF")
        return out
    if freq != "D":
        raise ValueError("freq must be 'M' or 'D'")
    daily = pd.read_parquet(DATA / "french_rf_daily.parquet")["RF"].astype(float) / 100.0
    daily.index = pd.DatetimeIndex(daily.index).tz_localize(None)
    daily = daily.sort_index()
    out = daily.reindex(dates.union(daily.index)).sort_index().ffill().reindex(dates)
    return out.rename("RF")


def shiller_monthly() -> pd.DataFrame:
    """Shiller P, D, E, CPI plus the monthly total simple return.

    Total return is ``(P_t + D_t/12) / P_{t-1} - 1``. Dividend and earnings
    are annual rates. Months with a missing dividend are left missing rather
    than filled.
    """
    sh = pd.read_parquet(DATA / "shiller_ie_monthly.parquet").sort_index()
    sh.index = pd.DatetimeIndex(sh.index).tz_localize(None)
    price = sh["P"].astype(float)
    dividend = sh["D"].astype(float)
    total = (price + dividend / 12.0) / price.shift(1) - 1.0
    total = total.where(price.notna() & dividend.notna() & price.shift(1).notna() & (price.shift(1) > 0))
    sh = sh.copy()
    sh["TR"] = total
    return sh


def map_monthly_to_dates(monthly: pd.Series, dates: pd.DatetimeIndex) -> pd.Series:
    """Hold a month-labelled series constant on every date in that month."""
    series = pd.Series(monthly).copy()
    series.index = pd.DatetimeIndex(series.index).to_period("M")
    series = series[~series.index.duplicated(keep="last")]
    dates = pd.DatetimeIndex(dates)
    return pd.Series(series.reindex(dates.to_period("M")).to_numpy(), index=dates, name=series.name)


def ols_fit(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS with an intercept column already inside ``x``. Returns coef, fitted."""
    if len(y) < x.shape[1] + 2:
        raise ValueError("OLS sample is shorter than the parameter count plus two.")
    coef, _, _, _ = np.linalg.lstsq(x, y, rcond=None)
    return coef, x @ coef


def fmt_pct(x: float, digits: int = 2) -> str:
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{100.0 * x:.{digits}f}%"


def fmt_num(x: float, digits: int = 3) -> str:
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x:.{digits}f}"
