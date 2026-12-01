#!/usr/bin/env python3
"""Drift-aware transaction-cost sensitivity for SSRN 7318318's ten datasets."""
from __future__ import annotations
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from research.sandbox.zakamulin_ten_dataset_tsmom import (
    DATASET_SPECS, MODE_REGISTRY, MAIN_START, SAMPLE_END,
    load_dataset_inputs, build_decision_weights,
)

COST_BPS = (0.0, 5.0, 10.0, 25.0, 50.0)
ANNUALIZATION = 12.0


def drift_aware_one_way_turnover(target_weights: pd.DataFrame, relatives: pd.DataFrame) -> pd.Series:
    """Half-L1 target change after marking prior holdings to the current month's return."""
    if not target_weights.index.equals(relatives.index) or list(target_weights.columns) != list(relatives.columns):
        raise ValueError("Weights and return relatives must have identical indexes and columns.")
    previous = target_weights.shift(1)
    turnover = pd.Series(np.nan, index=target_weights.index, name="one_way_turnover")
    for date in target_weights.index:
        target = target_weights.loc[date]
        if target.isna().any():
            continue
        prior = previous.loc[date]
        if prior.isna().all():
            drifted = pd.Series(0.0, index=target.index)
            drifted.loc["CASH"] = 1.0
        elif prior.isna().any():
            continue
        else:
            month_relatives = relatives.loc[date].astype(float)
            held = prior.abs() > 1e-12
            missing_held = held & (~np.isfinite(month_relatives))
            if missing_held.any():
                missing_assets = list(month_relatives.index[missing_held])
                raise ValueError(
                    f"Missing/non-finite returns for held assets on {date}: {missing_assets}"
                )
            # Missing returns for zero-weight assets are irrelevant; use a neutral
            # relative so 0 * NaN cannot silently contaminate the drift calculation.
            month_relatives = month_relatives.where(held, 1.0)
            wealth_factor = float((prior * month_relatives).sum())
            if not np.isfinite(wealth_factor) or wealth_factor <= 0.0:
                raise ValueError(f"Non-positive or non-finite portfolio wealth after returns on {date}.")
            drifted = prior * month_relatives / wealth_factor
        turnover.loc[date] = 0.5 * float((target - drifted).abs().sum())
    return turnover



def lagged_portfolio_total_returns(target_weights: pd.DataFrame, relatives: pd.DataFrame) -> pd.Series:
    """Apply prior-month holdings to current relatives, failing on missing held returns."""
    if not target_weights.index.equals(relatives.index) or list(target_weights.columns) != list(relatives.columns):
        raise ValueError("Weights and return relatives must have identical indexes and columns.")
    held_weights = target_weights.shift(1)
    result = pd.Series(np.nan, index=target_weights.index, name="gross_total_return")
    for date in target_weights.index:
        weights = held_weights.loc[date]
        if weights.isna().any():
            continue
        held = weights.abs() > 1e-12
        month_relatives = relatives.loc[date].astype(float)
        missing_held = held & (~np.isfinite(month_relatives))
        if missing_held.any():
            missing_assets = list(month_relatives.index[missing_held])
            raise ValueError(
                f"Missing/non-finite returns for held assets on {date}: {missing_assets}"
            )
        month_relatives = month_relatives.where(held, 1.0)
        result.loc[date] = float((weights * (month_relatives - 1.0)).sum())
    return result


PERIOD_WINDOWS = {
    "full_oos": (MAIN_START, SAMPLE_END),
    "1990s": ("1990-01-01", "1999-12-31"),
    "2000s": ("2000-01-01", "2009-12-31"),
    "2010s": ("2010-01-01", "2019-12-31"),
    "2020s": ("2020-01-01", SAMPLE_END),
}

def _metrics(total: pd.Series, rf: pd.Series) -> dict[str, float]:
    data = pd.concat([total.rename("total"), rf.rename("rf")], axis=1).dropna()
    r = data.total
    excess = r - data.rf
    n = len(r)
    if n < 2:
        raise ValueError("Insufficient OOS observations.")
    wealth = float((1.0 + r).prod())
    cagr = wealth ** (12.0 / n) - 1.0 if wealth > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(12.0))
    sharpe = float(excess.mean() * 12.0 / vol) if vol > 0 else np.nan
    curve = pd.concat([pd.Series([1.0]), (1.0 + r).cumprod().reset_index(drop=True)])
    mdd = float((curve / curve.cummax() - 1.0).min())
    return {"CAGR": cagr, "MeanExcess": float(excess.mean() * 12.0),
            "TotalVolatility": vol, "Sharpe": sharpe, "MaxDD": mdd,
            "Observations": int(n)}


