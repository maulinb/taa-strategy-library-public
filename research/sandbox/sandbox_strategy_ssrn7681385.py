#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Momentum Timing and Leverage: Crash Signals, Exposure Caps, and Portfolio Performance.

SOURCE
------
Feng, Huang & Li (2026), "Momentum Timing and Leverage: Crash Signals,
Exposure Caps, and Portfolio Performance", forthcoming in The Journal of
Investing, SSRN 7681385, version 10 November 2026.
PDF: docs/literature/ssrn-7681385.pdf
Full extracted text: research/paper_text/ssrn-7681385.txt
Replication status: RULE RECONSTRUCTION from the complete paper text. The
monthly factor data are not bundled in the repository, so no paper-window
performance claim is made by this module until the exact French/FRED input
panel is supplied. Equations, state definitions, and portfolio rules below
follow Sections 2, 3 and 5.

ALGORITHM INTUITION
-------------------
The strategy predicts next-month long-short momentum returns from the
preceding market bear state and realized market variance. A negative
forecast is a crash warning. The portfolio can either scale exposure to a
fixed volatility budget or use the warning to cut that exposure. The paper
shows that fixed leverage magnifies losses without improving gross Sharpe;
the warning overlay is more interesting, but its Sharpe benefit is fragile.

WHEN IT WORKS
-------------
It can help when a negative DM forecast precedes a large momentum reversal.
The long-history model warned ahead of three of six pre-defined crash months
in 2005-2026. The 15% risk-budget overlay improved the sample Sharpe and
drawdown relative to the matched risk-only strategy.

WHEN IT DOESN'T
---------------
It misses half of the six extreme losses and issues 25 non-crash warnings.
The paper finds that the Sharpe improvement is statistically uncertain and
disappears when the three correctly warned crash months are removed. A simple
market-volatility score ranks crashes nearly as well. Factor leverage also
omits financing, collateral, and implementation costs in the published gross
comparison.

PAPER-UNIQUE ITEMS
------------------
- MOM is the Kenneth French monthly long-short momentum factor.
- Bear state: trailing 24-month compounded total market return < 0.
- DM forecast: expanding OLS of MOM[t+1] on intercept, Bear[t], annualized
  realized market variance[t], and Bear[t] x variance[t].
- Composite alternative: MOM[t+1] on intercept, Bear-or-high-VIX[t], and
  realized variance[t]. High VIX means month-end VIX exceeds the expanding
  80th percentile of at least 60 earlier monthly observations.
- Refit each month using only earlier signal/next-return pairs.
- Volatility scaling: fixed pre-2005 monthly target standard deviation 5.77%,
  divided by the trailing 12-month MOM standard deviation; cap at 1x or 2x.
- DM long-only mean/variance exposure: max(0, forecast / trailing 12-month
  MOM variance), capped at 1x or 2x.
- Risk-budget overlay: 15% annual volatility target divided by trailing
  12-month MOM volatility, capped at 2x; set exposure to zero (or half) when
  the prior-month DM forecast is negative.
- All signals are formed at month-end t and apply to MOM return t+1.

DRAWDOWN ANATOMY
----------------
Published static MOM maximum drawdown is -57.8% over January 2005-April 2026.
Constant 1.6x leverage deepens it to -78.4%. The 1966-trained DM long-only
cap1 rule reports -40.7%; cap2 reports -47.0%. The 15% risk budget reports
-36.8%, versus -32.2% with the full DM warning overlay. These are gross
factor-payoff figures, not financed account returns.

WHERE TO FIND RESULTS
---------------------
- Sandbox module: research/sandbox/sandbox_strategy_ssrn7681385.py
- Tests: tests/test_ssrn7681385_sandbox.py
- Default cache: research/sandbox/data/ssrn_7681385_monthly.csv. If absent,
  main() downloads the Kenneth French monthly/daily factor files and FRED
  VIXCLS, builds the required panel, and caches it locally (the cache is
  git-ignored). An existing CSV at data/ssrn_7681385_monthly.csv takes
  precedence as a user-supplied snapshot.
