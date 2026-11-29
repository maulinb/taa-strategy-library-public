#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Neely, Rapach, Tu & Zhou (2014) PC-TECH equity-premium timing.

Labeled sandbox reconstruction on Yahoo SPY data, not a numerical replication:
the paper used S&P 500 total returns and Google Finance monthly volume from
1950-2011; this public proxy begins in 1993.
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

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
CACHE_PATH = os.path.join(DATA_DIR, "neely_2014_spy_daily.csv")
INITIAL_TRAIN_MONTHS = 181
MAX_COMPONENTS = 3
RISK_AVERSION = 5.0
MAX_EQUITY_WEIGHT = 1.5
TRANSACTION_COST = 0.005

MODE_REGISTRY = {
    "pc_tech": {"label": "Neely et al. (2014) PC-TECH — SPY proxy", "kind": "pc_tech"},
    "historical_average": {"label": "Historical-average forecast benchmark — SPY proxy", "kind": "ha"},
}
MODES = {"NeelyEquityPremiumTiming": list(MODE_REGISTRY)}
DATA_SOURCES = {"yahoo": ["SPY"], "fred": ["TB3MS"], "parquet": [], "csv": []}


def _period_series(series: pd.Series) -> pd.Series:
    out = pd.Series(series.to_numpy(dtype=float), index=pd.PeriodIndex(series.index, freq="M"))
    return out[~out.index.duplicated(keep="last")].sort_index()


def technical_indicators(monthly_price: pd.Series, monthly_volume: pd.Series) -> pd.DataFrame:
    """The paper's 14 binary MA, momentum, and on-balance-volume indicators."""
    p = monthly_price.astype(float).sort_index()
    v = monthly_volume.astype(float).reindex(p.index)
    if (p.dropna() <= 0).any() or (v.dropna() < 0).any():
        raise ValueError("Prices must be positive and volume non-negative.")
    out = {}
    for short in (1, 2, 3):
        sma = p.rolling(short, min_periods=short).mean()
        for long in (9, 12):
            lma = p.rolling(long, min_periods=long).mean()
            out[f"MA_{short}_{long}"] = (sma >= lma).astype(float).where(sma.notna() & lma.notna())
    for lookback in (9, 12):
        lagged = p.shift(lookback)
        out[f"MOM_{lookback}"] = (p >= lagged).astype(float).where(p.notna() & lagged.notna())
    direction = np.sign(p.diff()).replace(0.0, 1.0)
    obv = (v * direction).fillna(0.0).cumsum()
    for short in (1, 2, 3):
        sma = obv.rolling(short, min_periods=short).mean()
        for long in (9, 12):
            lma = obv.rolling(long, min_periods=long).mean()
            out[f"VOL_{short}_{long}"] = (sma >= lma).astype(float).where(sma.notna() & lma.notna())
    frame = pd.DataFrame(out, index=p.index)
    if frame.shape[1] != 14:
        raise AssertionError("PC-TECH must contain exactly 14 indicators.")
    return frame


def _pca_scores(signals: pd.DataFrame) -> pd.DataFrame:
    x = signals.astype(float)
    mean = x.mean()
    scale = x.std(ddof=0).replace(0.0, 1.0)
    z = ((x - mean) / scale).fillna(0.0).to_numpy(float)
    _, _, vt = np.linalg.svd(z, full_matrices=False)
    k = min(MAX_COMPONENTS, vt.shape[0], vt.shape[1])
    return pd.DataFrame(z @ vt[:k].T, index=x.index, columns=[f"PC{i+1}" for i in range(k)])


def _ols_adjusted_r2(y: np.ndarray, x: np.ndarray) -> tuple[float, np.ndarray]:
    design = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    residual = y - design @ beta
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 0.0 if sst <= 1e-15 else 1.0 - float(residual @ residual) / sst
    n, k = design.shape
    adjusted = 1.0 - (1.0 - r2) * (n - 1) / max(n - k, 1)
    return adjusted, beta


