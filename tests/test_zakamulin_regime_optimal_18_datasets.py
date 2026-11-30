import numpy as np
import pandas as pd

from research.sandbox.zakamulin_regime_optimal_18_datasets import (
    PAPER_AVERAGE,
    PAPER_TABLE8,
    STRATEGIES,
    classify_asset_regimes,
    annualized_sharpe,
    per_asset_sharpe_ratios,
    equal_weighted_excess_return,
    estimate_dsm_mixing_coefficients,
    estimate_optimal_exposures,
)


def test_asset_specific_two_and_four_regime_labels():
    index = pd.date_range("2000-01-31", periods=12, freq="ME")
    returns = pd.DataFrame(
        {
            "bull": [0.01] * 12,
            "correction": [0.01] * 11 + [-0.04],
            "bear": [-0.01] * 12,
            "rebound": [-0.01] * 11 + [0.04],
        },
        index=index,
    )
    slow, fast, regimes2, regimes4 = classify_asset_regimes(returns)
    assert slow.loc[index[-1], "bull"] == 1.0
    assert fast.loc[index[-1], "bull"] == 1.0
    assert regimes2.loc[index[-1], "bull"] == 0.0
    assert regimes4.loc[index[-1], "bull"] == 0.0
    assert regimes4.loc[index[-1], "correction"] == 1.0
    assert regimes4.loc[index[-1], "bear"] == 2.0
    assert regimes4.loc[index[-1], "rebound"] == 3.0


def test_optimal_exposures_use_m_over_q_and_normalize_per_asset():
    index = pd.date_range("1963-07-31", periods=24, freq="ME")
    states = pd.DataFrame(
        {"A": np.tile([0.0, 1.0], 12), "B": np.tile([1.0, 0.0], 12)},
        index=index,
    )
    returns = pd.DataFrame(
        {
            "A": np.where(states["A"].eq(0), 0.02, -0.01),
            "B": np.where(states["B"].eq(0), -0.01, 0.02),
        },
        index=index,
    )
    weights, counts = estimate_optimal_exposures(
        returns, states, n_states=2, train_start="1963-07-31", train_end="1965-06-30"
    )
    assert np.allclose(weights.loc["A"].to_numpy(), [1.0, -1.0])
    assert np.allclose(weights.loc["B"].to_numpy(), [-1.0, 1.0])
    assert counts.to_numpy().min() == 12


def test_dsm_mixing_coefficients_are_bounded_and_asset_specific():
    index = pd.date_range("1963-07-31", periods=96, freq="ME")
    regimes = pd.DataFrame(
        {"A": np.tile([0.0, 1.0, 2.0, 3.0], 24), "B": np.tile([3.0, 2.0, 1.0, 0.0], 24)},
        index=index,
    )
    slow = pd.DataFrame(
        {"A": np.where(regimes["A"].isin([0.0, 1.0]), 1.0, -1.0),
         "B": np.where(regimes["B"].isin([0.0, 1.0]), 1.0, -1.0)},
        index=index,
    )
    fast = pd.DataFrame(
        {"A": np.where(regimes["A"].isin([0.0, 3.0]), 1.0, -1.0),
         "B": np.where(regimes["B"].isin([0.0, 3.0]), 1.0, -1.0)},
        index=index,
    )
    rng = np.random.default_rng(6376479)
    returns = pd.DataFrame(
        {
            "A": 0.003 * slow["A"] + 0.002 * fast["A"] + rng.normal(0, 0.02, len(index)),
            "B": -0.002 * slow["B"] + 0.004 * fast["B"] + rng.normal(0, 0.02, len(index)),
        },
        index=index,
    )
    alpha, counts = estimate_dsm_mixing_coefficients(
        returns,
        regimes,
        slow,
        fast,
        train_start="1963-07-31",
        train_end="1971-06-30",
    )
    assert alpha.to_numpy().min() >= 0.0
    assert alpha.to_numpy().max() <= 1.0
    assert np.isfinite(alpha.to_numpy()).all()
    assert (counts[[1, 3]] > 0).all().all()


