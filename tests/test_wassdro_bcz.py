import numpy as np
import pytest

from research.sandbox.sandbox_strategy_wassdro_bcz import solve_bcz_weights


def test_bcz_weights_are_long_only_and_fully_invested():
    mean = np.array([0.10, 0.07, 0.05, 0.03])
    cov = np.array([
        [0.040, 0.008, 0.004, 0.002],
        [0.008, 0.025, 0.006, 0.003],
        [0.004, 0.006, 0.018, 0.004],
        [0.002, 0.003, 0.004, 0.010],
    ])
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
        solve_bcz_weights(mu, np.array([[1.0, 2.0], [2.0, 1.0]]),
                          delta=0.0, alpha_bar=0.01)


def test_bcz_raises_instead_of_relaxing_infeasible_return_floor():
    mu = np.array([0.01, 0.02])
    cov = np.eye(2) * 0.01
    with pytest.raises(RuntimeError):
        solve_bcz_weights(mu, cov, delta=0.1, alpha_bar=0.50)
