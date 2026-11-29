#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026), SSRN 7318318 — ten-dataset paper replication.

SOURCE
  Valeriy Zakamulin (2026), "Rethinking Time-Series Momentum in Equity
  Portfolios: Common Signals, Long-Only Positioning, and No Need for
  Volatility Timing", SSRN 7318318.
  Full PDF: docs/literature/zakamulin/zakamulin_ssrn_7318318.pdf.
  Full-text audit: research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Daily value-weighted U.S. portfolio data and daily Mkt-RF/RF: Kenneth French
  Data Library. Ten datasets: four univariate 10-decile sorts (Size, B/M, OP,
  Investment) and six bivariate 25-portfolio 5x5 sorts.

ALGORITHM INTUITION
  Compare buy-and-hold with own-portfolio and common market 12-month momentum.
  Each momentum signal is an arithmetic average of current plus prior eleven
  monthly excess returns. Signals form long-short (+1/-1) or long-only (+1/0)
  positions. Optional volatility timing scales each sleeve by 10% divided by
  its EWMA annualized daily excess volatility. Long-only inactive capital
  remains in the risk-free asset; the baseline has no leverage cap.

WHEN IT WORKS
  A common market signal can synchronize portfolio exposure and reduce
  idiosyncratic signal noise. Long-only market momentum can avoid the drag from
  short positions, while EWMA scaling can help weaker long-short variants.

WHEN IT DOESN'T
  Trend signals whipsaw; long-only portfolios remain exposed to broad equity
  bear markets. Volatility timing can add estimation noise and leverage, and
  the paper finds little incremental benefit for its strongest market-momentum
  long-only specification.

PAPER-UNIQUE ITEMS
  - Ten datasets: 4 univariate decile sorts (10 portfolios each) and 6
    bivariate 5x5 sorts (25 portfolios each).
  - Main evaluation sample: January 1990-December 2025. Full-sample robustness:
    July 1963-December 2025.
  - Own and Market Momentum are arithmetic averages of current plus prior
    eleven monthly excess returns; signals at t apply to t+1.
  - Five base strategies: buy-and-hold, own-momentum long-short, own-momentum
    long-only, market-momentum long-short, and market-momentum long-only.
    Each is reported with and without volatility scaling (ten variants).
  - Daily EWMA variance uses delta=60/61, daily excess returns through month-end,
    and annualization factor 261. The multiplier is 10% / estimated annualized
    volatility; no leverage cap is imposed.
  - Daily portfolio excess returns are portfolio total return minus daily RF.
    Monthly portfolio excess returns are compounded monthly portfolio total
    return minus compounded monthly RF. Dataset returns are equal-weighted
    across their constituent portfolios.

DRAWDOWN ANATOMY
  CAGR and maximum drawdown are additional diagnostics; the paper's primary
  comparisons include annualized mean excess return, volatility, Sharpe, and
  six-factor alpha. The
  result report preserves per-dataset statistics and the arithmetic average
  across the ten datasets, rather than pooling all portfolios into one series.

WHERE TO FIND RESULTS
  Run this file directly in Spyder. It prints per-dataset results and ten-dataset
  average results for both the main OOS and full-sample windows, and writes a
  CSV under research/sandbox/results/.

MAINTENANCE NOTE
  EWMA uses a 10-year finite history, renormalized over valid daily observations;
  this truncation is numerically negligible for delta=60/61. The French Data
  Library changed from CRSP FIZ to CIZ returns beginning with its January 2025
  release; record the exact data vintage when comparing with the paper.
  Weights are decision-date weights and AlgoResult applies the single execution
  lag. Keep this in research/sandbox until paper-table parity, FF6 alpha, and
  transaction-cost sensitivity are reviewed. Do not edit algo.py or result.py.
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
from research.sandbox.zakamulin_common_signal_tsmom import (
    ewma_annualized_volatility,
    monthly_compound_daily,
)

DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "research" / "sandbox" / "results"

