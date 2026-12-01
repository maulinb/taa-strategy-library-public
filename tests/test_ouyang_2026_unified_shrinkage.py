import numpy as np
import pandas as pd
import pytest

import research.sandbox.ouyang_2026_unified_shrinkage_algo as ouyang_algo
from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
    PAPER_OOS_START,
    _apply_costs,
    load_returns,
    paper_turnover,
    turnover_for_holding_returns,
)
from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import (
    rolling_equal_weight_benchmark,
)
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    _covariance_objective,
    _lambda_components,
    rolling_unified_shrinkage_weights,
    unified_shrinkage_weights,
)


def _returns(seed=17, t=100, n=6):
    rng = np.random.default_rng(seed)
    factor = rng.normal(0.002, 0.025, size=(t, 1))
    noise = rng.normal(0.0, 0.035, size=(t, n))
    beta = np.linspace(0.5, 1.2, n)[None, :]
    values = factor @ beta + noise + np.linspace(0.0005, 0.003, n)
    return pd.DataFrame(
        values,
        index=pd.date_range("2000-01-31", periods=t, freq="ME"),
        columns=[f"A{i}" for i in range(n)],
    )


def test_m_and_k_match_paper_equations_26_to_31():
    x = _returns(t=120, n=8)
    mu = x.mean().to_numpy()
    sigma = x.cov().to_numpy()
    n, t, lam = len(mu), len(x), 0.002
    one = np.ones(n)
    a_inv = np.linalg.inv(sigma + lam * np.eye(n))
    zeta = np.trace(sigma @ a_inv) / t
    correction = 1.0 - zeta
    m_expected = np.array([mu @ a_inv @ mu - zeta / correction, one @ a_inv @ mu, one @ mu / n])
    k_expected = np.array(
        [
            [
                mu @ a_inv @ sigma @ a_inv @ mu / correction**2,
                one @ a_inv @ sigma @ a_inv @ mu / correction**2,
                one @ sigma @ a_inv @ mu / (n * correction),
            ],
            [
                one @ a_inv @ sigma @ a_inv @ mu / correction**2,
                one @ a_inv @ sigma @ a_inv @ one / correction**2,
                one @ sigma @ a_inv @ one / (n * correction),
            ],
            [
                one @ sigma @ a_inv @ mu / (n * correction),
                one @ sigma @ a_inv @ one / (n * correction),
                one @ sigma @ one / n**2,
            ],
        ]
    )
    m, k, got_zeta = _lambda_components(mu, sigma, lam, t)
    np.testing.assert_allclose(m, m_expected, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(k, k_expected, rtol=1e-10, atol=1e-12)
    assert got_zeta == pytest.approx(zeta, rel=1e-12)


def test_unified_component_moments_are_finite_and_symmetric():
    x = _returns(t=120, n=8)
    mu = x.mean().to_numpy()
    sigma = x.cov().to_numpy()
    m, k, zeta = _lambda_components(mu, sigma, 0.002, len(x))
    assert m.shape == (3,)
    assert k.shape == (3, 3)
    np.testing.assert_allclose(k, k.T, atol=1e-12)
    assert np.isfinite(m).all() and np.isfinite(k).all()
    assert 0 <= zeta < 1


@pytest.mark.parametrize(
    "method",
    [
        "mean",
        "weight",
        "covariance",
        "unified",
        "unified_raw",
        "unified_cov",
        "unified_cov_raw",
    ],
)
def test_feasible_rules_return_finite_weights_at_target_vol(method):
    x = _returns(t=120, n=8)
    weights, diagnostics = unified_shrinkage_weights(x, method=method, target_volatility=0.04, return_diagnostics=True)
    assert list(weights.index) == list(x.columns)
    assert np.isfinite(weights.to_numpy()).all()
    if method in {"mean", "weight"}:
        assert diagnostics["lambda_1"] == 0.0
        assert diagnostics["lambda_1_lower_bound"] == 0.0
        assert diagnostics["lambda_1_upper_bound"] == 0.0
    else:
        assert diagnostics["lambda_1"] > 0
        assert diagnostics["lambda_1_upper_bound"] == pytest.approx(0.01)
        average_variance = float(np.trace(x.cov().to_numpy()) / x.shape[1])
        expected_lower = max(average_variance * 1e-7, 1e-6)
        assert diagnostics["lambda_1_lower_bound"] == pytest.approx(expected_lower)
    assert diagnostics["estimated_volatility"] == pytest.approx(0.04, rel=1e-8)


def test_projected_unified_cov_has_nonnegative_mean_and_weight_shrinkage():
    x = _returns(t=120, n=8)
    _, diagnostics = unified_shrinkage_weights(x, method="unified_cov", target_volatility=None, return_diagnostics=True)
    assert diagnostics["lambda_2"] >= 0
    assert diagnostics["lambda_3"] >= 0


def test_raw_unified_cov_preserves_unrestricted_parameters():
    x = _returns(t=120, n=8)
    _, diagnostics = unified_shrinkage_weights(
        x, method="unified_cov_raw", target_volatility=None, return_diagnostics=True
    )
    assert np.isfinite([diagnostics["lambda_2"], diagnostics["lambda_3"]]).all()


def test_covariance_and_unified_cov_work_when_assets_exceed_observations():
    x = _returns(t=24, n=32)
    weights, diagnostics = unified_shrinkage_weights(
        x, method="unified_cov", target_volatility=0.04, return_diagnostics=True
    )
    assert diagnostics["n_over_t"] > 1
    expected_lower = max(float(np.trace(x.cov().to_numpy()) / x.shape[1]) * 1e-2, 1e-3)
    assert diagnostics["lambda_1_lower_bound"] == pytest.approx(expected_lower)
    assert diagnostics["lambda_1_upper_bound"] == pytest.approx(0.01)
    assert np.isfinite(weights.to_numpy()).all()
    assert diagnostics["estimated_volatility"] == pytest.approx(0.04, rel=1e-8)
    assert diagnostics["gross_exposure"] < 50


def test_rolling_weights_use_only_trailing_window_and_are_decision_date_weights():
    x = _returns(t=70, n=5)
    weights = rolling_unified_shrinkage_weights(x, window=40, method="covariance", target_volatility=0.04)
    assert len(weights) == 31
    assert weights.index[0] == x.index[39]
    changed_future = x.copy()
    changed_future.iloc[50:] += 0.5
    weights_changed = rolling_unified_shrinkage_weights(
        changed_future, window=40, method="covariance", target_volatility=0.04
    )
    pd.testing.assert_frame_equal(weights.iloc[:11], weights_changed.iloc[:11])


def test_mean_and_weight_shrinkage_lambdas_match_equations_23_and_25():
    x = _returns(t=120, n=8)
    mu = x.mean().to_numpy()
    sigma = x.cov().to_numpy()
    n, t = x.shape[1], x.shape[0]
    eta = n / t
    one = np.ones(n)
    sigma_inv_mu = np.linalg.solve(sigma, mu)
    sigma_inv_one = np.linalg.solve(sigma, one)
    mu_g = float(one @ sigma_inv_mu / (one @ sigma_inv_one))
    psi2 = float((1.0 - eta) * (mu - mu_g * one) @ np.linalg.solve(sigma, mu - mu_g * one) - eta)
    expected_mean = eta * mu_g / psi2
    theta2 = float((1.0 - eta) * (mu @ sigma_inv_mu) - eta)
    one_mu = float(one @ mu)
    one_sigma_one = float(one @ sigma @ one)
    expected_weight = n * eta * (theta2 * one_mu + one_mu) / ((1.0 - eta) * theta2 * one_sigma_one - one_mu**2)
    _, mean_diag = unified_shrinkage_weights(x, method="mean", target_volatility=None, return_diagnostics=True)
    _, weight_diag = unified_shrinkage_weights(x, method="weight", target_volatility=None, return_diagnostics=True)
    assert mean_diag["lambda_2"] == pytest.approx(expected_mean, rel=1e-10, abs=1e-12)
    assert weight_diag["lambda_3"] == pytest.approx(expected_weight, rel=1e-10, abs=1e-12)


@pytest.mark.parametrize("method", ["mean", "weight"])
def test_one_channel_mean_and_weight_rules_require_n_less_than_t(method):
    x = _returns(t=24, n=32)
    with pytest.raises(ValueError, match="requires N < T"):
        unified_shrinkage_weights(x, method=method, target_volatility=None)


def test_common_min_history_starts_each_window_at_same_oos_date():
    x = _returns(t=70, n=5)
    weights = rolling_unified_shrinkage_weights(
        x, window=40, min_history=60, method="covariance", target_volatility=0.04
    )
    assert len(weights) == 11
    assert weights.index[0] == x.index[59]


def test_rolling_weights_can_enforce_paper_common_warmup():
    x = _returns(t=70, n=5)
    weights = rolling_unified_shrinkage_weights(
        x, window=40, method="covariance", target_volatility=0.04, min_history=50
    )
    assert len(weights) == 21
    assert weights.index[0] == x.index[49]


def test_turnover_accounts_for_weight_drift_before_rebalance():
    dates = pd.date_range("2020-01-31", periods=2, freq="ME")
    total = pd.DataFrame({"A": [0.10, 0.0], "B": [0.0, 0.0]}, index=dates)
    rf = pd.Series([0.0, 0.0], index=dates)
    excess = total.sub(rf, axis=0)
    weights = pd.DataFrame(
        [[1.0, 0.0], [0.5, 0.5]],
        index=dates,
        columns=["A", "B"],
    )
    turnover = paper_turnover(total, excess, weights, rf)
    assert turnover.iloc[0] == pytest.approx(1.0)
    assert turnover.iloc[1] == pytest.approx(1.0)


def test_transaction_cost_is_charged_in_month_after_decision():
    decision_dates = pd.date_range("2020-01-31", periods=2, freq="ME")
    holding_dates = pd.date_range("2020-02-29", periods=2, freq="ME")
    turnover = pd.Series([1.0, 2.0], index=decision_dates)
    gross = pd.Series([0.01, 0.02], index=holding_dates)
    net, costs = _apply_costs(gross, turnover, 10)
    assert costs.iloc[0] == pytest.approx(0.001)
    assert costs.iloc[1] == pytest.approx(0.002)
    assert net.iloc[0] == pytest.approx(0.009)
    assert net.iloc[1] == pytest.approx(0.018)


def test_rejects_invalid_data_and_method():
    x = _returns(t=30, n=4)
    with pytest.raises(ValueError, match="finite"):
        unified_shrinkage_weights(x.assign(A0=np.nan), method="covariance")
    with pytest.raises(ValueError, match="method"):
        unified_shrinkage_weights(x, method="invented")
    with pytest.raises(ValueError, match="window"):
        rolling_unified_shrinkage_weights(x, window=31)


@pytest.mark.parametrize("method", ["unified", "unified_raw"])
def test_unified_covariance_objective_diagnostic_uses_selected_lambda(method):
    x = _returns(t=120, n=8)
    _, diagnostics = unified_shrinkage_weights(x, method=method, target_volatility=None, return_diagnostics=True)
    expected = _covariance_objective(
        x.mean().to_numpy(),
        x.cov().to_numpy(),
        diagnostics["lambda_1"],
        len(x),
    )
    assert diagnostics["covariance_objective"] == pytest.approx(expected, rel=1e-10, abs=1e-12)


def test_turnover_drift_includes_residual_risk_free_sleeve():
    dates = pd.date_range("2021-01-31", periods=2, freq="ME")
    total = pd.DataFrame({"A": [0.0, 0.10], "B": [0.0, -0.05]}, index=dates)
    rf = pd.Series([0.0, 0.01], index=dates)
    excess = total.sub(rf, axis=0)
    prior = np.array([0.60, 0.20])
    portfolio_return = 0.01 + float(prior @ excess.loc[dates[1]].to_numpy())
    drifted = prior * (1.0 + total.loc[dates[1]].to_numpy()) / (1.0 + portfolio_return)
    weights = pd.DataFrame([prior, drifted], index=dates, columns=["A", "B"])

    turnover = paper_turnover(total, excess, weights, rf)

    assert turnover.iloc[0] == pytest.approx(0.80)
    assert turnover.iloc[1] == pytest.approx(0.0, abs=1e-12)


def test_equal_weight_benchmark_is_volatility_targeted_and_causal():
    x = _returns(t=70, n=8)
    weights = rolling_equal_weight_benchmark(x, window=40, min_history=60, target_volatility=0.04)
    assert len(weights) == 11
    assert weights.index[0] == x.index[59]
    assert np.isfinite(weights.to_numpy()).all()
    assert (weights > 0).all().all()
    np.testing.assert_allclose(weights.iloc[0].to_numpy(), np.full(8, weights.iloc[0, 0]))
    changed_future = x.copy()
    changed_future.iloc[60:] += 0.5
    changed = rolling_equal_weight_benchmark(changed_future, window=40, min_history=60, target_volatility=0.04)
    pd.testing.assert_frame_equal(weights.iloc[:1], changed.iloc[:1])
    covariance = x.iloc[20:60].cov().to_numpy()
    actual_vol = float(np.sqrt(weights.iloc[0].to_numpy() @ covariance @ weights.iloc[0].to_numpy()))
    assert actual_vol == pytest.approx(0.04, rel=1e-10)


def test_international_archive_discovery_matches_region_and_construction():
    from data.pull_french_ouyang_2026_international import discover_archive

    html = """
    <table>
      <tr><td>European 32 portfolios</td><td><a href="ftp/Europe_32_Portfolios_ME_BE-ME_OP_2x4x4_TXT.zip">TXT</a></td></tr>
      <tr><td>Japanese 32 portfolios</td><td><a href="ftp/Japan_32_Portfolios_ME_INV(TA)_OP_2x4x4_TXT.zip">TXT</a></td></tr>
      <tr><td>European investment portfolios</td><td><a href="ftp/Europe_32_Portfolios_ME_INV(TA)_OP_2x4x4_TXT.zip">TXT</a></td></tr>
      <tr><td>Unrelated archive</td><td><a href="ftp/F-F_Research_Data_Factors_CSV.zip">CSV</a></td></tr>
    </table>
    """
    assert discover_archive("europe", "size_bm_op", html).endswith(
        "/ftp/Europe_32_Portfolios_ME_BE-ME_OP_2x4x4_TXT.zip"
    )
    assert discover_archive("japan", "size_op_inv", html).endswith(
        "/ftp/Japan_32_Portfolios_ME_INV(TA)_OP_2x4x4_TXT.zip"
    )
    assert discover_archive("europe", "size_op_inv", html).endswith(
        "/ftp/Europe_32_Portfolios_ME_INV(TA)_OP_2x4x4_TXT.zip"
    )
    with pytest.raises(RuntimeError, match="exactly one"):
        discover_archive("north_america", "size_bm_op", html)


def test_available_methods_respects_asset_dimension():
    from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import (
        available_methods_for_window,
    )

    assert len(available_methods_for_window(60, n_assets=100)) == 5
    assert len(available_methods_for_window(120, n_assets=100)) == 7
    assert len(available_methods_for_window(120, n_assets=128)) == 5
    assert len(available_methods_for_window(240, n_assets=128)) == 7


def test_international_rf_month_start_dates_normalize_to_month_end():
    from research.sandbox.run_ouyang_2026_unified_shrinkage_international_backtest import (
        month_end_index,
    )

    source = pd.DatetimeIndex(["1990-07-01", "1990-08-01", "1990-09-01"])
    normalized = month_end_index(source)
    assert normalized.equals(pd.DatetimeIndex(["1990-07-31", "1990-08-31", "1990-09-30"]))


def test_international_regional_labels_are_namespaced():
    from research.sandbox.run_ouyang_2026_unified_shrinkage_international_backtest import (
        namespace_regional_panels,
    )

    panels = [
        pd.DataFrame(
            np.zeros((2, 32)),
            index=pd.date_range("2000-01-31", periods=2, freq="ME"),
            columns=[f"P{i}" for i in range(32)],
        )
        for _ in range(4)
    ]
    combined = namespace_regional_panels(panels)
    assert combined.shape == (2, 128)
    assert combined.columns.is_unique
    assert combined.columns[0] == "europe__P0"
    assert combined.columns[32] == "japan__P0"


def test_international_replication_grid_has_168_feasible_cases():
    from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
        PAPER_COSTS_BPS,
        PAPER_WINDOWS,
    )
    from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import (
        available_methods_for_window,
    )

    cases_per_construction = sum(
        (len(available_methods_for_window(window, n_assets=128)) + 1) * len(PAPER_COSTS_BPS) for window in PAPER_WINDOWS
    )
    assert cases_per_construction == 84
    assert cases_per_construction * 2 == 168


