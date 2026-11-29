#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026), SSRN 7318318 — common-signal time-series momentum.

SOURCE
  Valeriy Zakamulin (2026), "Rethinking Time-Series Momentum in Equity
  Portfolios: Common Signals, Long-Only Positioning, and No Need for
  Volatility Timing", SSRN 7318318. Full PDF:
  docs/literature/zakamulin/zakamulin_ssrn_7318318.pdf
  Full-text audit: research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Data: Kenneth French daily 30 value-weighted industry returns, daily Mkt-RF,
  and daily RF. The paper uses ten characteristic-portfolio datasets (four
  univariate and six bivariate); the 30-industry universe is not one of them.
  This file is a single-universe extension, not the paper's ten-dataset run.

ALGORITHM INTUITION
  Compare own-portfolio momentum with a common market-momentum signal.
  Signals use the arithmetic average of current and prior 11 monthly excess
  returns. Convert each signal to long-short (+1/-1) or long-only (+1/0)
  exposure. Optional volatility scaling multiplies the signal by a common
  10% annualized target divided by an EWMA annualized volatility estimate.
  Inactive long-only capital remains in the risk-free asset; it is not
  redistributed among active industries.

WHEN IT WORKS
  Common market momentum can synchronize exposure across portfolios and
  reduce idiosyncratic signal noise. Long-only positioning can avoid the
  short-side drag in equity portfolios. EWMA volatility scaling may help
  weaker long-short variants.

WHEN IT DOESN'T
  Trend signals can whipsaw; long-only positioning remains exposed to broad
  equity bear markets. Volatility scaling can add estimation noise and
  leverage, and the paper finds little incremental benefit for the strongest
  Market-Momentum Long-Only specification.

PAPER-UNIQUE ITEMS
  - Own and Market Momentum are arithmetic averages of current plus prior
    eleven monthly excess returns.
  - Signals decided at month t apply to month t+1.
  - Long-short exposure is +1 if signal > 0 and -1 otherwise.
  - Long-only exposure is +1 if signal > 0 and 0 otherwise; inactive capital
    remains risk-free and is not redistributed.
  - EWMA variance uses delta=60/61, daily observations through month-end,
    and annualization factor 261.
  - Volatility multiplier is 10% / estimated annualized volatility. The
    baseline has no leverage cap.
  - This file tests the 30-industry dataset only; it does not claim to
    reproduce the paper's average across 18 characteristic-portfolio datasets.

DRAWDOWN ANATOMY
  No local result is assumed. Compare the eight signal/position/volatility
  variants with the passive equal-weight 30-industry benchmark. Volatility
  scaling may reduce realized volatility but can increase leverage and costs.

WHERE TO FIND RESULTS
  Run main() directly in Spyder. It prints OOS CAGR, annualized mean excess
  return, annualized excess volatility, excess Sharpe, and max drawdown.

MAINTENANCE NOTE
  Daily EWMA uses a 10-year finite history, renormalized over valid daily
  observations; this truncation is numerically negligible for delta=60/61.
  The paper's baseline has no leverage cap, so do not silently clip the
  volatility multiplier. Weights are decision-date weights and AlgoResult
  applies the single execution lag. Keep this file in research/sandbox until
  the complete ten-dataset comparison and transaction-cost sensitivity are
  implemented. Do not edit algo.py or result.py.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

INDUSTRY_PATH = ROOT / "data" / "french_30_industry_vw_daily.parquet"
MARKET_PATH = ROOT / "data" / "french_mkt_rf_daily.parquet"
RF_PATH = ROOT / "data" / "french_rf_daily.parquet"

OOS_START = "1990-01-01"
OOS_END = "2025-12-31"
EWMA_DELTA = 60.0 / 61.0
EWMA_ANNUALIZATION = 261.0
EWMA_MAX_DAYS = 2520
EWMA_MIN_OBSERVATIONS = 60
TARGET_ANNUAL_VOL = 0.10