def test_equal_weighted_strategy_applies_decision_one_month_later():
    index = pd.date_range("2020-01-31", periods=3, freq="ME")
    positions = pd.DataFrame(
        {"A": [1.0, 1.0, -1.0], "B": [-1.0, 1.0, 1.0]},
        index=index,
    )
    returns = pd.DataFrame(
        {"A": [0.0, 0.10, 0.20], "B": [0.0, 0.20, 0.10]},
        index=index,
    )
    result = equal_weighted_excess_return(positions, returns)
    assert np.isnan(result.iloc[0])
    assert np.isclose(result.iloc[1], -0.05)
    assert np.isclose(result.iloc[2], 0.15)


def test_published_table_eighteen_rows_and_average_are_consistent():
    assert len(PAPER_TABLE8) == 18
    assert set(STRATEGIES) == {"TSM_2state", "OPT_2state", "DSM_4state", "OPT_4state"}
    matrix = np.asarray(list(PAPER_TABLE8.values()), dtype=float)
    expected = np.array(
        [
            PAPER_AVERAGE["TSM_2state"],
            PAPER_AVERAGE["OPT_2state"],
            PAPER_AVERAGE["DIF_2state"],
            PAPER_AVERAGE["DSM_4state"],
            PAPER_AVERAGE["OPT_4state"],
            PAPER_AVERAGE["DIF_4state"],
        ]
    )
    assert np.allclose(matrix.mean(axis=0), expected, atol=0.001)


def test_18_dataset_slow_regime_signal_uses_arithmetic_sum():
    index = pd.date_range("2000-01-31", periods=12, freq="ME")
    values = pd.Series([0.20, -0.18] * 6, index=index)
    returns = pd.DataFrame({"asset": values})
    slow, _, regimes2, _ = classify_asset_regimes(returns)
    assert values.sum() > 0.0
    assert (1.0 + values).prod() - 1.0 < 0.0
    assert slow.loc[index[-1], "asset"] == 1.0
    assert regimes2.loc[index[-1], "asset"] == 0.0


def test_637_table8_sharpe_uses_total_return_volatility():
    index = pd.date_range("2000-01-31", periods=6, freq="ME")
    excess = pd.Series([0.01, -0.02, 0.015, 0.005, -0.01, 0.02], index=index)
    risk_free = pd.Series([0.0, 0.01, 0.02, 0.015, 0.005, 0.0], index=index)
    total = excess + risk_free
    expected = excess.mean() * np.sqrt(12.0) / total.std(ddof=1)
    observed = annualized_sharpe(excess, total)
    assert np.isclose(observed, expected)
    assert not np.isclose(observed, annualized_sharpe(excess))


def test_per_asset_sharpe_diagnostic_is_distinct_from_portfolio_aggregation():
    index = pd.date_range("1997-12-31", periods=7, freq="ME")
    positions = {
        "TSM_2state": pd.DataFrame(
            {"A": np.ones(7), "B": np.zeros(7)}, index=index
        )
    }
    excess = pd.DataFrame(
        {
            "A": [0.01, 0.02, -0.01, 0.015, 0.005, -0.02, 0.01],
            "B": [0.03, -0.01, 0.02, -0.02, 0.01, 0.015, -0.01],
        },
        index=index,
    )
    rf = pd.Series(
        [0.001, 0.002, 0.0015, 0.001, 0.0025, 0.001, 0.0015],
        index=index,
    )
    result = per_asset_sharpe_ratios(
        positions, excess, rf,
        oos_start="1998-01-31", oos_end="1998-06-30",
    )
    expected_a_excess = excess.loc["1998-01-31":"1998-06-30", "A"]
    expected_a_total = expected_a_excess + rf.loc["1998-01-31":"1998-06-30"]
    expected_a = expected_a_excess.mean() * np.sqrt(12.0) / expected_a_total.std(ddof=1)
    assert np.isclose(result.loc["A", "TSM_2state"], expected_a)
    assert np.isclose(result.loc["B", "TSM_2state"], 0.0)
