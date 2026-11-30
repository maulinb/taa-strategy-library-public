import numpy as np
import pandas as pd

from research.sandbox.zakamulin_6376479_cost_validation import simulate_cost_aware


def _toy_panel():
    idx = pd.date_range("2000-01-31", periods=6, freq="ME")
    return pd.DataFrame(
        {
            "market_excess": [0.01, -0.02, 0.03, 0.04, -0.01, 0.02],
            "market_total": [0.012, -0.018, 0.032, 0.042, -0.008, 0.022],
            "rf": [0.002] * 6,
        },
        index=idx,
    )


def test_costs_reduce_wealth_and_leave_zero_cost_result_unchanged():
    panel = _toy_panel()
    regimes = pd.Series([0, 0, 1, 1, 0, 0], index=panel.index)
    weights = {0: 1.0, 1: -1.0}
    gross = simulate_cost_aware(panel, regimes, weights, panel.index[1], 0.0)
    net = simulate_cost_aware(panel, regimes, weights, panel.index[1], 25.0)
    assert net["net_cagr"] < gross["net_cagr"]
    assert net["mean_monthly_one_way_turnover"] > 0
    assert np.isclose(gross["net_cagr"], gross["gross_cagr"])


def test_first_oos_trade_is_charged_from_initial_cash_and_signal_is_lagged():
    panel = _toy_panel()
    regimes = pd.Series([0, 1, 1, 0, 0, 1], index=panel.index)
    weights = {0: 0.5, 1: -0.5}
    result = simulate_cost_aware(panel, regimes, weights, panel.index[1], 100.0)
    # First OOS return is month 3, driven by the regime at month 2 (state 1).
    # Initial portfolio is all cash, so opening target exposure is |-.5 - 0|.
    assert np.isclose(result["mean_monthly_one_way_turnover"], (0.5 + 1.0 + 0.5 + 0.0) / 4.0)


def test_rebalancing_turnover_uses_drifted_not_previous_target_weights():
    panel = _toy_panel()
    regimes = pd.Series([0, 0, 0, 0, 0, 0], index=panel.index)
    weights = {0: 1.0}
    result = simulate_cost_aware(panel, regimes, weights, panel.index[0], 0.0)
    # Initial buy is 100%; after the first positive market month, the fully
    # invested risky weight remains 100%, so subsequent turnover is zero.
    assert np.isclose(result["mean_monthly_one_way_turnover"], 1.0 / 5.0)
