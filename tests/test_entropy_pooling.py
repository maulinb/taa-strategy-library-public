"""Focused math and timing tests for the Meucci entropy-pooling sandbox."""

import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_entropy_pooling import (
    EntropyPooling,
    entropy_pooling,
    max_sharpe_weights,
    posterior_moments,
)


def test_no_view_returns_prior_exactly():
    scenarios = np.array([[-0.1, 0.0], [0.0, 0.1], [0.1, -0.1], [0.2, 0.2]])
    prior = np.array([0.1, 0.2, 0.3, 0.4])
    posterior, diag = entropy_pooling(scenarios, prior=prior)
    assert np.allclose(posterior, prior / prior.sum())
    assert diag["kl_divergence"] == pytest.approx(0.0)


def test_entropy_pooling_satisfies_inequality_view_with_minimal_kl():
    scenarios = np.array([[-0.10], [-0.02], [0.03], [0.12], [0.20]])
    posterior, diag = entropy_pooling(
        scenarios,
        view_matrix=np.array([[1.0]]),
        view_lower=np.array([0.06]),
    )
    assert posterior.sum() == pytest.approx(1.0)
    assert np.all(posterior > 0)
    assert posterior @ scenarios[:, 0] >= 0.06 - 5e-7
    assert diag["kl_divergence"] > 0


def test_entropy_pooling_rejects_invalid_and_infeasible_views():
    scenarios = np.array([[-0.1], [0.0], [0.1]])
    with pytest.raises(ValueError, match="view_matrix"):
        entropy_pooling(scenarios, view_matrix=np.ones((1, 2)), view_lower=np.array([0.0]))
    with pytest.raises(ValueError, match="failed|violating"):
        entropy_pooling(scenarios, view_matrix=np.ones((1, 1)), view_lower=np.array([1.0]))


def test_posterior_moments_match_weighted_calculation():
    x = np.array([[0.0, 1.0], [1.0, 3.0], [2.0, 2.0]])
    p = np.array([0.2, 0.3, 0.5])
    mu, cov = posterior_moments(x, p)
    expected_mu = p @ x
    centered = x - expected_mu
    expected_cov = (centered * p[:, None]).T @ centered
    assert np.allclose(mu, expected_mu)
    assert np.allclose(cov, expected_cov)


def test_max_sharpe_weights_are_long_only_fully_invested_and_capped():
    w = max_sharpe_weights(
        np.array([0.08, 0.05, 0.03]),
        np.array([[0.04, 0.01, 0.00], [0.01, 0.03, 0.00], [0.00, 0.00, 0.02]]),
        max_weight=0.60,
    )
    assert w.sum() == pytest.approx(1.0, abs=1e-7)
    assert np.all(w >= -1e-9)
    assert np.all(w <= 0.60 + 1e-7)


def test_strategy_rebalances_only_at_actual_month_end():
    dates = pd.bdate_range("2020-01-02", "2022-12-30")
    n = len(dates)
    prices = pd.DataFrame(
        {
            "SPY": 100 * np.exp(np.arange(n) * 0.0004),
            "QQQ": 100 * np.exp(np.arange(n) * 0.0005),
            "IEF": 100 * np.exp(np.arange(n) * 0.0001),
            "GLD": 100 * np.exp(np.arange(n) * 0.0002),
            "DBC": 100 * np.exp(np.arange(n) * 0.00015),
            "BIL": 100 * np.exp(np.arange(n) * 0.00002),
        },
        index=dates,
    )
    algo = EntropyPooling(mode="ep_prior", lookback=12, max_weight=0.60)
    algo.compute_validity_dates(prices)
    algo.init_step(prices)
    last = algo.init_weights(prices.columns)
    before_month_end = prices.loc[:"2021-01-28"]
    unchanged = algo.step(before_month_end.iloc[-1], last, before_month_end)
    assert np.allclose(unchanged.to_numpy(), last.to_numpy())
    month_end = prices.loc[:"2021-01-29"]
    changed = algo.step(month_end.iloc[-1], last, month_end)
    assert changed.sum() == pytest.approx(1.0, abs=1e-6)
    assert np.all(changed.to_numpy() >= -1e-9)