MAIN_START = "1990-01-01"
FULL_SAMPLE_START = "1963-07-01"
SAMPLE_END = "2025-12-31"
EWMA_DELTA = 60.0 / 61.0
EWMA_ANNUALIZATION = 261.0
EWMA_MAX_DAYS = 2520
EWMA_MIN_OBSERVATIONS = 60
TARGET_ANNUAL_VOL = 0.10
ANNUALIZATION = 12.0

DATASET_SPECS = {
    "size": {
        "label": "Size deciles",
        "file": "french_tsmom_size_vw_daily.parquet",
        "n_portfolios": 10,
    },
    "book_to_market": {
        "label": "Book-to-market deciles",
        "file": "french_tsmom_beme_vw_daily.parquet",
        "n_portfolios": 10,
    },
    "operating_profitability": {
        "label": "Operating-profitability deciles",
        "file": "french_tsmom_op_vw_daily.parquet",
        "n_portfolios": 10,
    },
    "investment": {
        "label": "Investment deciles",
        "file": "french_tsmom_inv_vw_daily.parquet",
        "n_portfolios": 10,
    },
    "size_book_to_market": {
        "label": "Size x book-to-market",
        "file": "french_tsmom_size_beme_vw_daily.parquet",
        "n_portfolios": 25,
    },
    "size_operating_profitability": {
        "label": "Size x operating profitability",
        "file": "french_tsmom_size_op_vw_daily.parquet",
        "n_portfolios": 25,
    },
    "size_investment": {
        "label": "Size x investment",
        "file": "french_tsmom_size_inv_vw_daily.parquet",
        "n_portfolios": 25,
    },
    "book_to_market_operating_profitability": {
        "label": "Book-to-market x operating profitability",
        "file": "french_tsmom_beme_op_vw_daily.parquet",
        "n_portfolios": 25,
    },
    "book_to_market_investment": {
        "label": "Book-to-market x investment",
        "file": "french_tsmom_beme_inv_vw_daily.parquet",
        "n_portfolios": 25,
    },
    "operating_profitability_investment": {
        "label": "Operating profitability x investment",
        "file": "french_tsmom_op_inv_vw_daily.parquet",
        "n_portfolios": 25,
    },
}

MODE_REGISTRY = {
    "buy_hold": {"label": "Buy-and-hold", "signal": "buy_hold", "position": "long", "vol_scaled": False},
    "buy_hold_vol": {"label": "Buy-and-hold + vol timing", "signal": "buy_hold", "position": "long", "vol_scaled": True},
    "own_longshort": {"label": "Own momentum long-short", "signal": "own", "position": "longshort", "vol_scaled": False},
    "own_longshort_vol": {"label": "Own momentum long-short + vol timing", "signal": "own", "position": "longshort", "vol_scaled": True},
    "own_longonly": {"label": "Own momentum long-only", "signal": "own", "position": "longonly", "vol_scaled": False},
    "own_longonly_vol": {"label": "Own momentum long-only + vol timing", "signal": "own", "position": "longonly", "vol_scaled": True},
    "market_longshort": {"label": "Market momentum long-short", "signal": "market", "position": "longshort", "vol_scaled": False},
    "market_longshort_vol": {"label": "Market momentum long-short + vol timing", "signal": "market", "position": "longshort", "vol_scaled": True},
    "market_longonly": {"label": "Market momentum long-only", "signal": "market", "position": "longonly", "vol_scaled": False},
    "market_longonly_vol": {"label": "Market momentum long-only + vol timing", "signal": "market", "position": "longonly", "vol_scaled": True},
}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        spec["file"] for spec in DATASET_SPECS.values()
    ] + [
        "french_mkt_rf_daily.parquet",
        "french_rf_daily.parquet",
        "french_ff5_monthly.parquet",
        "french_mom_monthly.parquet",
    ],
    "csv": [],
}

_DATASET_INPUT_CACHE: dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.DataFrame]] = {}
_FF6_FACTOR_CACHE: pd.DataFrame | None = None