def test_us_replication_grid_has_180_feasible_cases():
    from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
        DATASETS,
        PAPER_COSTS_BPS,
        PAPER_WINDOWS,
    )
    from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import (
        available_methods_for_window,
    )

    cases_per_dataset = sum(
        (len(available_methods_for_window(window)) + 1) * len(PAPER_COSTS_BPS) for window in PAPER_WINDOWS
    )
    assert cases_per_dataset == 90
    assert cases_per_dataset * len(DATASETS) == 180


@pytest.mark.parametrize("method", ["covariance", "unified", "unified_cov"])
def test_lambda1_bounds_are_configurable_and_reported_for_sensitivity(method):
    x = _returns(t=120, n=8)
    bounds = (0.002, 0.02)
    weights, diagnostics = unified_shrinkage_weights(
        x,
        method=method,
        target_volatility=0.04,
        lambda1_bounds=bounds,
        return_diagnostics=True,
    )
    assert np.isfinite(weights.to_numpy()).all()
    assert diagnostics["lambda_1_lower_bound"] == pytest.approx(bounds[0])
    assert diagnostics["lambda_1_upper_bound"] == pytest.approx(bounds[1])
    assert bounds[0] <= diagnostics["lambda_1"] <= bounds[1]
    assert diagnostics["estimated_volatility"] == pytest.approx(0.04, rel=1e-8)