def pc_tech_forecasts(
    monthly_price: pd.Series,
    monthly_volume: pd.Series,
    monthly_rf: pd.Series,
    initial_train_months: int = INITIAL_TRAIN_MONTHS,
) -> pd.DataFrame:
    """Expanding PC-TECH forecast; only data available at each month-end is used."""
    p = _period_series(monthly_price)
    v = _period_series(monthly_volume).reindex(p.index)
    rf = _period_series(monthly_rf).reindex(p.index)
    log_excess = np.log(p / p.shift(1)) - np.log1p(rf)
    signals = technical_indicators(p, v).dropna()
    rows = []
    for t in range(initial_train_months - 1, len(signals) - 1):
        window = signals.iloc[: t + 1]
        scores = _pca_scores(window)
        # Pair F_(s-1) with realized r_s, through the current decision month.
        y = log_excess.reindex(window.index[1:]).to_numpy(float)
        x = scores.iloc[:-1].to_numpy(float)
        valid = np.isfinite(y) & np.isfinite(x).all(axis=1)
        y, x = y[valid], x[valid]
        if len(y) < initial_train_months - 1:
            continue
        candidates = []
        for k in range(1, min(MAX_COMPONENTS, x.shape[1], len(y) - 2) + 1):
            adj, beta = _ols_adjusted_r2(y, x[:, :k])
            candidates.append((adj, k, beta))
        if not candidates:
            continue
        _, k, beta = max(candidates, key=lambda item: (item[0], -item[1]))
        forecast_log = float(beta[0] + scores.iloc[-1, :k].to_numpy() @ beta[1:])
        forecast_simple = float(np.expm1(forecast_log))
        realized = np.expm1(log_excess.reindex(p.index[: p.index.get_loc(window.index[-1]) + 1])).dropna()
        variance = float(realized.iloc[-60:].var(ddof=1)) if len(realized) >= 60 else np.nan
        if not np.isfinite(variance) or variance <= 0:
            continue
        weight = float(np.clip(forecast_simple / (RISK_AVERSION * variance), 0.0, MAX_EQUITY_WEIGHT))
        rows.append((window.index[-1], forecast_log, forecast_simple, variance, weight, k))
    if not rows:
        return pd.DataFrame(columns=["forecast_log", "forecast_simple", "variance", "equity_weight", "components"])
    result = pd.DataFrame(
        rows, columns=["decision_month", "forecast_log", "forecast_simple", "variance", "equity_weight", "components"]
    ).set_index("decision_month")
    result["cash_weight"] = 1.0 - result["equity_weight"]
    return result


def historical_average_forecasts(
    monthly_price: pd.Series, monthly_rf: pd.Series, initial_train_months: int = INITIAL_TRAIN_MONTHS
) -> pd.DataFrame:
    p = _period_series(monthly_price)
    rf = _period_series(monthly_rf).reindex(p.index)
    log_excess = np.log(p / p.shift(1)) - np.log1p(rf)
    rows = []
    for t in range(initial_train_months, len(p) - 1):
        realized = np.expm1(log_excess.iloc[1 : t + 1]).dropna()
        if len(realized) < initial_train_months - 1:
            continue
        variance = float(realized.iloc[-60:].var(ddof=1)) if len(realized) >= 60 else np.nan
        if not np.isfinite(variance) or variance <= 0:
            continue
        forecast = float(realized.mean())
        weight = float(np.clip(forecast / (RISK_AVERSION * variance), 0.0, MAX_EQUITY_WEIGHT))
        rows.append((p.index[t], forecast, variance, weight))
    if not rows:
        return pd.DataFrame(columns=["forecast_simple", "variance", "equity_weight", "cash_weight"])
    result = pd.DataFrame(rows, columns=["decision_month", "forecast_simple", "variance", "equity_weight"]).set_index(
        "decision_month"
    )
    result["cash_weight"] = 1.0 - result["equity_weight"]
    return result


