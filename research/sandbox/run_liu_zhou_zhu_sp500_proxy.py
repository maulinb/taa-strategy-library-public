"""Run an exploratory, non-CRSP S&P 500 proxy for Liu-Zhou-Zhu GP."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.sandbox.prepare_liu_zhou_zhu_sp500_proxy_panel import load_and_build
from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    GPConfig,
    GeneticProgrammingSharpe,
    PAPER_FEATURES,
    _monthly_spread,
    _sharpe,
)


def _stats(returns: pd.Series) -> dict:
    r = returns.dropna().astype(float)
    if len(r) == 0:
        return {"months": 0}
    wealth = (1.0 + r).cumprod()
    running_peak = wealth.cummax()
    drawdown = wealth / running_peak - 1.0
    cagr = None
    if (1.0 + r).gt(0).all() and wealth.iloc[-1] > 0:
        cagr = float(wealth.iloc[-1] ** (12.0 / len(r)) - 1.0)
    return {
        "months": int(len(r)),
        "mean_monthly_spread": float(r.mean()),
        "annualized_sharpe": _sharpe(r),
        "compounded_spread_wealth_cagr": cagr,
        "max_drawdown": float(drawdown.min()),
        "wealth_multiple": float(wealth.iloc[-1]),
    }


def main() -> None:
    panel = load_and_build()
    labels = pd.to_datetime(panel["return_period_end"])
    train = panel.loc[labels.le("2022-12-31")].copy()
    validation = panel.loc[
        labels.gt("2022-12-31") & labels.le("2024-12-31")
    ].copy()
    oos = panel.loc[
        labels.gt("2024-12-31") & labels.le("2026-10-31")
    ].copy()
    coverage = {
        "panel_rows": int(len(panel)),
        "formation_months": int(panel["date"].nunique()),
        "assets_min_per_month": int(panel.groupby("date")["asset"].nunique().min()),
        "assets_median_per_month": float(panel.groupby("date")["asset"].nunique().median()),
        "assets_max_per_month": int(panel.groupby("date")["asset"].nunique().max()),
        "first_formation": str(pd.to_datetime(panel["date"]).min().date()),
        "last_formation": str(pd.to_datetime(panel["date"]).max().date()),
        "train_rows": int(len(train)),
        "train_label_end": str(pd.to_datetime(train["return_period_end"]).max().date()),
        "validation_rows": int(len(validation)),
        "validation_label_end": str(pd.to_datetime(validation["return_period_end"]).max().date()),
        "oos_rows": int(len(oos)),
        "oos_label_end": str(pd.to_datetime(oos["return_period_end"]).max().date()),
    }
    if min(len(train), len(validation), len(oos)) == 0:
        raise RuntimeError(f"proxy split is incomplete: {coverage}")
    if train["date"].max() >= validation["date"].min():
        raise RuntimeError("training and validation dates overlap")
    if validation["date"].max() >= oos["date"].min():
        raise RuntimeError("validation and OOS formation dates overlap")
    if pd.to_datetime(train["return_period_end"]).max() > pd.to_datetime(validation["date"]).min():
        raise RuntimeError("training return labels extend beyond first validation formation date")
    if pd.to_datetime(validation["return_period_end"]).max() > pd.to_datetime(oos["date"]).min():
        raise RuntimeError("validation return labels extend beyond first OOS formation date")

    # Deliberately smaller than the paper's five-run Pop=200/Gen=40 setup.
    # This is a feasibility/proxy run, not a parameter replication.
    config = GPConfig(
        population=100,
        generations=10,
        ensemble_runs=2,
        top_models=5,
        min_assets_per_month=50,
        random_state=42,
    )
    model = GeneticProgrammingSharpe(config).fit(train, list(PAPER_FEATURES))
    validation_returns = model.spread_returns(validation)
    oos_returns = model.spread_returns(oos)
    baseline_features = ("size", "srev_1m", "mom_12_2", "lrev_60_13", "ma_50d", "ma_200d")
    baselines = {}
    for feature in baseline_features:
        baselines[feature] = {
            "validation": _stats(_monthly_spread(validation, validation[feature].to_numpy(), 50)),
            "oos": _stats(_monthly_spread(oos, oos[feature].to_numpy(), 50)),
        }
    result = {
        "status": "exploratory_proxy_not_CRSP_replication",
        "data": "FMP split-adjusted prices + Yahoo auto-adjusted total-return closes + lagged FMP PIT diluted shares + PIT S&P 500 membership spells",
        "features": list(PAPER_FEATURES),
        "gp_config": {
            "population": config.population,
            "generations": config.generations,
            "ensemble_runs": config.ensemble_runs,
            "top_models": config.top_models,
            "random_state": config.random_state,
        },
        "coverage": coverage,
        "validation": _stats(validation_returns),
        "oos": _stats(oos_returns),
        "single_characteristic_baselines": baselines,
        "caveats": [
            "S&P 500 subset, not all NYSE/AMEX/Nasdaq common stocks.",
            "Price history in the raw OHLCV panel starts in 2015; 1000-day and 60-month lookbacks leave a short usable sample from 2020.",
            "FMP weighted-average diluted shares are lagged one month to avoid calendar-month look-ahead; they are not CRSP shares outstanding.",
            "Yahoo total-return prices and FMP split-adjusted prices are mixed-source inputs; corporate-action, ticker-change, and delisting treatment are not CRSP-identical.",
            "Only two GP runs and Pop=100/Gen=10 are used for feasibility; paper settings are five runs and validation-selected Pop/Gen.",
            "Compounded spread-wealth CAGR and drawdown are descriptive for a long-short spread, not a fully funded investable portfolio return.",
        ],
    }
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