@pytest.mark.parametrize("bounds", [(0.0, 0.01), (0.01, 0.01), (0.02, 0.01), (np.nan, 0.1)])
def test_lambda1_bounds_reject_invalid_sensitivity_domains(bounds):
    x = _returns(t=120, n=8)
    with pytest.raises(ValueError, match="lambda1_bounds"):
        unified_shrinkage_weights(x, method="unified_cov", lambda1_bounds=bounds)


def test_rolling_estimator_propagates_lambda1_sensitivity_domain():
    x = _returns(t=70, n=8)
    bounds = (0.002, 0.02)
    weights = rolling_unified_shrinkage_weights(
        x,
        window=40,
        min_history=60,
        method="unified_cov",
        target_volatility=0.04,
        lambda1_bounds=bounds,
    )
    assert len(weights) == 11
    assert np.isfinite(weights.to_numpy()).all()
    assert weights.index[0] == x.index[59]


@pytest.mark.parametrize("multipliers", [(2.0, 0.5), (0.1, 10.0)])
@pytest.mark.parametrize("method", ["covariance", "unified", "unified_cov"])
def test_scale_relative_lambda_bound_sensitivity_is_applied(method, multipliers):
    x = _returns(t=120, n=8)
    _, diagnostics = unified_shrinkage_weights(
        x,
        method=method,
        target_volatility=0.04,
        lambda1_bound_multipliers=multipliers,
        return_diagnostics=True,
    )
    average_variance = float(np.trace(x.cov().to_numpy()) / x.shape[1])
    base_lower = max(average_variance * 1e-7, 1e-6)
    assert diagnostics["lambda_1_lower_bound"] == pytest.approx(base_lower * multipliers[0])
    assert diagnostics["lambda_1_upper_bound"] == pytest.approx(0.01 * multipliers[1])
    assert diagnostics["lambda_1_lower_bound"] <= diagnostics["lambda_1"]
    assert diagnostics["lambda_1"] <= diagnostics["lambda_1_upper_bound"]


