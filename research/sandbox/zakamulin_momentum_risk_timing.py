#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026), SSRN 6910478 — momentum as volatility / risk timing.

SOURCE
  Valeriy Zakamulin (2026), "Does Momentum Time Risk Rather Than Returns?"
  Full-text extraction: docs/literature/zakamulin/zakamulin_2026_does_momentum_time_risk_rather_than_returns_ssrn6910478.pdf
  Audit: research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Daily U.S. market excess return and RF: Kenneth French daily factor library.

ALGORITHM INTUITION
  The paper argues that 12-month market momentum is more useful as a
  volatility-state signal than as a forecast of the sign of future returns.
  It compares buy-and-hold, long-short momentum, long-only momentum, and a
  direct inverse-forecast-variance exposure model.

WHEN IT WORKS
  When weak momentum and recent market shocks identify persistent high-risk
  states, allowing exposure to be reduced before volatility remains elevated.

WHEN IT DOESN'T
  Realized-volatility forecasts can be unstable, inverse-variance weights can
  be extreme, and the annual expanding-window model can adapt slowly to
  structural breaks. The paper's own results do not imply that momentum
  reliably forecasts negative future mean returns.

PAPER-UNIQUE ITEMS
  Monthly market excess return is compounded from daily French Mkt-RF.
  Monthly realized volatility is sqrt(sum of daily Mkt-RF squared returns).
  Momentum is the sum of the current and preceding 11 monthly excess returns.
  The log-GARCH-X OLS forecast uses log RV_t^2, log z_t^2, momentum, and r_t,
  with z_t=(r_t-mu_hat)/RV_t. The model is re-estimated annually with an
  expanding estimation window. Volatility exposure is scaled to target
  average in-sample exposure and clipped to [0, 1.5].

DRAWDOWN ANATOMY
  No local result is assumed. The strategy's measured drawdown must come from
  the OOS backtest, not the paper's Sharpe-ratio table.

WHERE TO FIND RESULTS
  Run this file directly in Spyder or with Python. It prints OOS CAGR,
  volatility, Sharpe, and max drawdown for all four paper strategies.

MAINTENANCE NOTE
  Weights are decision-date weights; AlgoResult applies the single execution
  lag. Missing daily observations invalidate that month's compounded return
  and realized volatility. The paper does not specify the numerical floor for
  z^2; this implementation uses 1e-8 and exposes it as a named constant.
  Target average exposure is set to 1.0 as the natural fully-invested
  calibration; keep this explicit as a replication assumption unless a
  different value is confirmed from the paper's tables. Do not edit algo.py
  or result.py.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

ROOT = Path(__file__).resolve().parents[2]
MKT_PATH = ROOT / "data" / "french_mkt_rf_daily.parquet"
RF_PATH = ROOT / "data" / "french_rf_daily.parquet"

TRAIN_START = "1927-01-01"
INITIAL_TRAIN_END = 1994
OOS_START = "1995-01-01"
OOS_END = "2025-12-31"
TARGET_AVERAGE_EXPOSURE = 1.0
MAX_EXPOSURE = 1.5
MIN_EXPOSURE = 0.0
Z2_FLOOR = 1e-8
ANNUALIZATION = 12

MODE_REGISTRY = {
    "zakamulin_6910478_buy_hold": "Buy-and-hold benchmark",
    "zakamulin_6910478_momentum_longshort": "Long-short momentum",
    "zakamulin_6910478_momentum_longonly": "Long-only momentum",
    "zakamulin_6910478_volatility_timing": "Log-GARCH-X volatility timing",
}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_mkt_rf_daily.parquet", "french_rf_daily.parquet"],
    "csv": [],
}


def _complete_monthly_compound(daily: pd.Series) -> pd.Series:
    """Compound daily simple returns; incomplete months remain NaN."""
    r = daily.astype(float).sort_index()
    periods = r.index.to_period("M")
    complete = r.notna().groupby(periods, sort=True).all()
    monthly = (1.0 + r).groupby(periods, sort=True).prod(min_count=1) - 1.0
    monthly = monthly.where(complete)
    last_days = r.groupby(periods, sort=True).tail(1).index
    monthly.index = last_days
    monthly.index.name = r.index.name
    return monthly