def build_monthly_dataset_inputs(
    daily_total_returns: pd.DataFrame,
    daily_market_excess: pd.Series,
    daily_rf: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.DataFrame]:
    """Build monthly returns and daily-excess EWMA inputs for one French dataset."""
    daily_total = daily_total_returns.astype(float).sort_index()
    daily_market = daily_market_excess.astype(float).sort_index()
    rf_daily = daily_rf.astype(float).sort_index()
    daily_excess = daily_total.sub(rf_daily.reindex(daily_total.index), axis=0)

    industry_total = monthly_compound_daily(daily_total)
    rf = monthly_compound_daily(rf_daily)
    # Mkt-RF is a daily excess-return series. Reconstruct the daily total
    # market return before compounding, then subtract compounded monthly RF;
    # compounding Mkt-RF directly is not equivalent to a monthly excess return.
    daily_market_total = daily_market.add(rf_daily.reindex(daily_market.index), fill_value=np.nan)
    market_total = monthly_compound_daily(daily_market_total)
    common = (
        industry_total.index
        .intersection(market_total.index)
        .intersection(rf.index)
    )
    market_excess = market_total.sub(rf, axis=0)
    industry_total = industry_total.loc[common]
    market_excess = market_excess.loc[common]
    rf = rf.loc[common]
    industry_excess = industry_total.sub(rf, axis=0)
    volatility = ewma_annualized_volatility(
        daily_excess,
        pd.DatetimeIndex(common),
        delta=EWMA_DELTA,
        annualization=EWMA_ANNUALIZATION,
        max_history_days=EWMA_MAX_DAYS,
        min_observations=EWMA_MIN_OBSERVATIONS,
    )
    keep = (common >= pd.Timestamp(FULL_SAMPLE_START)) & (common <= pd.Timestamp(SAMPLE_END))
    return (
        industry_total.loc[keep],
        industry_excess.loc[keep],
        market_excess.loc[keep],
        rf.loc[keep],
        volatility.loc[keep],
    )


def load_dataset_inputs(
    dataset_key: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.DataFrame]:
    """Load one of the ten French datasets, caching parsed monthly inputs."""
    if dataset_key not in DATASET_SPECS:
        raise ValueError(f"Unknown French TSMOM dataset: {dataset_key}")
    if dataset_key in _DATASET_INPUT_CACHE:
        return tuple(x.copy() for x in _DATASET_INPUT_CACHE[dataset_key])

    spec = DATASET_SPECS[dataset_key]
    for name in (spec["file"], "french_mkt_rf_daily.parquet", "french_rf_daily.parquet"):
        ensure_cache(name)

    daily_total = pd.read_parquet(DATA_DIR / spec["file"])
    daily_total = daily_total.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    if daily_total.shape[1] != spec["n_portfolios"]:
        raise ValueError(
            f"{dataset_key}: expected {spec['n_portfolios']} portfolios, "
            f"found {daily_total.shape[1]}."
        )
    daily_market = pd.read_parquet(DATA_DIR / "french_mkt_rf_daily.parquet")["Mkt-RF"]
    daily_market = daily_market.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    daily_rf = pd.read_parquet(DATA_DIR / "french_rf_daily.parquet")["RF"]
    daily_rf = daily_rf.replace([-99.99, -999.0, -99.9], np.nan) / 100.0

    inputs = build_monthly_dataset_inputs(daily_total, daily_market, daily_rf)
    _DATASET_INPUT_CACHE[dataset_key] = tuple(x.copy() for x in inputs)
    return tuple(x.copy() for x in inputs)