- Columns: Date, MOM, MKT, RV, VIX. MOM and MKT are decimal monthly returns;
  RV is 12 x sum of daily total-market-return squares within the formation
  month; VIX is the final daily VIX observation. Fama-French values are
  converted from percent to decimals.
- main() is hard-coded and has no CLI prompts. It prints 2005-01 through
  2026-04 metrics. Current French downloads can reflect later CRSP/CIZ
  revisions than the data vintage available to the 2026 paper.
- No production registry, shared framework, or data cache is changed.

MAINTENANCE NOTE
----------------
Do not change the signal definitions, formation timing, caps, or data
conventions without updating this source record and the tests. Do not
describe a proxy data panel as a paper replication. All exposures in this
module are decision-date weights; the base AlgoResult runner applies the
single next-period lag.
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

PAPER_START = "2005-01-01"
PAPER_END = "2026-04-30"
VOL_SCALE_TARGET_MONTHLY = 0.0577
DEFAULT_RISK_TARGET_ANNUAL = 0.15
DEFAULT_CAP = 2.0

MODE_REGISTRY = {
    "static_1x": {"kind": "fixed", "weight": 1.0},
    "constant_0891": {"kind": "fixed", "weight": 0.891},
    "constant_1p6": {"kind": "fixed", "weight": 1.6},
    "dm_warning": {"kind": "warning", "model": "dm", "warning_fraction": 0.0},
    "dm1995_warning": {"kind": "warning", "model": "dm1995", "warning_fraction": 0.0},
    "dm1995_half_warning": {"kind": "warning", "model": "dm1995", "warning_fraction": 0.5},
    "dm_half_warning": {"kind": "warning", "model": "dm", "warning_fraction": 0.5},
    "vol_scale_cap1": {"kind": "vol_scale", "cap": 1.0},
    "vol_scale_cap2": {"kind": "vol_scale", "cap": 2.0},
    "dm_long_cap1": {"kind": "mean_variance", "model": "dm", "cap": 1.0},
    "dm_long_cap2": {"kind": "mean_variance", "model": "dm", "cap": 2.0},
    "dm1995_long_cap1": {
        "kind": "mean_variance",
        "model": "dm1995",
        "cap": 1.0,
    },
    "dm1995_long_cap2": {
        "kind": "mean_variance",
        "model": "dm1995",
        "cap": 2.0,
    },
    "composite_long_cap1": {
        "kind": "mean_variance",
        "model": "composite",
        "cap": 1.0,
    },
    "composite_long_cap2": {
        "kind": "mean_variance",
        "model": "composite",
        "cap": 2.0,
    },
    "risk_budget_15": {"kind": "risk_budget", "warning_fraction": 1.0},
    "risk_budget_15_dm": {"kind": "risk_budget", "model": "dm", "warning_fraction": 0.0},
    "risk_budget_15_dm_half": {
        "kind": "risk_budget",
        "model": "dm",
        "warning_fraction": 0.5,
    },
    "risk_budget_15_dm1995": {
        "kind": "risk_budget",
        "model": "dm1995",
        "warning_fraction": 0.0,
    },
}


