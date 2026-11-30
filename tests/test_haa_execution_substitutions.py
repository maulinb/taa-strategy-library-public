"""Focused tests for HAA signal/holding ticker substitutions."""

import numpy as np
import pandas as pd

from strategy_haa_gold2x import HAAGold2x
from strategy_haa_simple2x import HAASimple2x


def _monthly_rising_panel(algo):
    idx = pd.bdate_range("2018-01-02", periods=1800)
    t = np.arange(len(idx), dtype=float)
    columns = sorted(set(algo.full_universe) | set(algo.PANEL_UNIVERSE))
    data = {}
    for i, ticker in enumerate(columns):
        # Distinct, positive paths keep momentum ranks deterministic while
        # providing more than the 13 month-end observations HAA requires.
        data[ticker] = 100.0 + (0.01 + 0.001 * i) * t
    return pd.DataFrame(data, index=idx)


def _assert_fully_invested(weights):
    active = weights.dropna(how="all")
    assert not active.empty
    assert np.allclose(active.sum(axis=1).to_numpy(), 1.0, atol=1e-10)


def test_haa_simple_2x_scores_spy_but_holds_qld():
    algo = HAASimple2x.from_registry("haa_simple_2x_qld")
    panel = _monthly_rising_panel(algo)
    weights = algo._compute_monthly_weights_haa(panel)

    assert "QLD" in weights.columns
    assert "SPY" not in weights.columns
    assert "SPY" in algo.full_universe
    assert "QLD" in algo.PANEL_UNIVERSE
    _assert_fully_invested(weights)


def test_haa_gold_2x_scores_gldm_but_holds_ugl():
    algo = HAAGold2x.from_registry("haa_gold_2x_ugl")
    panel = _monthly_rising_panel(algo)
    weights = algo._compute_monthly_weights_haa(panel)

    assert "UGL" in weights.columns
    assert "GLDM" not in weights.columns
    assert "GLDM" in algo.full_universe
    assert "UGL" in algo.PANEL_UNIVERSE
    _assert_fully_invested(weights)


def test_haa_gold_2x_extended_scores_gld_and_holds_real_ugl():
    algo = HAAGold2x.from_registry("haa_gold_2x_ugl_ext")
    panel = _monthly_rising_panel(algo)
    weights = algo._compute_monthly_weights_haa(panel)

    assert "UGL" in weights.columns
    assert "GLD" not in weights.columns
    assert "GLD" in algo.full_universe
    assert "UGL" in algo.PANEL_UNIVERSE
    _assert_fully_invested(weights)



def test_monthly_haa_signals_are_invariant_to_future_prices():
    """Appending future observations must not rewrite prior month-end signals."""
    from strategy_haa3 import HybridAssetAllocation

    algo = HybridAssetAllocation.from_registry("haa_balanced_g9t4")
    idx = pd.bdate_range("2018-01-02", "2025-12-31")
    t = np.arange(len(idx), dtype=float)
    columns = sorted(algo.full_universe)
    panel = pd.DataFrame(
        {
            ticker: 100.0 + (0.005 + 0.0007 * i) * t
            for i, ticker in enumerate(columns)
        },
        index=idx,
    )

    full_weights = algo._compute_monthly_weights_haa(panel)
    cutoff = panel.groupby(panel.index.to_period("M")).tail(1).index[-25]
    truncated_weights = algo._compute_monthly_weights_haa(panel.loc[:cutoff])

    expected = full_weights.loc[truncated_weights.index]
    pd.testing.assert_frame_equal(truncated_weights, expected)
