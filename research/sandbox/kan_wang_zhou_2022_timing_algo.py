"""Paper-period Algo wrappers for the Kirby-Ostdiek timing comparators.

The three rules are included in Kan, Wang & Zhou (2022), Section 3.6.
The implementation uses a 120-month rolling Gaussian MLE for conditional
means/variances and rolling Carhart four-factor OLS betas. Signals formed at
month-end t are applied to the next month's total portfolio returns.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from algo import Algo
from research.sandbox.kan_wang_zhou_2022_algo import load_paper_returns
from research.sandbox.sandbox_strategy_kan_wang_zhou_2022 import (
    apply_next_period_weights,
    apply_transaction_costs,
    factor_reward_to_risk_timing_weights,
    panel_reward_to_risk_timing_weights,
    panel_volatility_timing_weights,
    paper_rebalance_turnover,
    rolling_carhart_betas,
    rolling_conditional_moments,
)
from result import AlgoResult

TIMING_MODES = {
    f"kovt_eta{eta}": {"rule": "kovt", "eta": eta, "window": 120}
    for eta in (1, 2, 4)
}
TIMING_MODES.update(
    {
        f"kort_eta{eta}": {"rule": "kort", "eta": eta, "window": 120}
        for eta in (1, 2, 4)
    }
)
TIMING_MODES.update(
    {
        f"kobt_eta{eta}": {"rule": "kobt", "eta": eta, "window": 120}
        for eta in (1, 2, 4)
    }
)


def load_carhart_factor_returns(index):
    """Load French Mkt-RF, SMB, HML, and Mom factors in decimal units."""
    from data.ensure_cache import ensure_cache

    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    mom_path = ensure_cache("french_mom_monthly.parquet")
    ff3 = pd.read_parquet(ff3_path).copy()
    mom = pd.read_parquet(mom_path).copy()
    for frame in (ff3, mom):
        frame.index = pd.DatetimeIndex(frame.index) + pd.offsets.MonthEnd(0)
    required = ["Mkt-RF", "SMB", "HML"]
    if not set(required).issubset(ff3.columns) or "Mom" not in mom.columns:
        raise ValueError("French factor caches lack Carhart factor columns")
    factors = pd.concat(
        [ff3[required], mom[["Mom"]]], axis=1, join="inner"
    ).replace([-99.99, -999.0], np.nan) / 100.0
    factors = factors.reindex(index)
    if factors.isna().any().any():
        raise ValueError("Carhart factor panel is incomplete on the asset sample")
    return factors


class KirbyOstdiekTiming2022(Algo):
    """KOVT, KORT, and KOBT comparator strategies from KWZ (2022)."""

    SELF_LOADING = True

    def __init__(self, mode="kovt_eta1", transaction_cost_bps=0.0, **kwargs):
        cfg = TIMING_MODES.get(mode.lower())
        if cfg is None:
            raise ValueError(f"Unknown Kirby-Ostdiek timing mode: {mode}")
        self.mode = mode.lower()
        self.config = dict(cfg)
        self.transaction_cost_bps = float(transaction_cost_bps)
        if (
            not np.isfinite(self.transaction_cost_bps)
            or self.transaction_cost_bps < 0.0
        ):
            raise ValueError("transaction_cost_bps must be finite and non-negative")
        super().__init__(min_history_months=self.config["window"], **kwargs)

    @staticmethod
    def from_registry(mode="kovt_eta1", **kwargs):
        kwargs.pop("mode", None)
        return KirbyOstdiekTiming2022(mode=mode, **kwargs)

    def run(self, price_df=None):
        total, excess, rf = load_paper_returns()
        mean, variance = rolling_conditional_moments(
            excess, window=self.config["window"]
        )
        rule = self.config["rule"]
        if rule == "kovt":
            weights = panel_volatility_timing_weights(
                variance, eta=self.config["eta"]
            )
        elif rule == "kort":
            weights = panel_reward_to_risk_timing_weights(
                mean, variance, eta=self.config["eta"]
            )
        else:
            factors = load_carhart_factor_returns(excess.index)
            betas = rolling_carhart_betas(
                excess, factors, window=self.config["window"]
            )
            weights = factor_reward_to_risk_timing_weights(
                list(betas), variance, eta=self.config["eta"]
            )

        gross_returns = apply_next_period_weights(total, weights).dropna()
        turnover = paper_rebalance_turnover(total, weights)
        net_returns = apply_transaction_costs(
            gross_returns, turnover, self.transaction_cost_bps
        )
        risk_free = rf.loc[net_returns.index]
        excess_returns = net_returns - risk_free
        if net_returns.empty:
            raise ValueError("No out-of-sample returns; check timing window and data")

        decision_weights = weights.dropna(how="any")
        first_signal = decision_weights.index[0]
        result_index = pd.DatetimeIndex([first_signal]).append(net_returns.index)
        return_factors = np.r_[1.0, 1.0 + net_returns.to_numpy(dtype=float)]
        column = self.mode.upper()
        result = AlgoResult(
            pd.DataFrame({column: return_factors}, index=result_index),
            pd.DataFrame(1.0, index=result_index, columns=[column]),
            initial_wealth=1.0,
        )
        result.decision_weights = decision_weights
        result.port_ret = net_returns
        result.gross_port_ret = gross_returns
        result.excess_ret = excess_returns
        result.rf = risk_free
        result.transaction_costs = gross_returns - net_returns
        result.transaction_cost_bps = self.transaction_cost_bps
        result.equity_curve = (1.0 + net_returns).cumprod()
        result.paper_turnover = turnover
        result.mean_turnover = (
            float(turnover.mean()) if not turnover.empty else float("nan")
        )
        self._last_result = result
        return result