def prepare_state_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Build month-t state variables using information available at month t close."""
    required = {"MOM", "MKT", "RV"}
    missing = required.difference(panel.columns)
    if missing:
        raise ValueError(f"Missing required factor-panel columns: {sorted(missing)}")
    out = panel.copy().sort_index()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    for col in ("MOM", "MKT", "RV"):
        out[col] = pd.to_numeric(out[col], errors="coerce")

    mkt24 = (1.0 + out["MKT"]).rolling(24, min_periods=24).apply(np.prod, raw=True) - 1.0
    out["BEAR"] = (mkt24 < 0.0).where(mkt24.notna())
    if "VIX" in out:
        out["VIX"] = pd.to_numeric(out["VIX"], errors="coerce")
        vix_cut = out["VIX"].shift(1).expanding(min_periods=60).quantile(0.80)
        high_vix = (out["VIX"] > vix_cut).where(vix_cut.notna())
        out["COMPOSITE"] = ((out["BEAR"] == 1.0) | (high_vix == 1.0)).where(out["BEAR"].notna() & high_vix.notna())
    else:
        out["COMPOSITE"] = np.nan
    return out


def expanding_forecast(
    panel: pd.DataFrame,
    model: str = "dm",
    start_date: str | None = None,
    min_train: int = 36,
) -> pd.Series:
    """Expanding OLS forecast for MOM[t+1], trained only on signal dates < t."""
    states = prepare_state_panel(panel)
    if model in ("dm", "dm1995"):
        start_date = start_date or ("1995-01-01" if model == "dm1995" else "1966-01-01")
        features = ["BEAR", "RV"]
        interaction = True
    elif model == "composite":
        start_date = start_date or "1995-01-01"
        features = ["COMPOSITE", "RV"]
        interaction = False
    else:
        raise ValueError(f"Unknown forecast model: {model}")

    x = states[features].copy()
    if interaction:
        x["BEAR_RV"] = x["BEAR"] * x["RV"]
    x.insert(0, "INTERCEPT", 1.0)
    y = states["MOM"].shift(-1)
    eligible = states.index >= pd.Timestamp(start_date)
    forecasts = pd.Series(np.nan, index=states.index, name=f"forecast_{model}")

    x_values = x.to_numpy(dtype=float)
    y_values = y.to_numpy(dtype=float)
    valid = np.isfinite(x_values).all(axis=1) & np.isfinite(y_values) & eligible

    for i in range(len(states)):
        # A signal dated i is not allowed to train on its own t+1 target.
        train_mask = valid & (np.arange(len(states)) < i)
        if int(train_mask.sum()) < min_train:
            continue
        beta, *_ = np.linalg.lstsq(x_values[train_mask], y_values[train_mask], rcond=None)
        if np.isfinite(x_values[i]).all():
            forecasts.iloc[i] = float(x_values[i] @ beta)
    return forecasts


def strategy_weights(
    panel: pd.DataFrame,
    mode: str = "risk_budget_15_dm",
    risk_target_annual: float = DEFAULT_RISK_TARGET_ANNUAL,
    min_train: int = 36,
) -> pd.Series:
    """Return month-end decision weights for one selected paper mode."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown SSRN 7681385 mode: {mode}")
    cfg = MODE_REGISTRY[mode]
    states = prepare_state_panel(panel)
    mom = states["MOM"]
    trailing_vol = mom.rolling(12, min_periods=12).std(ddof=1)
    trailing_var = trailing_vol.pow(2)

    kind = cfg["kind"]
    if kind == "fixed":
        weights = pd.Series(float(cfg["weight"]), index=states.index)
    elif kind == "vol_scale":
        cap = float(cfg["cap"])
        weights = VOL_SCALE_TARGET_MONTHLY / trailing_vol
        weights = weights.clip(lower=0.0, upper=cap)
    elif kind == "warning":
        forecast = expanding_forecast(states, cfg["model"], min_train=min_train)
        fraction = float(cfg["warning_fraction"])
        weights = pd.Series(1.0, index=states.index)
        weights.loc[forecast < 0.0] = fraction
        weights.loc[forecast.isna()] = np.nan
    elif kind == "mean_variance":
        forecast = expanding_forecast(states, cfg["model"], min_train=min_train)
        cap = float(cfg["cap"])
        weights = (forecast / trailing_var).clip(lower=0.0, upper=cap)
    elif kind == "risk_budget":
        target_monthly = float(risk_target_annual) / np.sqrt(12.0)
        weights = (target_monthly / trailing_vol).clip(lower=0.0, upper=DEFAULT_CAP)
        if "model" in cfg:
            forecast = expanding_forecast(states, cfg["model"], min_train=min_train)
            fraction = float(cfg["warning_fraction"])
            warning_multiplier = pd.Series(1.0, index=states.index)
            warning_multiplier.loc[forecast < 0.0] = fraction
            warning_multiplier.loc[forecast.isna()] = np.nan
            weights = weights * warning_multiplier
    else:
        raise RuntimeError(f"Unhandled mode kind: {kind}")

    if kind != "fixed":
        weights = weights.where(trailing_vol.notna())
    return weights.rename(mode)