def validate_dataset(dataset: str) -> pd.DataFrame:
    industry_total, industry_excess, market_excess, rf, volatility = load_dataset_inputs(dataset)
    relatives = 1.0 + industry_total.copy()
    relatives["CASH"] = 1.0 + rf
    rows = []
    for mode, spec in MODE_REGISTRY.items():
        target, _ = build_decision_weights(industry_excess, market_excess, volatility, mode)
        target = target.reindex(columns=relatives.columns)
        turnover = drift_aware_one_way_turnover(target, relatives)
        gross_total = lagged_portfolio_total_returns(target, relatives)
        turnover_exec = turnover.shift(1)
        for period, (period_start, period_end) in PERIOD_WINDOWS.items():
            mask = (
                (gross_total.index >= pd.Timestamp(period_start))
                & (gross_total.index <= pd.Timestamp(period_end))
            )
            gross = gross_total.loc[mask]
            rf_oos = rf.reindex(gross.index)
            valid = gross.notna() & rf_oos.notna()
            gross = gross.loc[valid]
            rf_oos = rf_oos.loc[valid]
            if len(gross) < 2:
                continue
            period_turnover = turnover_exec.reindex(gross.index)
            if period_turnover.isna().any():
                first_missing = period_turnover.index[period_turnover.isna()][0]
                if first_missing != period_turnover.index[0] or period_turnover.iloc[1:].isna().any():
                    raise ValueError(
                        f"Missing turnover inside {period} evaluation window for {dataset}/{mode}: {first_missing}"
                    )
                period_turnover.iloc[0] = 0.0  # No pre-sample rebalance cost is modeled.
            gross_stats = _metrics(gross, rf_oos)
            annual_turnover = float(period_turnover.mean() * ANNUALIZATION)
            for bps in COST_BPS:
                net = apply_one_way_transaction_cost(gross, period_turnover, bps)
                stats = _metrics(net, rf_oos)
                rows.append({
                    "dataset": dataset,
                    "dataset_label": DATASET_SPECS[dataset]["label"],
                    "mode": mode,
                    "strategy": spec["label"],
                    "period": period,
                    "period_start": str(gross.index.min().date()),
                    "period_end": str(gross.index.max().date()),
                    "cost_bps_one_way": bps,
                    **{f"Gross{k}": v for k, v in gross_stats.items() if k != "Observations"},
                    **stats,
                    "AnnualizedOneWayTurnover": annual_turnover,
                })
    return pd.DataFrame(rows)


def apply_one_way_transaction_cost(
    gross_total_returns: pd.Series,
    one_way_turnover: pd.Series,
    cost_bps: float,
) -> pd.Series:
    """Deduct one-way turnover costs from monthly total returns."""
    if not gross_total_returns.index.equals(one_way_turnover.index):
        raise ValueError("Gross returns and turnover must have identical indexes.")
    if not np.isfinite(cost_bps) or cost_bps < 0.0:
        raise ValueError("cost_bps must be finite and non-negative.")
    gross = gross_total_returns.astype(float)
    turnover = one_way_turnover.astype(float)
    if not np.isfinite(gross.to_numpy()).all() or (gross <= -1.0).any():
        raise ValueError("Gross total returns must be finite and greater than -100%.")
    if not np.isfinite(turnover.to_numpy()).all() or (turnover < 0.0).any():
        raise ValueError("One-way turnover must be finite and non-negative.")
    wealth_factor = 1.0 - (float(cost_bps) / 10000.0) * turnover
    if (wealth_factor <= 0.0).any():
        raise ValueError("Transaction costs imply non-positive post-trade wealth.")
    result = wealth_factor * (1.0 + gross) - 1.0
    result.name = "net_total_return"
    return result


def main() -> None:
    results = pd.concat([validate_dataset(k) for k in DATASET_SPECS], ignore_index=True)
    output = ROOT / "research/sandbox/results/zakamulin_7318318_cost_validation.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output, index=False)
    summary = results.groupby(["period", "mode", "cost_bps_one_way"], as_index=False).agg(
        datasets=("dataset", "nunique"), MedianNetCAGR=("CAGR", "median"),
        MedianNetSharpe=("Sharpe", "median"), MedianNetMaxDD=("MaxDD", "median"),
        MedianAnnualTurnover=("AnnualizedOneWayTurnover", "median"),
        MedianGrossCAGR=("GrossCAGR", "median"), MedianGrossSharpe=("GrossSharpe", "median"))
    print(summary.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