def test_lambda_bounds_cannot_mix_absolute_and_relative_overrides():
    x = _returns(t=120, n=8)
    with pytest.raises(ValueError, match="not both"):
        unified_shrinkage_weights(
            x,
            method="unified_cov",
            lambda1_bounds=(0.001, 0.02),
            lambda1_bound_multipliers=(0.5, 2.0),
        )


def test_rolling_estimator_uses_window_relative_lambda_bounds():
    x = _returns(t=70, n=8)
    weights = rolling_unified_shrinkage_weights(
        x,
        window=40,
        min_history=60,
        method="unified_cov",
        target_volatility=0.04,
        lambda1_bound_multipliers=(2.0, 0.5),
    )
    assert weights.shape == (11, 8)
    assert np.isfinite(weights.to_numpy()).all()


def test_size_bm_ingestion_trims_only_leading_incomplete_months():
    from data.pull_french_ouyang_2026 import _validate_and_trim_panel

    dates = pd.date_range("1926-07-31", periods=444, freq="ME")
    panel = pd.DataFrame(
        {"P1": np.linspace(0.001, 0.02, len(dates)), "P2": np.linspace(0.002, 0.03, len(dates))},
        index=dates,
    )
    panel.iloc[:204, 0] = np.nan

    trimmed = _validate_and_trim_panel(panel, "size_bm", "192607")

    assert trimmed.index[0] == pd.Timestamp("1943-07-31")
    assert len(trimmed.loc[:"1963-06-30"]) == 240
    assert not trimmed.isna().any().any()


