"""Focused tests for the sandbox Yeh HMM port; not part of production CI."""

import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_yeh_hmm import (
    _blend_regime_moments,
    _build_daily_execution,
    _last_trading_month_ends,
    _mean_variance_weights,
    _monthly_inputs,
    _yeh_forward_filter,
    _yeh_smoothed_probs,
)


def test_month_ends_are_actual_last_observations():
    idx = pd.to_datetime(
        [
            "2024-01-30",
            "2024-01-31",
            "2024-02-28",
            "2024-03-27",
            "2024-03-28",
        ]
    )
    got = _last_trading_month_ends(idx)
    assert list(got) == list(pd.to_datetime(["2024-01-31", "2024-02-28", "2024-03-28"]))


def test_mixture_covariance_includes_between_regime_dispersion():
    means = np.array([[0.10], [-0.10]])
    covs = np.array([[[0.01]], [[0.01]]])
    mu, cov = _blend_regime_moments(means, covs, np.array([0.5, 0.5]))
    assert mu[0] == pytest.approx(0.0)
    assert cov[0, 0] == pytest.approx(0.02)


def test_mean_variance_weights_are_feasible():
    w = _mean_variance_weights(
        np.array([0.10, 0.04, 0.06]),
        np.array([[0.04, 0.01, 0.00], [0.01, 0.02, 0.00], [0.00, 0.00, 0.03]]),
        risk_aversion=6.0,
        w_cap=0.70,
    )
    assert w.sum() == pytest.approx(1.0, abs=1e-6)
    assert np.all(w >= -1e-8)
    assert np.all(w <= 0.70 + 1e-6)


def test_monthly_features_use_last_trading_day_index():
    dates = pd.bdate_range("2023-01-02", "2023-04-28")
    n = len(dates)
    prices = pd.DataFrame(
        {
            "SPY": 100 * np.exp(np.arange(n) * 0.0002),
            "TLT": 100 * np.exp(np.arange(n) * 0.0001),
            "GLD": 100 * np.exp(np.arange(n) * 0.00015),
        },
        index=dates,
    )
    macro = pd.DataFrame(
        {
            "^VIX": 20.0,
            "^TNX": 4.0,
            "^IRX": 3.0,
        },
        index=dates,
    )
    returns, features, _ = _monthly_inputs(prices, macro)
    expected = pd.to_datetime(
        ["2023-02-28", "2023-03-31", "2023-04-28"]
    )
    assert list(returns.index) == list(expected)
    assert list(features.index) == list(expected)
    assert (features["term"] == 1.0).all()


def test_monthly_features_survive_missing_macro_daily_rows():
    dates = pd.bdate_range("2023-01-02", "2023-04-28")
    n = len(dates)
    prices = pd.DataFrame(
        {
            "SPY": 100 * np.exp(np.arange(n) * 0.0002),
            "TLT": 100 * np.exp(np.arange(n) * 0.0001),
            "GLD": 100 * np.exp(np.arange(n) * 0.00015),
        },
        index=dates,
    )
    macro = pd.DataFrame(
        {
            "^VIX": 20.0,
            "^TNX": 4.0,
            "^IRX": 3.0,
        },
        index=dates,
    )
    macro.loc[dates[:6], ["^TNX", "^IRX"]] = np.nan
    returns, features, _ = _monthly_inputs(prices, macro)
    assert len(returns) == 3
    assert len(features) == 3
    assert np.isfinite(features.to_numpy()).all()


def test_reference_filtered_and_smoothed_probabilities_are_normalized():
    x = np.array([[-0.8], [-0.4], [0.5], [0.9]], dtype=float)
    pi = np.array([0.5, 0.5])
    transition = np.array([[0.9, 0.1], [0.1, 0.9]])
    means = np.array([[-0.5], [0.5]])
    covs = np.array([[[0.4]], [[0.4]]])
    filtered = _yeh_forward_filter(x, pi, transition, means, covs)
    smoothed = _yeh_smoothed_probs(x, pi, transition, means, covs)
    assert filtered.shape == (4, 2)
    assert smoothed.shape == (4, 2)
    assert np.all(filtered >= 0.0)
    assert np.all(smoothed >= 0.0)
    assert np.allclose(filtered.sum(axis=1), 1.0)
    assert np.allclose(smoothed.sum(axis=1), 1.0)
    # Filtering must be causal: appending future observations cannot change
    # the posterior already assigned to the final observation in this prefix.
    prefix = _yeh_forward_filter(x[:3], pi, transition, means, covs)
    assert np.allclose(prefix[-1], filtered[2], atol=1e-12)


def test_daily_weights_drift_and_fees_only_follow_monthly_rebalances():
    dates = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
    prices = pd.DataFrame(
        {
            "SPY": [100.0, 110.0, 110.0, 121.0],
            "TLT": [100.0, 100.0, 100.0, 100.0],
            "GLD": [100.0, 100.0, 100.0, 100.0],
        },
        index=dates,
    )
    macro = pd.DataFrame(
        {"^IRX": 0.0},
        index=dates,
    )
    targets = pd.DataFrame(
        [[0.5, 0.3, 0.2, 0.0], [0.4, 0.4, 0.2, 0.0]],
        index=pd.to_datetime(["2024-01-02", "2024-01-04"]),
        columns=["SPY", "TLT", "GLD", "_CASH"],
    )
    X, B, fees = _build_daily_execution(prices, macro, targets, cost_bps=10.0)

    assert B.loc["2024-01-03", "SPY"] > 0.5  # SPY outperformed; no daily reset
    assert np.allclose(B.loc["2024-01-04"].to_numpy(), targets.iloc[1].to_numpy())
    assert fees.loc["2024-01-03"].sum() == pytest.approx(0.001)  # initial entry
    assert fees.loc["2024-01-04"].sum() == pytest.approx(0.0)  # no trade today
    assert fees.loc["2024-01-05"].sum() > 0.0  # monthly rebalance cost
    assert np.allclose(B.sum(axis=1).to_numpy(), 1.0)