def performance(monthly_returns: pd.Series) -> dict[str, float]:
    """Paper-style annualized factor-return statistics from monthly simple returns."""
    r = pd.Series(monthly_returns).dropna().astype(float)
    if len(r) < 2:
        return {k: float("nan") for k in ("mean_ann", "vol_ann", "sharpe", "maxdd")}
    mean_ann = float(r.mean() * 12.0)
    vol_ann = float(r.std(ddof=1) * np.sqrt(12.0))
    equity = (1.0 + r).cumprod()
    peak = equity.cummax().clip(lower=1.0)
    maxdd = float((equity / peak - 1.0).min())
    return {
        "mean_ann": mean_ann,
        "vol_ann": vol_ann,
        "sharpe": mean_ann / vol_ann if vol_ann > 0 else float("nan"),
        "maxdd": maxdd,
    }


class MomentumCrashTiming(Algo):
    """Factor-level momentum timing. Input is a monthly factor panel, not ETF prices."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = False

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # VIX is intentionally missing before 1990. Preserve that history so
        # the 1966 DM regression can train; only MOM/MKT/RV are mandatory.
        return panel.dropna(subset=["MOM", "MKT", "RV"]).copy()

    def __init__(self, mode: str = "risk_budget_15_dm", **kwargs):
        super().__init__()
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown SSRN 7681385 mode: {mode}")
        self.mode = mode
        self.params = dict(MODE_REGISTRY[mode])
        self.params.update(kwargs)

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        params = dict(MODE_REGISTRY[mode])
        params.update(kwargs)
        return cls(mode=mode, **{k: v for k, v in params.items() if k not in MODE_REGISTRY[mode]})

    def run_daily_direct(self, factor_panel: pd.DataFrame):
        required = {"MOM", "MKT", "RV"}
        if not required.issubset(factor_panel.columns):
            raise ValueError("SSRN 7681385 expects a monthly factor panel with MOM, MKT, RV, and optional VIX columns.")
        weights = strategy_weights(
            factor_panel,
            mode=self.mode,
            risk_target_annual=float(self.params.get("risk_target_annual", DEFAULT_RISK_TARGET_ANNUAL)),
            min_train=int(self.params.get("min_train", 36)),
        )
        mom = pd.to_numeric(factor_panel["MOM"], errors="coerce")
        x = (1.0 + mom).to_frame("MOM")
        b = weights.to_frame("MOM")
        return AlgoResult(x, b, initial_wealth=1.0)



def download_factor_panel(path: str) -> pd.DataFrame:
    """Download public French factor files and FRED VIX, then build monthly inputs."""
    from pandas_datareader import data as web

    start, end = "1963-07-01", "2026-05-01"
    mom_raw = web.DataReader("F-F_Momentum_Factor", "famafrench", start=start, end=end)[0]
    ff_monthly = web.DataReader("F-F_Research_Data_Factors", "famafrench", start=start, end=end)[0]
    ff_daily = web.DataReader("F-F_Research_Data_Factors_daily", "famafrench", start=start, end=end)[0]
    vix_daily = web.DataReader("VIXCLS", "fred", start="1990-01-01", end=end)["VIXCLS"]

    def as_month_period(index):
        if isinstance(index, pd.PeriodIndex):
            return index.asfreq("M")
        return pd.PeriodIndex(pd.to_datetime(index), freq="M")

    mom = pd.Series(
        pd.to_numeric(mom_raw.iloc[:, 0], errors="coerce").to_numpy(dtype=float) / 100.0,
        index=as_month_period(mom_raw.index),
        name="MOM",
    )
    mkt = pd.Series(
        (
            pd.to_numeric(ff_monthly["Mkt-RF"], errors="coerce")
            + pd.to_numeric(ff_monthly["RF"], errors="coerce")
        ).to_numpy(dtype=float)
        / 100.0,
        index=as_month_period(ff_monthly.index),
        name="MKT",
    )

    daily_index = (
        ff_daily.index.to_timestamp().tz_localize(None)
        if isinstance(ff_daily.index, pd.PeriodIndex)
        else pd.to_datetime(ff_daily.index).tz_localize(None)
    )
    daily_total_market = (
        pd.to_numeric(ff_daily["Mkt-RF"], errors="coerce").to_numpy(dtype=float)
        + pd.to_numeric(ff_daily["RF"], errors="coerce").to_numpy(dtype=float)
    ) / 100.0
    daily_market = pd.Series(daily_total_market, index=daily_index)
    rv = daily_market.pow(2).groupby(daily_market.index.to_period("M")).sum() * 12.0
    rv.name = "RV"

    vix_index = (
        vix_daily.index.to_timestamp().tz_localize(None)
        if isinstance(vix_daily.index, pd.PeriodIndex)
        else pd.to_datetime(vix_daily.index).tz_localize(None)
    )
    vix_series = pd.Series(
        pd.to_numeric(vix_daily, errors="coerce").to_numpy(dtype=float),
        index=vix_index,
    )
    vix = vix_series.groupby(vix_series.index.to_period("M")).last()
    vix.name = "VIX"

    panel = pd.concat([mom, mkt, rv, vix], axis=1).sort_index()
    panel = panel.loc[
        (panel.index >= pd.Period("1963-07", freq="M"))
        & (panel.index <= pd.Period("2026-04", freq="M"))
    ]
    panel.index = panel.index.to_timestamp(how="end").normalize()
    panel = panel.dropna(subset=["MOM", "MKT", "RV"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    panel.to_csv(path, index_label="Date")
    return panel


def load_factor_panel(path: str) -> pd.DataFrame:
    """Load the explicit monthly input panel required for a paper-window run."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}. Expected Date,MOM,MKT,RV,VIX columns. "
            "MOM/MKT are decimal monthly returns; RV is 12 x daily squared market returns."
        )
    frame = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    return frame