def test_size_bm_ingestion_rejects_internal_missing_months():
    from data.pull_french_ouyang_2026 import _validate_and_trim_panel

    dates = pd.date_range("1926-07-31", periods=444, freq="ME")
    panel = pd.DataFrame({"P1": 0.01, "P2": 0.02}, index=dates)
    panel.iloc[:3, 0] = np.nan
    panel.iloc[20, 1] = np.nan

    with pytest.raises(RuntimeError, match="incomplete month remains"):
        _validate_and_trim_panel(panel, "size_bm", "192607")


def test_size_bm_ingestion_rejects_insufficient_240_month_warmup():
    from data.pull_french_ouyang_2026 import _validate_and_trim_panel

    dates = pd.date_range("1926-07-31", periods=444, freq="ME")
    panel = pd.DataFrame({"P1": 0.01, "P2": 0.02}, index=dates)
    panel.iloc[:205, 0] = np.nan

    with pytest.raises(RuntimeError, match="fewer than 240 consecutive"):
        _validate_and_trim_panel(panel, "size_bm", "192607")


def test_french_panel_ingestion_rejects_missing_calendar_months():
    from data.pull_french_ouyang_2026 import _validate_and_trim_panel

    dates = pd.date_range("1926-07-31", periods=444, freq="ME").delete(100)
    panel = pd.DataFrame({"P1": 0.01, "P2": 0.02}, index=dates)

    with pytest.raises(RuntimeError, match="monthly index is not contiguous"):
        _validate_and_trim_panel(panel, "size_bm", "192607")