def build_monthly_market_inputs(
    daily_market_excess: pd.Series,
) -> tuple[pd.Series, pd.Series]:
    """Return monthly compounded Mkt-RF and monthly realized volatility.

    RV_t is the square root of the sum of squared daily market excess returns
    in calendar month t. A month with any missing daily observation is
    invalidated rather than partially compounded.
    """
    r = daily_market_excess.astype(float).sort_index()
    periods = r.index.to_period("M")
    complete = r.notna().groupby(periods, sort=True).all()
    monthly_excess = (1.0 + r).groupby(periods, sort=True).prod(min_count=1) - 1.0
    realized_vol = np.sqrt(r.pow(2).groupby(periods, sort=True).sum(min_count=1))
    monthly_excess = monthly_excess.where(complete)
    realized_vol = realized_vol.where(complete)
    last_days = r.groupby(periods, sort=True).tail(1).index
    monthly_excess.index = last_days
    realized_vol.index = last_days
    monthly_excess.index.name = r.index.name
    realized_vol.index.name = r.index.name
    return monthly_excess, realized_vol


def build_predictors(
    monthly_excess: pd.Series,
    realized_vol: pd.Series,
    mu_hat: float,
    z2_floor: float = Z2_FLOOR,
) -> pd.DataFrame:
    """Build t-dated predictors available at the close of month t."""
    r = monthly_excess.astype(float).sort_index()
    rv = realized_vol.reindex(r.index).astype(float)
    rv2 = rv.pow(2)
    z = (r - float(mu_hat)) / rv.replace(0.0, np.nan)
    momentum = r.rolling(12, min_periods=12).sum()
    return pd.DataFrame(
        {
            "log_rv2": np.log(rv2.where(rv2 > 0.0)),
            "log_z2": np.log(z.pow(2).clip(lower=z2_floor)),
            "momentum_12m": momentum,
            "market_excess": r,
        },
        index=r.index,
    )


def _ols_fit_with_training_scale(
    predictors: pd.DataFrame,
    log_rv2: pd.Series,
    cutoff: pd.Timestamp,
    train_start: str | pd.Timestamp = TRAIN_START,
    target_average_exposure: float = TARGET_AVERAGE_EXPOSURE,
) -> tuple[np.ndarray, float, int]:
    """Fit OLS for y_(t+1) and calibrate inverse-variance scale in-sample."""
    if not np.isfinite(target_average_exposure) or target_average_exposure <= 0.0:
        raise ValueError("target_average_exposure must be finite and positive.")
    y_next = log_rv2.shift(-1).reindex(predictors.index)
    train_mask = (predictors.index < cutoff) & (predictors.index >= pd.Timestamp(train_start))
    train_mask &= predictors.notna().all(axis=1) & y_next.notna()
    x_train = predictors.loc[train_mask].to_numpy(dtype=float)
    y_train = y_next.loc[train_mask].to_numpy(dtype=float)
    if len(y_train) <= predictors.shape[1] + 5:
        raise ValueError(f"Insufficient log-GARCH-X training rows at {cutoff.date()}: {len(y_train)}")
    design = np.column_stack([np.ones(len(x_train)), x_train])
    beta, _, rank, _ = np.linalg.lstsq(design, y_train, rcond=None)
    if rank != design.shape[1]:
        raise ValueError(f"Rank-deficient log-GARCH-X design at {cutoff.date()}: rank={rank}")

    fitted_log_variance = design @ beta
    log_raw_weights = -fitted_log_variance
    max_log_weight = float(np.max(log_raw_weights))
    log_mean_raw_weight = max_log_weight + np.log(np.mean(np.exp(log_raw_weights - max_log_weight)))
    log_scale = np.log(float(target_average_exposure)) - log_mean_raw_weight
    return beta, float(log_scale), len(y_train)