def load_ff6_factors() -> pd.DataFrame:
    """Load monthly Fama-French six factors (Mkt-RF, SMB, HML, RMW, CMA, UMD)."""
    global _FF6_FACTOR_CACHE
    if _FF6_FACTOR_CACHE is not None:
        return _FF6_FACTOR_CACHE.copy()
    ensure_cache("french_ff5_monthly.parquet")
    ensure_cache("french_mom_monthly.parquet")
    ff5 = pd.read_parquet(DATA_DIR / "french_ff5_monthly.parquet")
    momentum = pd.read_parquet(DATA_DIR / "french_mom_monthly.parquet")
    ff5 = ff5.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    momentum = momentum.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    ff5.index = (
        ff5.index.asfreq("M")
        if isinstance(ff5.index, pd.PeriodIndex)
        else pd.DatetimeIndex(ff5.index).to_period("M")
    )
    momentum.index = (
        momentum.index.asfreq("M")
        if isinstance(momentum.index, pd.PeriodIndex)
        else pd.DatetimeIndex(momentum.index).to_period("M")
    )
    momentum_column = "Mom" if "Mom" in momentum.columns else "UMD"
    factors = ff5[["Mkt-RF", "SMB", "HML", "RMW", "CMA"]].join(
        momentum[[momentum_column]].rename(columns={momentum_column: "UMD"}),
        how="inner",
    )
    _FF6_FACTOR_CACHE = factors.sort_index()
    return _FF6_FACTOR_CACHE.copy()


def estimate_six_factor_alpha(
    strategy_excess: pd.Series,
    ff6_factors: pd.DataFrame,
) -> float:
    """Estimate annualized FF6 alpha as 12 times the monthly OLS intercept."""
    factor_columns = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"]
    missing = [column for column in factor_columns if column not in ff6_factors.columns]
    if missing:
        raise ValueError(f"FF6 factor panel is missing columns: {missing}")
    y = strategy_excess.copy()
    y.index = pd.DatetimeIndex(y.index).to_period("M")
    factors = ff6_factors.copy()
    factors.index = pd.PeriodIndex(factors.index, freq="M")
    regression = pd.concat(
        [y.rename("strategy_excess"), factors[factor_columns]], axis=1
    ).dropna()
    if len(regression) <= len(factor_columns) + 1:
        return np.nan
    design = np.column_stack(
        [np.ones(len(regression)), regression[factor_columns].to_numpy(dtype=float)]
    )
    coefficients, *_ = np.linalg.lstsq(
        design, regression["strategy_excess"].to_numpy(dtype=float), rcond=None
    )
    return float(coefficients[0] * ANNUALIZATION)


def build_decision_weights(
    industry_excess: pd.DataFrame,
    market_excess: pd.Series,
    ewma_volatility: pd.DataFrame,
    mode: str,
    target_annual_vol: float = TARGET_ANNUAL_VOL,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build paper decision-date weights for one dataset and one of ten variants."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown TSMOM mode: {mode}")
    if not industry_excess.index.equals(market_excess.index):
        raise ValueError("Industry and market monthly excess indexes must match.")
    if not industry_excess.index.equals(ewma_volatility.index):
        raise ValueError("Industry returns and EWMA volatility indexes must match.")
    assets = list(industry_excess.columns)
    n_assets = len(assets)
    if n_assets not in (10, 25):
        raise ValueError(f"Paper dataset must contain 10 or 25 portfolios, got {n_assets}.")

    own_momentum = industry_excess.rolling(12, min_periods=12).mean()
    market_momentum = market_excess.rolling(12, min_periods=12).mean()
    config = MODE_REGISTRY[mode]

    if config["signal"] == "buy_hold":
        base = pd.DataFrame(1.0, index=industry_excess.index, columns=assets)
        signal_valid = industry_excess.notna().all(axis=1)
    else:
        if config["signal"] == "own":
            momentum = own_momentum
        else:
            momentum = pd.DataFrame(
                np.repeat(market_momentum.to_numpy()[:, None], n_assets, axis=1),
                index=industry_excess.index,
                columns=assets,
            )
        signal_valid = momentum.notna().all(axis=1) & industry_excess.notna().all(axis=1)
        positive = momentum > 0.0
        if config["position"] == "longonly":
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
        exposures = base * multiplier
        if config["position"] == "longonly":
            exposures = exposures.where(base.ne(0.0), 0.0)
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
            "gross_risky_exposure": exposures.abs().sum(axis=1) / n_assets,
            "net_risky_exposure": exposures.sum(axis=1) / n_assets,
        },
        index=industry_excess.index,
    )
    return weights, diagnostics


