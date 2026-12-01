#!/usr/bin/env python3
"""Numerical tests for the Braga-Riso-Zoia kurtosis optimizer primitives."""
import numpy as np
from research.sandbox.kurtosis_allocation import (
    minimum_risk_weights, portfolio_risk,
    risk_contribution_error, risk_parity_weights, standard_pgp_weights,
    modified_pgp_weights,
)


def _panel(seed=21, n_obs=360, n_assets=6):
    rng = np.random.default_rng(seed)
    common = rng.standard_t(df=6, size=(n_obs, 1))
    idio = rng.standard_t(df=7, size=(n_obs, n_assets))
    scales = np.linspace(0.006, 0.025, n_assets)
    return common * 0.004 + idio * scales


def test_fourth_moment_gradient_and_euler_homogeneity():
    x = _panel()
    w = np.array([0.31, 0.24, 0.18, 0.13, 0.09, 0.05])
    m = portfolio_risk(x, w, lam=0.0)
    assert np.isclose(m["rc_fourth_root"].sum(), m["fourth_root_moment"],
                      rtol=1e-9, atol=1e-10)
    eps = 1e-6
    for i in range(len(w)):
        wp, wm = w.copy(), w.copy()
        wp[i] += eps
        wm[i] -= eps
        rp = portfolio_risk(x, wp, 0.0)["fourth_root_moment"]
        rm = portfolio_risk(x, wm, 0.0)["fourth_root_moment"]
        numeric = (rp-rm)/(2*eps)
        analytic = m["rc_fourth_root"][i]/w[i]
        assert np.isclose(analytic, numeric, rtol=2e-5, atol=1e-7)


def test_minimum_kurtosis_feasible_and_no_worse_than_equal_weight():
    x = _panel()
    w = minimum_risk_weights(x, risk="fourth", n_random_starts=5)
    ew = np.full(x.shape[1], 1.0/x.shape[1])
    assert np.all(w >= -1e-10) and np.isclose(w.sum(), 1.0, atol=1e-8)
    assert portfolio_risk(x, w, 0.0)["fourth_root_moment"] <= (
        portfolio_risk(x, ew, 0.0)["fourth_root_moment"] + 1e-8)


def test_kurtosis_risk_parity_equalizes_euler_contributions():
    x = _panel()
    w = risk_parity_weights(x, risk="fourth", n_random_starts=12)
    assert np.all(w >= 0.0) and np.isclose(w.sum(), 1.0, atol=1e-8)
    assert risk_contribution_error(x, w, "fourth") < 2e-4


def test_mixed_risk_parity_equalizes_blended_contributions():
    x = _panel()
    for lam in (0.25, 0.50, 0.75):
        w = risk_parity_weights(x, risk="mixed", lam=lam, n_random_starts=12)
        assert np.all(w >= 0.0) and np.isclose(w.sum(), 1.0, atol=1e-8)
        assert risk_contribution_error(x, w, "mixed", lam) < 2e-4


def test_mixed_risk_homogeneous_euler_identity():
    x = _panel()
    w = np.full(x.shape[1], 1.0/x.shape[1])
    m = portfolio_risk(x, w, lam=0.5)
    assert np.isclose(m["rc_mixed"].sum(), m["mixed_risk"],
                      rtol=1e-9, atol=1e-10)


def test_standard_pgp_returns_feasible_weights_for_paper_preferences():
    x = _panel(n_obs=180, n_assets=4)
    for lam in (0.25, 0.50, 0.75):
        w = standard_pgp_weights(x, lam=lam, n_random_starts=3, maxiter=1000)
        assert np.all(np.isfinite(w))
        assert np.all(w >= -1e-10)
        assert np.isclose(w.sum(), 1.0, atol=1e-8)


if __name__ == "__main__":
    for fn in (test_fourth_moment_gradient_and_euler_homogeneity,
               test_minimum_kurtosis_feasible_and_no_worse_than_equal_weight,
               test_kurtosis_risk_parity_equalizes_euler_contributions,
               test_mixed_risk_parity_equalizes_blended_contributions,
               test_mixed_risk_homogeneous_euler_identity,
               test_standard_pgp_returns_feasible_weights_for_paper_preferences):
        fn()
        print("PASS:", fn.__name__)


def test_modified_pgp_returns_feasible_weights_for_paper_preferences():
    x = _panel(n_obs=180, n_assets=4)
    for lam in (0.25, 0.50, 0.75):
        w = modified_pgp_weights(x, lam=lam, n_random_starts=3, maxiter=1200)
        assert np.all(np.isfinite(w))
        assert np.all(w >= -1e-10)
        assert np.isclose(w.sum(), 1.0, atol=1e-8)


def test_modified_pgp_endpoints_recover_component_risk_parity():
    x = _panel(n_obs=180, n_assets=4)
    w_vol = modified_pgp_weights(x, lam=1.0, n_random_starts=3, maxiter=1200)
    w_fourth = modified_pgp_weights(x, lam=0.0, n_random_starts=3, maxiter=1200)
    target_vol = risk_parity_weights(x, risk="volatility", n_random_starts=3)
    target_fourth = risk_parity_weights(x, risk="fourth", n_random_starts=3)
    np.testing.assert_allclose(w_vol, target_vol, atol=2e-3, rtol=2e-3)
    np.testing.assert_allclose(w_fourth, target_fourth, atol=2e-3, rtol=2e-3)