def main():
    """Run all principal modes on a user-supplied exact monthly factor panel."""
    supplied = os.path.join(ROOT, "data", "ssrn_7681385_monthly.csv")
    cache = os.path.join(os.path.dirname(__file__), "data", "ssrn_7681385_monthly.csv")
    panel = (
        load_factor_panel(supplied)
        if os.path.exists(supplied)
        else load_factor_panel(cache) if os.path.exists(cache) else download_factor_panel(cache)
    )
    start, end = pd.Timestamp(PAPER_START), pd.Timestamp(PAPER_END)
    modes = [
        "static_1x",
        "constant_0891",
        "constant_1p6",
        "vol_scale_cap1",
        "vol_scale_cap2",
        "dm_long_cap1",
        "dm_long_cap2",
        "dm_warning",
        "dm_half_warning",
        "dm1995_warning",
        "risk_budget_15",
        "risk_budget_15_dm",
        "risk_budget_15_dm_half",
        "risk_budget_15_dm1995",
    ]
    print("SSRN 7681385 — gross factor results (financing and implementation costs excluded)")
    for mode in modes:
        w = strategy_weights(panel, mode=mode)
        r = w.shift(1) * panel["MOM"]
        r = r.loc[(r.index >= start) & (r.index <= end)]
        stats = performance(r)
        print(
            f"{mode:24s} mean={stats['mean_ann']:.2%} vol={stats['vol_ann']:.2%} "
            f"Sharpe={stats['sharpe']:.3f} MaxDD={stats['maxdd']:.2%} "
            f"mean_weight={w.shift(1).loc[start:end].mean():.3f}"
        )


if __name__ == "__main__":
    main()