class ZakamulinTenDatasetTSMOM(Algo):
    """Full ten-dataset research-sandbox implementation of SSRN 7318318."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(
        self,
        dataset: str = "size",
        mode: str = "market_longonly",
        **kwargs,
    ):
        super().__init__(**kwargs)
        if dataset not in DATASET_SPECS:
            raise ValueError(f"Unknown French TSMOM dataset: {dataset}")
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown TSMOM mode: {mode}")
        self.dataset = dataset
        self.mode = mode

    def run_daily_direct(self, prices_daily=None):
        industry_total, industry_excess, market_excess, rf, volatility = (
            load_dataset_inputs(self.dataset)
        )
        weights, diagnostics = build_decision_weights(
            industry_excess, market_excess, volatility, self.mode
        )
        relatives = 1.0 + industry_total
        relatives["CASH"] = 1.0 + rf
        relatives = relatives.reindex(columns=weights.columns)
        result = AlgoResult(relatives, weights)
        result.mode = self.mode
        result.dataset = self.dataset
        result.tsmom_diagnostics = diagnostics
        return result


def _sample_metrics(
    result: AlgoResult,
    industry_excess: pd.DataFrame,
    rf: pd.Series,
    ff6_factors: pd.DataFrame,
    sample_start: str,
) -> dict[str, float | str]:
    from taa_common.metrics import monthly_stats_v2

    assets = [c for c in result.B.columns if c != "CASH"]
    requested_weights = (
        result.B.loc[:SAMPLE_END, assets]
        .shift(1)
        .loc[sample_start:SAMPLE_END]
    )
    valid_weight_rows = requested_weights.notna().all(axis=1)
    coverage = float(valid_weight_rows.mean()) if len(valid_weight_rows) else np.nan
    if not valid_weight_rows.any():
        raise ValueError(f"No valid executed weights in sample starting {sample_start}.")
    actual_start = valid_weight_rows[valid_weight_rows].index[0]
    if not valid_weight_rows.loc[actual_start:].all():
        first_gap = valid_weight_rows.loc[actual_start:][
            ~valid_weight_rows.loc[actual_start:]
        ].index[0]
        raise ValueError(
            f"Internal missing-weight gap after {actual_start.date()}: {first_gap.date()}."
        )

    held_weights = requested_weights.loc[actual_start:]
    sample_industry_excess = industry_excess.loc[actual_start:SAMPLE_END]
    valid_return_rows = sample_industry_excess.notna().all(axis=1)
    if not valid_return_rows.all():
        first_gap = valid_return_rows[~valid_return_rows].index[0]
        raise ValueError(
            f"Missing constituent returns inside evaluation sample at {first_gap.date()}."
        )
    actual_anchor_month = actual_start.to_period("M") - 1
    equity_window = result.equity.loc[
        result.equity.index.to_period("M") >= actual_anchor_month
    ]
    stats = monthly_stats_v2(equity_window)
    gross_exposure = held_weights.abs().sum(axis=1)
    excess_returns = (held_weights * sample_industry_excess).sum(axis=1)
    sample_rf = rf.reindex(excess_returns.index)
    if sample_rf.isna().any():
        raise ValueError("Missing monthly RF observations inside evaluation sample.")
    total_returns = excess_returns + sample_rf
    mean_excess = float(excess_returns.mean() * ANNUALIZATION)
    volatility = float(total_returns.std(ddof=1) * np.sqrt(ANNUALIZATION))
    vol_excess = float(excess_returns.std(ddof=1) * np.sqrt(ANNUALIZATION))
    sharpe = mean_excess / volatility if volatility > 0.0 else np.nan
    alpha_6f = estimate_six_factor_alpha(excess_returns, ff6_factors)
    return {
        "RequestedStart": sample_start,
        "Start": actual_start.strftime("%Y-%m-%d"),
        "End": str(stats["End"]),
        "CAGR": float(stats["CAGR"]),
        "MeanExcess": mean_excess,
        "Volatility": volatility,
        "VolExcess": vol_excess,
        "Sharpe": float(sharpe),
        "Alpha6F": float(alpha_6f),
        "MaxDD": float(stats["MaxDD"]),
        "SignalCoverage": coverage,
        "MeanGrossExposure": float(gross_exposure.mean()),
    }

def main() -> None:
    """Spyder-friendly full paper run; no CLI arguments or prompts."""
    rows = []
    ff6_factors = load_ff6_factors()
    sample_windows = {
        "main_oos_1990_2025": MAIN_START,
        "full_sample_1963_2025": FULL_SAMPLE_START,
    }
    for dataset_key, dataset_spec in DATASET_SPECS.items():
        industry_total, industry_excess, market_excess, rf, volatility = (
            load_dataset_inputs(dataset_key)
        )
        for mode, mode_spec in MODE_REGISTRY.items():
            algo = ZakamulinTenDatasetTSMOM(dataset=dataset_key, mode=mode)
            result = algo.run(pd.DataFrame(), log_progress=False)
            for sample_name, sample_start in sample_windows.items():
                metrics = _sample_metrics(
                    result, industry_excess, rf, ff6_factors, sample_start
                )
                rows.append(
                    {
                        "sample": sample_name,
                        "dataset": dataset_key,
                        "dataset_label": dataset_spec["label"],
                        "portfolio_count": dataset_spec["n_portfolios"],
                        "mode": mode,
                        "strategy": mode_spec["label"],
                        **metrics,
                    }
                )
                print(
                    f"{sample_name:24s} {dataset_key:38s} {mode:32s} "
                    f"CAGR={metrics['CAGR']:.2%} MeanExcess={metrics['MeanExcess']:.2%} "
                    f"Volatility={metrics['Volatility']:.2%} "
                    f"Sharpe={metrics['Sharpe']:.3f} "
                    f"VolExcess={metrics['VolExcess']:.2%} "
                    f"Alpha6F={metrics['Alpha6F']:.2%} "
                    f"MaxDD={metrics['MaxDD']:.2%} "
                    f"Coverage={metrics['SignalCoverage']:.1%} "
                    f"Gross={metrics['MeanGrossExposure']:.2f}"
                )

    results = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RESULTS_DIR / "zakamulin_7318318_ten_dataset_backtest.csv"
    results.to_csv(output_path, index=False)
    summary = (
        results.groupby(["sample", "mode", "strategy"], as_index=False)
        .agg(
            datasets=("dataset", "nunique"),
            CAGR=("CAGR", "mean"),
            MeanExcess=("MeanExcess", "mean"),
            Volatility=("Volatility", "mean"),
            VolExcess=("VolExcess", "mean"),
            Sharpe=("Sharpe", "mean"),
            Alpha6F=("Alpha6F", "mean"),
            MaxDD=("MaxDD", "mean"),
            SignalCoverage=("SignalCoverage", "mean"),
            MeanGrossExposure=("MeanGrossExposure", "mean"),
        )
    )
    print("\nTEN-DATASET ARITHMETIC AVERAGES")
    print(summary.to_string(index=False, formatters={
        "CAGR": "{:.2%}".format,
        "MeanExcess": "{:.2%}".format,
        "Volatility": "{:.2%}".format,
        "VolExcess": "{:.2%}".format,
        "Sharpe": "{:.3f}".format,
        "Alpha6F": "{:.2%}".format,
        "MaxDD": "{:.2%}".format,
        "SignalCoverage": "{:.1%}".format,
        "MeanGrossExposure": "{:.2f}".format,
    }))
    print(f"Saved per-dataset results: {output_path}")


if __name__ == "__main__":
    main()