MODE_REGISTRY = {
    "zakamulin_7318318_own_longshort": {"signal": "own", "long_only": False, "vol_scaled": False},
    "zakamulin_7318318_market_longshort": {"signal": "market", "long_only": False, "vol_scaled": False},
    "zakamulin_7318318_own_longonly": {"signal": "own", "long_only": True, "vol_scaled": False},
    "zakamulin_7318318_market_longonly": {"signal": "market", "long_only": True, "vol_scaled": False},
    "zakamulin_7318318_own_longshort_vol": {"signal": "own", "long_only": False, "vol_scaled": True},
    "zakamulin_7318318_market_longshort_vol": {"signal": "market", "long_only": False, "vol_scaled": True},
    "zakamulin_7318318_own_longonly_vol": {"signal": "own", "long_only": True, "vol_scaled": True},
    "zakamulin_7318318_market_longonly_vol": {"signal": "market", "long_only": True, "vol_scaled": True},
}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "french_30_industry_vw_daily.parquet",
        "french_mkt_rf_daily.parquet",
        "french_rf_daily.parquet",
    ],
    "csv": [],
}

_MONTHLY_INPUT_CACHE = None


def monthly_compound_daily(daily_returns: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Compound complete daily-return months and label by actual last trading day."""
    is_series = isinstance(daily_returns, pd.Series)
    frame = daily_returns.to_frame() if is_series else daily_returns.copy()
    frame = frame.sort_index().astype(float)
    periods = frame.index.to_period("M")
    complete = frame.notna().groupby(periods, sort=True).all()
    monthly = (1.0 + frame).groupby(periods, sort=True).prod(min_count=1) - 1.0
    monthly = monthly.where(complete)
    last_days = frame.groupby(periods, sort=True).tail(1).index
    monthly.index = last_days
    monthly.index.name = frame.index.name
    if is_series:
        out = monthly.iloc[:, 0]
        out.name = daily_returns.name
        return out
    return monthly


def ewma_annualized_volatility(
    daily_returns: pd.DataFrame,
    decision_dates: pd.DatetimeIndex,
    delta: float = EWMA_DELTA,
    annualization: float = EWMA_ANNUALIZATION,
    max_history_days: int = EWMA_MAX_DAYS,
    min_observations: int = EWMA_MIN_OBSERVATIONS,
) -> pd.DataFrame:
    """Paper-style EWMA annualized daily volatility through each decision date."""
    if not 0.0 < delta < 1.0:
        raise ValueError("delta must be between zero and one.")
    frame = daily_returns.sort_index().astype(float)
    out = pd.DataFrame(np.nan, index=decision_dates, columns=frame.columns)
    for date in decision_dates:
        history = frame.loc[:date].tail(max_history_days)
        if history.empty:
            continue
        values = history.to_numpy(dtype=float)[::-1]
        weights = (1.0 - delta) * np.power(delta, np.arange(len(values), dtype=float))
        valid = np.isfinite(values)
        weighted_valid = valid * weights[:, None]
        denominator = weighted_valid.sum(axis=0)
        counts = valid.sum(axis=0)
        numerator = np.where(valid, values, 0.0) * weights[:, None]
        mean = np.divide(
            numerator.sum(axis=0),
            denominator,
            out=np.full(values.shape[1], np.nan, dtype=float),
            where=denominator > 0.0,
        )
        squared = np.where(valid, np.square(values - mean[None, :]), 0.0)
        variance = np.divide(
            (squared * weights[:, None]).sum(axis=0),
            denominator,
            out=np.full(values.shape[1], np.nan, dtype=float),
            where=denominator > 0.0,
        )
        volatility = np.sqrt(annualization * variance)
        volatility[counts < min_observations] = np.nan
        out.loc[date] = volatility
    return out


def build_decision_weights(
    industry_excess: pd.DataFrame,
    market_excess: pd.Series,
    ewma_volatility: pd.DataFrame,
    mode: str,
    target_annual_vol: float = TARGET_ANNUAL_VOL,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build monthly decision-date weights for one of the eight paper variants."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    if not industry_excess.index.equals(market_excess.index):
        raise ValueError("Industry and market monthly excess indexes must match.")
    if not industry_excess.index.equals(ewma_volatility.index):
        raise ValueError("Industry returns and EWMA volatility indexes must match.")
    assets = list(industry_excess.columns)
    n_assets = len(assets)
    if n_assets == 0:
        raise ValueError("Industry universe is empty.")

    own_momentum = industry_excess.rolling(12, min_periods=12).mean()
    market_momentum = market_excess.rolling(12, min_periods=12).mean()
    config = MODE_REGISTRY[mode]
    if config["signal"] == "own":
        momentum = own_momentum
    else:
        common = pd.DataFrame(
            np.repeat(market_momentum.to_numpy()[:, None], n_assets, axis=1),
            index=industry_excess.index,
            columns=assets,
        )

        momentum = common

    signal_valid = momentum.notna().all(axis=1) & industry_excess.notna().all(axis=1)
    positive = momentum > 0.0
    if config["long_only"]:
        base = positive.astype(float)
    else:
        base = pd.DataFrame(
            np.where(positive, 1.0, -1.0),
            index=momentum.index,
            columns=assets,
        )
    base = base.where(signal_valid, axis=0)

    if config["vol_scaled"]:
        if not np.isfinite(target_annual_vol) or target_annual_vol <= 0.0:
            raise ValueError("target_annual_vol must be finite and positive.")
        multiplier = target_annual_vol / ewma_volatility.replace(0.0, np.nan)
        scaled = base * multiplier
        # An inactive long-only sleeve remains at zero even if its volatility
        # estimate is missing; active sleeves require a valid EWMA estimate.
        if config["long_only"]:
            scaled = scaled.where(base.ne(0.0), 0.0)
        exposures = scaled
    else:
        exposures = base

    weights = pd.DataFrame(np.nan, index=industry_excess.index, columns=assets + ["CASH"])
    valid_rows = exposures.notna().all(axis=1)
    for date in industry_excess.index[valid_rows]:
        row = exposures.loc[date].to_numpy(dtype=float) / n_assets
        weights.loc[date, assets] = row
        weights.loc[date, "CASH"] = 1.0 - row.sum()

    diagnostics = pd.DataFrame(
        {
            "market_momentum": market_momentum,
            "mean_own_momentum": own_momentum.mean(axis=1),
            "mean_ewma_volatility": ewma_volatility.mean(axis=1),
            "mean_multiplier": (target_annual_vol / ewma_volatility).mean(axis=1),
        },
        index=industry_excess.index,
    )
    return weights, diagnostics


class ZakamulinCommonSignalTSMOM(Algo):
    """Research-sandbox implementation of SSRN 7318318 variants."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "zakamulin_7318318_market_longonly", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_monthly_inputs():
        global _MONTHLY_INPUT_CACHE
        if _MONTHLY_INPUT_CACHE is not None:
            return tuple(frame.copy() for frame in _MONTHLY_INPUT_CACHE)
        for name in (
            "french_30_industry_vw_daily.parquet",
            "french_mkt_rf_daily.parquet",
            "french_rf_daily.parquet",
        ):
            ensure_cache(name)
        daily_industries = pd.read_parquet(INDUSTRY_PATH).replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        daily_market = pd.read_parquet(MARKET_PATH)["Mkt-RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        daily_rf = pd.read_parquet(RF_PATH)["RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0

        industry_total = monthly_compound_daily(daily_industries)
        market_excess = monthly_compound_daily(daily_market)
        rf = monthly_compound_daily(daily_rf)
        common = industry_total.index.intersection(market_excess.index).intersection(rf.index)
        industry_total = industry_total.loc[common]
        market_excess = market_excess.loc[common]
        rf = rf.loc[common]
        industry_excess = industry_total.sub(rf, axis=0)
        daily_industry_excess = daily_industries.sub(
            daily_rf.reindex(daily_industries.index), axis=0
        )
        volatility = ewma_annualized_volatility(daily_industry_excess, common)
        keep = (common >= pd.Timestamp("1927-01-01")) & (common <= pd.Timestamp(OOS_END))
        _MONTHLY_INPUT_CACHE = (
            industry_total.loc[keep],
            industry_excess.loc[keep],
            market_excess.loc[keep],
            rf.loc[keep],
            volatility.loc[keep],
        )
        return tuple(frame.copy() for frame in _MONTHLY_INPUT_CACHE)

    def run_daily_direct(self, prices_daily=None):
        industry_total, industry_excess, market_excess, rf, volatility = self.load_monthly_inputs()
        weights, diagnostics = build_decision_weights(
            industry_excess, market_excess, volatility, self.mode
        )
        relatives = 1.0 + industry_total
        relatives["CASH"] = 1.0 + rf
        relatives = relatives.reindex(columns=weights.columns)
        result = AlgoResult(relatives, weights)
        result.mode = self.mode
        result.tsmom_diagnostics = diagnostics
        return result


def main():
    """Spyder-friendly entry point; hard-coded sample and no CLI prompts."""
    from taa_common.metrics import monthly_stats_v2

    industry_total, industry_excess, market_excess, rf, volatility = (
        ZakamulinCommonSignalTSMOM.load_monthly_inputs()
    )
    benchmark_returns = industry_total.mean(axis=1)
    for mode in MODE_REGISTRY:
        algo = ZakamulinCommonSignalTSMOM(mode=mode)
        result = algo.run(pd.DataFrame(), log_progress=False)
        anchor_month = pd.Timestamp(OOS_START).to_period("M") - 1
        equity = result.equity.loc[result.equity.index.to_period("M") >= anchor_month]
        stats = monthly_stats_v2(equity)
        held = result.B.drop(columns="CASH").shift(1)
        oos_excess = (held.mul(industry_excess)).sum(axis=1).loc[OOS_START:OOS_END]
        annualized_mean = float(oos_excess.mean() * 12.0)
        annualized_vol = float(oos_excess.std(ddof=1) * np.sqrt(12.0))
        sharpe = annualized_mean / annualized_vol if annualized_vol > 0 else np.nan
        anchor_month = pd.Timestamp(OOS_START).to_period("M") - 1
        benchmark_window = benchmark_returns.loc[
            benchmark_returns.index.to_period("M") >= anchor_month
        ].copy()
        benchmark_window.iloc[0] = 0.0
        bench_equity = (1.0 + benchmark_window).cumprod()
        bench_excess = industry_excess.mean(axis=1).loc[OOS_START:OOS_END]
        bench_mean = float(bench_excess.mean() * 12.0)
        bench_vol = float(bench_excess.std(ddof=1) * np.sqrt(12.0))
        bench_sharpe = bench_mean / bench_vol if bench_vol > 0 else np.nan
        print(
            f"{mode:50s} OOS {OOS_START[:7]} -> {OOS_END[:7]} "
            f"CAGR={stats['CAGR']:.2%} MeanExcess={annualized_mean:.2%} "
            f"VolExcess={annualized_vol:.2%} SharpeExcess={sharpe:.3f} "
            f"MaxDD={stats['MaxDD']:.2%}"
        )
        print(
            f"  Passive EW industries: CAGR={monthly_stats_v2(bench_equity)['CAGR']:.2%} "
            f"MeanExcess={bench_mean:.2%} VolExcess={bench_vol:.2%} "
            f"SharpeExcess={bench_sharpe:.3f}"
        )


if __name__ == "__main__":
    main()