def test_size_investment_ingestion_does_not_trim_missing_values():
    from data.pull_french_ouyang_2026 import _validate_and_trim_panel

    dates = pd.date_range("1963-07-31", periods=3, freq="ME")
    panel = pd.DataFrame({"P1": [np.nan, 0.01, 0.02], "P2": [0.01, 0.02, 0.03]}, index=dates)

    with pytest.raises(RuntimeError, match="contains missing values"):
        _validate_and_trim_panel(panel, "size_investment", "196307")


def test_load_returns_preserves_pre_oos_size_bm_history_for_estimation(monkeypatch):
    import data.ensure_cache as cache_module

    bm_dates = pd.date_range("1943-07-31", "2025-12-31", freq="ME")
    si_dates = pd.date_range("1963-07-31", "2025-12-31", freq="ME")
    rf_dates = pd.date_range("1943-07-01", "2025-12-01", freq="MS")
    columns = [f"P{i:03d}" for i in range(100)]
    rng = np.random.default_rng(2026)
    bm = pd.DataFrame(
        rng.normal(0.006, 0.04, (len(bm_dates), 100)),
        index=bm_dates,
        columns=columns,
    )
    si = pd.DataFrame(
        rng.normal(0.006, 0.04, (len(si_dates), 100)),
        index=si_dates,
        columns=columns,
    )
    ff3 = pd.DataFrame({"RF": np.full(len(rf_dates), 0.10)}, index=rf_dates)

    monkeypatch.setattr(cache_module, "ensure_cache", lambda name: name)

    def fake_read_parquet(path, *args, **kwargs):
        name = str(path)
        if "size_bm" in name:
            return bm.copy()
        if "size_investment" in name:
            return si.copy()
        if "french_ff3_monthly" in name:
            return ff3.copy()
        raise AssertionError(f"unexpected parquet input: {name}")

    monkeypatch.setattr(pd, "read_parquet", fake_read_parquet)
    total_bm, excess_bm, rf_bm = load_returns("size_bm")
    total_si, excess_si, rf_si = load_returns("size_investment")

    assert total_bm.index.min() == pd.Timestamp("1943-07-31")
    assert total_bm.index.max() == pd.Timestamp("2025-12-31")
    assert total_si.index.min() == pd.Timestamp("1963-07-31")
    assert total_si.index.max() == pd.Timestamp("2025-12-31")
    assert excess_bm.index.equals(total_bm.index)
    assert rf_bm.index.equals(total_bm.index)
    assert excess_si.index.equals(total_si.index)
    assert rf_si.index.equals(total_si.index)
    assert total_bm.index.min() < pd.Timestamp(PAPER_OOS_START)