def build_decision_weights(
    monthly_excess: pd.Series,
    realized_vol: pd.Series,
    mode: str,
    train_start: str = TRAIN_START,
    initial_train_end: int = INITIAL_TRAIN_END,
    target_average_exposure: float = TARGET_AVERAGE_EXPOSURE,
    max_exposure: float = MAX_EXPOSURE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build annual expanding-window decision weights and forecast diagnostics.

    Each December cutoff estimates the model through that December. The
    resulting parameters and scale are held for decision dates from that
    December through the following November. The next December is assigned
    by the newly re-estimated model.
    """
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    r = monthly_excess.astype(float).sort_index()
    rv = realized_vol.astype(float).sort_index()
    if not r.index.equals(rv.index):
        raise ValueError("Monthly market excess and realized-volatility indexes must match.")
    log_rv2 = np.log(rv.pow(2).where(rv > 0.0))
    weights = pd.DataFrame(np.nan, index=r.index, columns=["MARKET", "CASH"])
    diagnostics = pd.DataFrame(
        index=r.index,
        columns=["momentum_12m", "forecast_log_rv2", "market_excess", "model_train_end", "training_n"],
    )
    periods = r.index.to_period("M")
    years = sorted(set(periods.year))
    cutoffs = []
    for year in years:
        if year < initial_train_end:
            continue
        candidates = r.index[periods.year == year]
        if len(candidates):
            cutoffs.append(candidates[-1])
    cutoffs = [d for d in cutoffs if d.year <= pd.Timestamp(OOS_END).year - 1]
    if not cutoffs or cutoffs[0].year != initial_train_end:
        raise ValueError(f"Could not locate the initial December {initial_train_end} training cutoff.")

    for pos, cutoff in enumerate(cutoffs):
        mu_hat = float(r.loc[pd.Timestamp(train_start) : cutoff].mean())
        predictors = build_predictors(r, rv, mu_hat)
        if mode == "zakamulin_6910478_volatility_timing":
            beta, log_scale, training_n = _ols_fit_with_training_scale(
                predictors, log_rv2, cutoff, train_start, target_average_exposure
            )
        else:
            beta, log_scale, training_n = None, None, 0
        next_cutoff = cutoffs[pos + 1] if pos + 1 < len(cutoffs) else None
        decision_mask = r.index >= cutoff
        if next_cutoff is not None:
            decision_mask &= r.index < next_cutoff
        else:
            decision_mask &= r.index <= pd.Timestamp(OOS_END)
        if mode == "zakamulin_6910478_volatility_timing":
            signal_available = predictors.notna().all(axis=1)
        elif mode == "zakamulin_6910478_buy_hold":
            signal_available = r.notna()
        else:
            signal_available = predictors["momentum_12m"].notna()
        decision_mask &= signal_available
        decision_dates = r.index[decision_mask]
        if len(decision_dates) == 0:
            continue
        if beta is not None:
            x_oos = predictors.loc[decision_dates].to_numpy(dtype=float)
            forecast = np.column_stack([np.ones(len(x_oos)), x_oos]) @ beta
            raw_scaled = np.exp(np.clip(log_scale - forecast, -700.0, 700.0))
        else:
            forecast = np.full(len(decision_dates), np.nan, dtype=float)
            raw_scaled = np.full(len(decision_dates), np.nan, dtype=float)
        if mode == "zakamulin_6910478_buy_hold":
            market_weight = np.ones(len(decision_dates), dtype=float)
        elif mode == "zakamulin_6910478_momentum_longshort":
            momentum = predictors.loc[decision_dates, "momentum_12m"].to_numpy(dtype=float)
            market_weight = np.sign(momentum)
        elif mode == "zakamulin_6910478_momentum_longonly":
            momentum = predictors.loc[decision_dates, "momentum_12m"].to_numpy(dtype=float)
            market_weight = (momentum > 0.0).astype(float)
        else:
            market_weight = np.clip(raw_scaled, MIN_EXPOSURE, max_exposure)
        weights.loc[decision_dates, "MARKET"] = market_weight
        weights.loc[decision_dates, "CASH"] = 1.0 - market_weight
        diagnostics.loc[decision_dates, "momentum_12m"] = predictors.loc[decision_dates, "momentum_12m"]
        diagnostics.loc[decision_dates, "forecast_log_rv2"] = forecast
        diagnostics.loc[decision_dates, "market_excess"] = predictors.loc[decision_dates, "market_excess"]
        if beta is not None:
            diagnostics.loc[decision_dates, "model_train_end"] = cutoff
            diagnostics.loc[decision_dates, "training_n"] = training_n

    return weights, diagnostics


class ZakamulinMomentumRiskTiming(Algo):
    """Research-sandbox implementation of SSRN 6910478 trading strategies."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "zakamulin_6910478_volatility_timing", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_monthly_inputs() -> tuple[pd.Series, pd.Series, pd.Series]:
        for name in ("french_mkt_rf_daily.parquet", "french_rf_daily.parquet"):
            ensure_cache(name)
        market_daily = pd.read_parquet(MKT_PATH)["Mkt-RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        rf_daily = pd.read_parquet(RF_PATH)["RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        market_excess, realized_vol = build_monthly_market_inputs(market_daily)
        rf = _complete_monthly_compound(rf_daily)
        common = market_excess.index.intersection(realized_vol.index).intersection(rf.index)
        market_excess = market_excess.loc[common]
        realized_vol = realized_vol.loc[common]
        rf = rf.loc[common]
        keep = (common >= pd.Timestamp(TRAIN_START)) & (common <= pd.Timestamp(OOS_END))
        return market_excess.loc[keep], realized_vol.loc[keep], rf.loc[keep]

    def run_daily_direct(self, prices_daily=None):
        """Base-runner hook; monthly decisions use the repository's one lag."""
        market_excess, realized_vol, rf = self.load_monthly_inputs()
        weights, diagnostics = build_decision_weights(
            market_excess, realized_vol, self.mode
        )
        # Mkt-RF is the paper's monthly excess return; adding monthly RF
        # creates the total market return for AlgoResult accounting.
        market_total = market_excess.add(rf)
        relatives = pd.DataFrame(
            {"MARKET": 1.0 + market_total, "CASH": 1.0 + rf},
            index=market_excess.index,
        )
        result = AlgoResult(relatives, weights)
        result.mode = self.mode
        result.volatility_timing_diagnostics = diagnostics
        return result


def main():
    """Spyder-friendly entry point; no CLI arguments or prompts."""
    from taa_common.metrics import monthly_stats_v2

    print("Zakamulin SSRN 6910478 — OOS Jan 1995-Dec 2025; annual expanding log-GARCH-X.")
    for mode, label in MODE_REGISTRY.items():
        algo = ZakamulinMomentumRiskTiming(mode=mode)
        result = algo.run(pd.DataFrame(), log_progress=False)
        # Include the prior-month decision row as an anchor so Jan-1995's
        # return is included by monthly_stats_v2's pct_change calculation.
        anchor_month = pd.Timestamp(OOS_START).to_period("M") - 1
        equity = result.equity.loc[result.equity.index.to_period("M") >= anchor_month]
        stats = monthly_stats_v2(equity)
        oos_start = equity.index[1] if len(equity) > 1 else equity.index[0]
        market_excess, _, _ = algo.load_monthly_inputs()
        oos_market_excess = market_excess.loc[OOS_START:OOS_END]
        held_market_weight = result.B["MARKET"].shift(1).reindex(oos_market_excess.index)
        excess_returns = held_market_weight * oos_market_excess
        mean_excess = float(excess_returns.mean() * ANNUALIZATION)
        vol_excess = float(excess_returns.std(ddof=1) * np.sqrt(ANNUALIZATION))
        sharpe_excess = mean_excess / vol_excess if vol_excess > 0.0 else np.nan
        print(
            f"  DEBUG rel_mean={total_return_relatives.mean():.6f} "
            f"simple_mean={total_returns.mean():.6f} rf_mean={rf_oos.mean():.6f} "
            f"excess_mean={excess_returns.mean():.6f}"
        )
        print(
            f"{label:34s} OOS {oos_start.date()} -> {stats['End']} "
            f"CAGR={stats['CAGR']:.2%} MeanExcess={mean_excess:.2%} "
            f"VolExcess={vol_excess:.2%} SharpeExcess={sharpe_excess:.3f} "
            f"MaxDD={stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
