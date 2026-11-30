import numpy as np
import pandas as pd
import pytest

from research.sandbox.validate_wassdro_bcz import _rebalance_turnover
from research.sandbox.wassdro_bcz_core import (
    calibrate_bcz_rwpi,
    select_top_momentum_assets,
    solve_bcz_weights,
)


def test_bcz_weights_are_long_only_and_fully_invested():
    mean = np.array([0.10, 0.07, 0.05, 0.03])
    cov = np.array(
        [
            [0.040, 0.008, 0.004, 0.002],
            [0.008, 0.025, 0.006, 0.003],
            [0.004, 0.006, 0.018, 0.004],
            [0.002, 0.003, 0.004, 0.010],
        ]
    )
    w = solve_bcz_weights(mean, cov, delta=1e-4, alpha_bar=0.02)
    assert np.isfinite(w).all()
    assert w.min() >= -1e-8
    assert w.sum() == pytest.approx(1.0, abs=1e-7)
    assert mean @ w >= 0.02 + 0.01 * np.linalg.norm(w) - 1e-7


def test_bcz_zero_delta_is_classical_target_variance_problem():
    mean = np.array([0.12, 0.08, 0.06])
    cov = np.diag([0.04, 0.02, 0.01])
    w = solve_bcz_weights(mean, cov, delta=0.0, alpha_bar=0.04)
    assert w.min() >= -1e-8
    assert w.sum() == pytest.approx(1.0, abs=1e-7)
    assert mean @ w >= 0.04 - 1e-7


def test_bcz_rejects_negative_delta_and_non_psd_covariance():
    mu = np.array([0.1, 0.08])
    with pytest.raises(ValueError, match="delta"):
        solve_bcz_weights(mu, np.eye(2), delta=-1e-3, alpha_bar=0.01)
    with pytest.raises(ValueError, match="not PSD"):
        solve_bcz_weights(
            mu, np.array([[1.0, 2.0], [2.0, 1.0]]), delta=0.0, alpha_bar=0.01
        )


def test_bcz_raises_instead_of_relaxing_infeasible_return_floor():
    mu = np.array([0.01, 0.02])
    cov = np.eye(2) * 0.01
    with pytest.raises(RuntimeError):
        solve_bcz_weights(mu, cov, delta=0.1, alpha_bar=0.50)


def test_rwpi_calibration_returns_positive_radius_and_finite_target():
    rng = np.random.default_rng(8)
    mean = np.array([0.009, 0.008, 0.007, 0.006])
    covariance = np.array(
        [
            [0.020, 0.003, 0.002, 0.001],
            [0.003, 0.015, 0.004, 0.002],
            [0.002, 0.004, 0.012, 0.003],
            [0.001, 0.002, 0.003, 0.010],
        ]
    )
    returns = rng.multivariate_normal(mean, covariance, size=240)
    result = calibrate_bcz_rwpi(
        returns,
        target_return=0.0065,
        confidence=0.95,
        simulations=3000,
        seed=17,
    )
    assert result["delta"] > 0
    assert result["v0"] > 1.0
    assert result["alpha_bar"] < (
        0.0065 - np.sqrt(result["delta"]) * np.linalg.norm(result["classical_weights"])
    )
    assert np.isfinite(result["alpha_bar"])
    assert np.isfinite(result["lambda_1"])
    assert len(result["classical_weights"]) == 4
    assert result["classical_weights"].sum() == pytest.approx(1.0, abs=1e-6)


def test_rwpi_rejects_infeasible_classical_target_return():
    rng = np.random.default_rng(21)
    returns = rng.normal(0.002, 0.01, size=(180, 4))
    with pytest.raises(RuntimeError, match="infeasible"):
        calibrate_bcz_rwpi(
            returns, target_return=0.50, confidence=0.95, simulations=3000
        )


def test_top_momentum_selector_uses_only_prior_months():
    dates = pd.date_range("2020-01-31", periods=14, freq="ME")
    prices = pd.DataFrame(
        {
            "A": np.linspace(100.0, 200.0, 13).tolist() + [999.0],
            "B": np.linspace(100.0, 120.0, 13).tolist() + [1.0],
            "C": np.linspace(100.0, 90.0, 13).tolist() + [500.0],
        },
        index=dates,
    )
    selected = select_top_momentum_assets(prices, decision_position=13, top_n=2)
    assert selected == ["A", "B"]
    prices.iloc[13] = [1.0, 1000.0, 2000.0]
    assert select_top_momentum_assets(prices, 13, 2) == selected
    assert select_top_momentum_assets(prices, 12, 2) == []


def test_transaction_cost_turnover_is_charged_only_on_rebalance_dates():
    dates = pd.date_range("2024-01-01", periods=4, freq="D")
    targets = pd.DataFrame(
        [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]],
        index=dates,
        columns=["A", "B"],
    )
    returns = pd.DataFrame(
        [[0.0, 0.0], [0.10, 0.0], [0.0, 0.0], [0.0, 0.05]],
        index=dates,
        columns=["A", "B"],
    )
    gross_returns, turnover = _rebalance_turnover(targets, returns)
    assert gross_returns.iloc[1] == pytest.approx(0.10)
    assert turnover.tolist() == pytest.approx([1.0, 0.0, 1.0, 0.0])