def test_turnover_metric_aligns_decision_month_with_following_holding_month():
    decision_dates = pd.date_range("2020-01-31", periods=3, freq="ME")
    holding_dates = pd.date_range("2020-02-29", periods=2, freq="ME")
    turnover = pd.Series([0.5, 1.0, 0.25], index=decision_dates)
    applied = turnover_for_holding_returns(turnover, holding_dates)
    np.testing.assert_allclose(applied.to_numpy(), [0.5, 1.0])


def test_ouyang_algo_wrapper_starts_oos_after_common_warmup_and_uses_decision_weights(monkeypatch):
    dates = pd.date_range("1946-06-30", "2025-12-31", freq="ME")
    rng = np.random.default_rng(55)
    excess = pd.DataFrame(
        rng.normal(0.004, 0.03, (len(dates), 2)),
        index=dates,
        columns=["A", "B"],
    )
    rf = pd.Series(0.001, index=dates, name="RF")
    total = excess.add(rf, axis=0)
    weights = pd.DataFrame(0.5, index=dates, columns=["A", "B"])

    monkeypatch.setattr(ouyang_algo, "load_returns", lambda _dataset: (total, excess, rf))
    monkeypatch.setattr(
        ouyang_algo,
        "rolling_unified_shrinkage_weights",
        lambda *args, **kwargs: weights,
    )

    result = ouyang_algo.OuyangUnifiedShrinkage2026(
        dataset="size_bm",
        window=60,
        method="covariance",
    ).run()

    assert result.port_ret.index.min() == pd.Timestamp(PAPER_OOS_START)
    assert result.decision_weights.index.min() == pd.Timestamp("1963-06-30")
    assert result.applied_turnover.index.equals(result.port_ret.index)
    assert result.paper_turnover.index.max() == result.port_ret.index.max() - pd.offsets.MonthEnd(1)