class NeelyEquityPremiumTiming(Algo):
    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NeelyEquityPremiumTiming":
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        return NeelyEquityPremiumTiming(mode=mode, **kwargs)

    def __init__(self, mode: str = "pc_tech", initial_train_months: int = INITIAL_TRAIN_MONTHS, **kwargs):
        super().__init__(min_history_months=initial_train_months, **kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode
        self.initial_train_months = int(initial_train_months)
        self._forecasts = pd.DataFrame()

    def run_daily_direct(self, daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        required = {"SPY", "Volume", "RF_MONTHLY"}
        missing = required.difference(daily.columns)
        if missing:
            raise ValueError(f"Daily data missing columns: {sorted(missing)}")
        data = daily.loc[:, ["SPY", "Volume", "RF_MONTHLY"]].copy().sort_index()
        data.index = pd.to_datetime(data.index).tz_localize(None)
        data = data.apply(pd.to_numeric, errors="coerce").dropna()
        if (data["SPY"] <= 0).any() or (data["RF_MONTHLY"] <= -1).any():
            raise ValueError("Invalid SPY level or risk-free return.")
        periods = data.index.to_period("M")
        last_dates = pd.Series(data.index, index=data.index).groupby(periods).last()
        p = data["SPY"].groupby(periods).last()
        v = data["Volume"].groupby(periods).sum()
        rf = data["RF_MONTHLY"].groupby(periods).last()
        if self.mode == "pc_tech":
            forecasts = pc_tech_forecasts(p, v, rf, self.initial_train_months)
        else:
            forecasts = historical_average_forecasts(p, rf, self.initial_train_months)
        if forecasts.empty:
            raise ValueError("No forecasts; check the 15-year warmup and data coverage.")
        self._forecasts = forecasts
        w = forecasts["equity_weight"]
        first_period = w.index[0]
        first_date = last_dates.loc[first_period]
        # A month-end forecast is known only at that month's final close.
        # Carry it forward from the actual decision timestamp; mapping by
        # calendar month would leak the month-end signal into earlier sessions
        # and would also replace it with the next month's signal too early.
        decision_weights = pd.Series(w.to_numpy(float), index=pd.DatetimeIndex(last_dates.loc[w.index]))
        spy_weight = decision_weights.reindex(data.index, method="ffill").loc[first_date:]
        daily_weight = pd.DataFrame({"SPY": spy_weight, "CASH": 1.0 - spy_weight}, index=spy_weight.index)

        spy_gross = data["SPY"].pct_change(fill_method=None).add(1.0).fillna(1.0)
        n_days = data["SPY"].groupby(periods).transform("size").to_numpy(float)
        cash_gross = np.power(1.0 + data["RF_MONTHLY"].to_numpy(float), 1.0 / n_days)
        x = pd.DataFrame({"SPY": spy_gross, "CASH": cash_gross}, index=data.index).loc[daily_weight.index]
        b = daily_weight.loc[x.index]
        result = AlgoResult(x, b, initial_wealth=initial_wealth)
        result.fee = TRANSACTION_COST
        result.mode = self.mode
        return result

    def run(self, S, n_jobs=1, log_progress=True) -> AlgoResult:
        if not os.path.exists(CACHE_PATH):
            from research.sandbox.prepare_neely_2014_data import build_panel
            build_panel(CACHE_PATH)
        daily = pd.read_csv(CACHE_PATH, index_col=0, parse_dates=True)
        return self.run_daily_direct(daily)


if __name__ == "__main__":
    if not os.path.exists(CACHE_PATH):
        from research.sandbox.prepare_neely_2014_data import build_panel
        build_panel(CACHE_PATH)
    panel = pd.read_csv(CACHE_PATH, index_col=0, parse_dates=True)
    algo = NeelyEquityPremiumTiming.from_registry("pc_tech")
    result = algo.run_daily_direct(panel)
    print(f"PC-TECH SPY proxy: terminal wealth={result.equity.iloc[-1]:.4f}; decisions={len(algo._forecasts)}")
    print(f"Forecast window: {algo._forecasts.index[0]} -> {algo._forecasts.index[-1]}")
