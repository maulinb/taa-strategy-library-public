"""Run reduced-config S&P 500 proxy for the GP all-stock portfolio objective."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.sandbox.prepare_liu_zhou_zhu_sp500_proxy_panel import (
    load_and_build,
    load_daily_excess_returns,
)
from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_allstock import (
    GeneticProgrammingMaxSharpePortfolio,
    covariance_implied_expected_returns,
    paper_implied_return_lookbacks,
)
from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    GPConfig,
    PAPER_FEATURES,
    _monthly_spread,
    _sharpe,
)


def _stats(returns: pd.Series) -> dict:
    r = returns.dropna().astype(float)
    if len(r) == 0:
        return {"months": 0}
    wealth = (1.0 + r).cumprod()
    drawdown = wealth / wealth.cummax() - 1.0
    cagr = None
    if (1.0 + r).gt(0).all() and wealth.iloc[-1] > 0:
        cagr = float(wealth.iloc[-1] ** (12.0 / len(r)) - 1.0)
    return {
        "months": int(len(r)),
        "mean_monthly_portfolio_excess_return": float(r.mean()),
        "annualized_excess_sharpe": _sharpe(r),
        "compounded_excess_wealth_cagr": cagr,
        "excess_wealth_max_drawdown": float(drawdown.min()),
        "excess_wealth_multiple": float(wealth.iloc[-1]),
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
    if min(len(train), len(validation), len(oos)) == 0:
        raise RuntimeError("all-stock proxy train/validation/OOS split is incomplete")
    if pd.to_datetime(train["return_period_end"]).max() > pd.to_datetime(validation["date"]).min():
        raise RuntimeError("training return labels extend beyond first validation formation date")
    if pd.to_datetime(validation["return_period_end"]).max() > pd.to_datetime(oos["date"]).min():
        raise RuntimeError("validation return labels extend beyond first OOS formation date")

    # Reduced proxy run: the paper's Appendix A selects Pop=200, Gen=10,
    # five runs. Pop=100 and two runs are used here for a feasible proxy test.
    config = GPConfig(
        population=100,
        generations=10,
        ensemble_runs=2,
        top_models=5,
        min_assets_per_month=50,
        random_state=42,
    )
    model = GeneticProgrammingMaxSharpePortfolio(config).fit(train, list(PAPER_FEATURES))
    validation_returns = model.portfolio_returns(validation, gross_exposure=0.5)
    oos_returns = model.portfolio_returns(oos, gross_exposure=0.5)
    oos_weights = model.portfolio_weights(oos, gross_exposure=0.5)
    gross = oos_weights.abs().groupby(oos["date"]).sum()
    net = oos_weights.groupby(oos["date"]).sum()
    weight_frame = oos[["date", "asset"]].copy()
    weight_frame["weight"] = oos_weights
    daily_excess = load_daily_excess_returns()
    implied_er_spreads = {}
    for lookback in paper_implied_return_lookbacks():
        er_scores = covariance_implied_expected_returns(
            weight_frame, daily_excess, lookback_days=lookback
        )
        joined = oos.merge(er_scores, on=["date", "asset"], how="inner", validate="one_to_one")
        er_returns = _monthly_spread(
            joined, joined["implied_expected_return"].to_numpy(),
            config.min_assets_per_month,
        )
        implied_er_spreads[f"{lookback}_trading_days"] = _stats(er_returns)
    identity_scores = weight_frame.rename(columns={"weight": "implied_expected_return"})
    identity_joined = oos.merge(
        identity_scores, on=["date", "asset"], how="inner", validate="one_to_one"
    )
    identity_returns = _monthly_spread(
        identity_joined, identity_joined["implied_expected_return"].to_numpy(),
        config.min_assets_per_month,
    )
    implied_er_spreads["identity_matrix"] = _stats(identity_returns)
    result = {
        "status": "exploratory_s_and_p_500_proxy_not_CRSP_replication",
        "objective": "maximize Sharpe of all-stock portfolio excess returns",
        "data": "FMP split-adjusted prices + Yahoo total-return closes + one-month-lagged FMP PIT diluted shares + French monthly RF + PIT S&P 500 membership",
        "gross_exposure": 0.5,
        "gp_config": {
            "population": config.population,
            "generations": config.generations,
            "ensemble_runs": config.ensemble_runs,
            "top_models": config.top_models,
            "random_state": config.random_state,
        },
        "coverage": {
            "panel_rows": int(len(panel)),
            "formation_months": int(panel["date"].nunique()),
            "assets_min_per_month": int(panel.groupby("date")["asset"].nunique().min()),
            "assets_median_per_month": float(panel.groupby("date")["asset"].nunique().median()),
            "assets_max_per_month": int(panel.groupby("date")["asset"].nunique().max()),
            "train_rows": int(len(train)),
            "validation_rows": int(len(validation)),
            "oos_rows": int(len(oos)),
        },
        "validation": _stats(validation_returns),
        "oos": _stats(oos_returns),
        "implied_expected_return_decile_spreads": implied_er_spreads,
        "oos_gross_exposure_min_median_max": [
            float(gross.min()), float(gross.median()), float(gross.max())
        ],
        "oos_net_exposure_min_median_max": [
            float(net.min()), float(net.median()), float(net.max())
        ],
        "paper_2023_appendix_reference": {
            "oos_mean_excess_return_percent_monthly": 1.48,
            "annualized_sharpe": 2.01,
            "max_drawdown_percent": -7.79,
            "reported_margin": "50%",
        },
        "caveats": [
            "Proxy uses S&P 500 members only, not the full CRSP universe.",
            "Raw daily OHLCV begins in 2015; after 1000-day and 60-month lookbacks the usable sample is short.",
            "FMP diluted shares are not CRSP shares outstanding and are lagged one month.",
            "Yahoo/FMP price and delisting treatment is not CRSP-identical.",
            "Only two GP runs and Pop=100/Gen=10 are used, rather than the paper's five runs and Pop=200/Gen=10.",
            "Reported CAGR and drawdown compound portfolio excess returns; they are not total-return wealth metrics.",
        ],
    }
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
