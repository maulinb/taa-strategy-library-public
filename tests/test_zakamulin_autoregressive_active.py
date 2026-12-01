import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_autoregressive_active import (
    ARForecastFit,
    ZakamulinAR12OptimalCapitalAllocation,
    ZakamulinAR12TrendFollowing,
    fit_ar_ols,
    forecast_next_return,
    monthly_returns_to_prices,
    optimal_capital_weight,
    trend_following_weight,
    _strategy_metrics,
)


def _ar_series(n=720, seed=5618712):
    rng = np.random.default_rng(seed)
    values = np.zeros(n, dtype=float)
    values[:2] = [0.01, -0.005]
    for t in range(2, n):
        values[t] = 0.001 + 0.35 * values[t - 1] - 0.15 * values[t - 2] + rng.normal(0.0, 0.015)
    index = pd.date_range("1926-07-31", periods=n, freq="ME")
    risky = pd.Series(values, index=index)
    rf = pd.Series(0.001, index=index)
    return risky, rf


def test_ar_ols_recovers_lag_order_and_produces_next_period_forecast():
    risky, rf = _ar_series()
    fit = fit_ar_ols(risky, rf, order=2)
    assert fit.observations == len(risky) - 2
    assert fit.train_start == risky.index[0]
    assert fit.train_end == risky.index[-1]
    assert np.isclose(fit.coefficients[0], 0.35, atol=0.06)
    assert np.isclose(fit.coefficients[1], -0.15, atol=0.06)

    trailing = np.array([0.01, -0.02, 0.03])
    expected = fit.intercept + fit.coefficients[0] * 0.03 + fit.coefficients[1] * -0.02
    assert np.isclose(forecast_next_return(fit, trailing), expected)


def test_tf_is_exactly_binary_long_or_cash():
    assert trend_following_weight(0.02, 0.01) == 1.0
    assert trend_following_weight(0.01, 0.01) == 0.0
    assert trend_following_weight(-0.02, 0.01) == 0.0


def test_oca_equation_allows_short_and_leveraged_weights_and_theta_scales():
    fit = ARForecastFit(
        intercept=0.0,
        coefficients=np.array([0.2, 0.1]),
        mu_delta=0.02,
        sigma_r=0.10,
        rho=0.50,
        mu_hat=0.0,
        sigma_hat=0.02,
        rf_mean=0.001,
        observations=100,
        train_start=pd.Timestamp("2000-01-31"),
        train_end=pd.Timestamp("2008-04-30"),
    )
    long_weight = optimal_capital_weight(0.10, fit, theta=1.0)
    short_weight = optimal_capital_weight(-0.10, fit, theta=1.0)
    assert long_weight > 1.0
    assert short_weight < 0.0
    assert np.isclose(optimal_capital_weight(0.10, fit, theta=2.0), long_weight / 2.0)


def test_monthly_return_price_builder_adds_prior_month_anchor():
    index = pd.date_range("2000-01-31", periods=3, freq="ME")
    risky = pd.Series([0.01, -0.02, 0.03], index=index)
    rf = pd.Series([0.001, 0.001, 0.001], index=index)
    prices = monthly_returns_to_prices(risky, rf, "RISKY")
    assert prices.index[0] == pd.Timestamp("1999-12-31")
    assert prices.iloc[0].eq(1.0).all()
    assert np.isclose(prices.loc[index[0], "RISKY"], 1.01)
    assert np.isclose(prices.loc[index[1], "CASH"], 1.001**2)


def test_base_algo_run_uses_annual_expanding_refits_and_single_execution_lag():
    risky, rf = _ar_series(n=60, seed=2026)
    risky.index = pd.date_range("2000-01-31", periods=len(risky), freq="ME")
    rf.index = risky.index
    prices = monthly_returns_to_prices(risky, rf, "RISKY")
    algo = ZakamulinAR12TrendFollowing(order=2, first_train_end="2001-12-31")
    result = algo.run(prices, log_progress=False)

    assert set(algo.fit_by_year) == {2001, 2002, 2003, 2004}
    assert np.allclose(result.B.sum(axis=1).to_numpy(), 1.0)
    assert result.B.loc["2001-12-31", "RISKY"] in (0.0, 1.0)

    first_oos = pd.Timestamp("2002-01-31")
    held = result.B.shift(1).loc[first_oos]
    expected_total = (
        held["RISKY"] * (result.X.loc[first_oos, "RISKY"] - 1.0)
        + held["CASH"] * (result.X.loc[first_oos, "CASH"] - 1.0)
    )
    assert np.isclose(result.r.loc[first_oos] - 1.0, expected_total)


def test_future_return_perturbation_cannot_change_prior_decision_weights():
    risky, rf = _ar_series(n=60, seed=1234)
    risky.index = pd.date_range("2000-01-31", periods=len(risky), freq="ME")
    rf.index = risky.index
    altered = risky.copy()
    altered.loc["2002-01-31":] = altered.loc["2002-01-31":] + 0.20

    first = ZakamulinAR12TrendFollowing(order=2, first_train_end="2001-12-31").run(
        monthly_returns_to_prices(risky, rf, "RISKY"), log_progress=False
    )
    second = ZakamulinAR12TrendFollowing(order=2, first_train_end="2001-12-31").run(
        monthly_returns_to_prices(altered, rf, "RISKY"), log_progress=False
    )
    cutoff = pd.Timestamp("2001-12-31")
    pd.testing.assert_frame_equal(first.B.loc[:cutoff], second.B.loc[:cutoff])


def test_ar_fit_rejects_missing_data_and_invalid_oca_risk_aversion():
    risky, rf = _ar_series(n=100)
    risky.iloc[20] = np.nan
    with pytest.raises(ValueError, match="complete finite"):
        fit_ar_ols(risky, rf, order=2)

    fit = ARForecastFit(
        intercept=0.0,
        coefficients=np.array([0.1]),
        mu_delta=0.01,
        sigma_r=0.05,
        rho=0.2,
        mu_hat=0.0,
        sigma_hat=0.01,
        rf_mean=0.001,
        observations=50,
        train_start=pd.Timestamp("2000-01-31"),
        train_end=pd.Timestamp("2004-02-29"),
    )
    with pytest.raises(ValueError, match="Risk aversion"):
        optimal_capital_weight(0.02, fit, theta=0.0)


def test_oca_sigma_r_can_use_excess_returns_as_an_explicit_sensitivity():
    risky, rf = _ar_series(n=240, seed=20261130)
    total_fit = fit_ar_ols(risky, rf, order=12, sigma_r_method="total")
    excess_fit = fit_ar_ols(risky, rf, order=12, sigma_r_method="excess")
    target = risky.to_numpy()[12:]
    target_rf = rf.to_numpy()[12:]
    assert np.isclose(total_fit.sigma_r, np.std(target, ddof=1))
    assert np.isclose(excess_fit.sigma_r, np.std(target - target_rf, ddof=1))
    with pytest.raises(ValueError, match="sigma_r_method"):
        fit_ar_ols(risky, rf, order=12, sigma_r_method="unknown")


def test_trend_following_current_rf_threshold_is_supported_without_changing_default():
    risky, rf = _ar_series(n=120, seed=5618712)
    fit = fit_ar_ols(risky, rf, order=2)
    default_algo = ZakamulinAR12TrendFollowing()
    current_rf_algo = ZakamulinAR12TrendFollowing(rf_threshold_mode="current")
    assert default_algo.rf_threshold_mode == "training_mean"
    assert current_rf_algo.rf_threshold_mode == "current"
    assert default_algo.risky_weight(0.002, fit, rf_threshold=0.001) == 1.0
    assert current_rf_algo.risky_weight(0.002, fit, rf_threshold=0.003) == 0.0
    with pytest.raises(ValueError, match="rf_threshold_mode"):
        ZakamulinAR12TrendFollowing(rf_threshold_mode="unknown")


def test_expanding_oos_forecast_moments_are_explicit_and_causal():
    risky, rf = _ar_series(n=420, seed=5618712)
    in_sample = fit_ar_ols(risky, rf, order=12)
    cross_fitted = fit_ar_ols(
        risky, rf, order=12, forecast_moment_mode="expanding_oos_annual"
    )
    assert cross_fitted.observations == in_sample.observations
    assert np.isfinite(cross_fitted.rho)
    assert np.isfinite(cross_fitted.mu_hat)
    assert np.isfinite(cross_fitted.sigma_hat)
    assert cross_fitted.sigma_hat > 0.0
    # The alternate estimator must actually use a different forecast sample.
    assert not np.isclose(cross_fitted.rho, in_sample.rho, atol=1e-8)
    with pytest.raises(ValueError, match="forecast_moment_mode"):
        fit_ar_ols(risky, rf, order=12, forecast_moment_mode="future_data")


def test_expanding_oos_moment_mode_is_threaded_through_oca_algo():
    risky, rf = _ar_series(n=180, seed=20261130)
    prices = monthly_returns_to_prices(risky, rf, "RISKY")
    algo = ZakamulinAR12OptimalCapitalAllocation(
        theta=1.0,
        order=12,
        first_train_end="1935-12-31",
        forecast_moment_mode="expanding_oos_annual",
    )
    result = algo.run(prices, log_progress=False)
    assert algo.forecast_moment_mode == "expanding_oos_annual"
    assert len(algo.fit_by_year) > 0
    assert np.isfinite(result.B.to_numpy()).all()


def test_sharpe_uses_excess_return_volatility_not_total_return_volatility():
    idx = pd.date_range("2000-01-31", periods=36, freq="ME")
    rf = pd.Series(np.tile([0.0001, 0.0040, 0.0010], 12), index=idx)
    excess = pd.Series(np.tile([-0.02, 0.01, 0.03], 12), index=idx)
    total = excess + rf
    weights = pd.Series(1.0, index=idx)
    metrics = _strategy_metrics(total, rf, weights)
    expected = excess.mean() * np.sqrt(12) / excess.std(ddof=1)
    diagnostic = excess.mean() * np.sqrt(12) / total.std(ddof=1)
    assert np.isclose(metrics["annualized_sharpe"], expected)
    assert np.isclose(metrics["sharpe_total_volatility_denominator_diagnostic"], diagnostic)
    assert not np.isclose(expected, diagnostic)


def test_oca_excess_target_mode_uses_excess_return_for_rho():
    risky, rf = _ar_series(n=240, seed=20261130)
    rf = pd.Series(np.linspace(-0.004, 0.008, len(risky)), index=risky.index)
    total_fit = fit_ar_ols(risky, rf, order=12, rho_target_mode="total")
    excess_fit = fit_ar_ols(risky, rf, order=12, rho_target_mode="excess")
    target = risky.to_numpy()[12:]
    target_rf = rf.to_numpy()[12:]
    values = risky.to_numpy()
    lagged = np.column_stack([values[12-lag:len(values)-lag] for lag in range(1, 13)])
    design = np.column_stack([np.ones(len(target)), lagged])
    beta, *_ = np.linalg.lstsq(design, target, rcond=None)
    fitted = design @ beta
    assert np.isclose(total_fit.rho, np.corrcoef(target, fitted)[0, 1])
    assert np.isclose(excess_fit.rho, np.corrcoef(target - target_rf, fitted)[0, 1])
    assert not np.isclose(total_fit.rho, excess_fit.rho)
    assert np.isclose(excess_fit.mu_delta, np.mean(target - target_rf))
    with pytest.raises(ValueError, match="rho_target_mode"):
        fit_ar_ols(risky, rf, order=12, rho_target_mode="bad")


def test_expanding_oos_excess_target_mode_uses_excess_returns_for_rho():
    risky, rf = _ar_series(n=240, seed=20261201)
    rf = pd.Series(np.linspace(-0.003, 0.006, len(risky)), index=risky.index)
    fit = fit_ar_ols(
        risky,
        rf,
        order=12,
        forecast_moment_mode="expanding_oos_annual",
        rho_target_mode="excess",
    )

    values = risky.to_numpy(dtype=float)
    rf_values = rf.to_numpy(dtype=float)
    forecasts = []
    excess_targets = []
    block_start = 60
    while block_start < len(values):
        train = values[:block_start]
        train_target = train[12:]
        train_lags = np.column_stack(
            [train[12 - lag : len(train) - lag] for lag in range(1, 13)]
        )
        design = np.column_stack([np.ones(len(train_target)), train_lags])
        beta, *_ = np.linalg.lstsq(design, train_target, rcond=None)
        block_end = min(block_start + 12, len(values))
        for t in range(block_start, block_end):
            lag_values = values[t - 12 : t][::-1]
            forecasts.append(float(beta[0] + beta[1:] @ lag_values))
            excess_targets.append(float(values[t] - rf_values[t]))
        block_start = block_end

    assert np.isclose(fit.rho, np.corrcoef(excess_targets, forecasts)[0, 1])
    assert np.isclose(fit.mu_hat, np.mean(forecasts))
    assert np.isclose(fit.sigma_hat, np.std(forecasts, ddof=1))


def test_oca_weight_matches_paper_equation_2_15_exactly():
    fit = ARForecastFit(
        intercept=0.001,
        coefficients=np.array([0.25, -0.10]),
        mu_delta=0.006,
        sigma_r=0.045,
        rho=0.32,
        mu_hat=0.004,
        sigma_hat=0.012,
        rf_mean=0.002,
        observations=500,
        train_start=pd.Timestamp("1926-07-31"),
        train_end=pd.Timestamp("1960-12-31"),
    )
    forecast = 0.009
    theta = 1.7
    expected = (
        fit.mu_delta
        + fit.rho * fit.sigma_r / fit.sigma_hat * (forecast - fit.mu_hat)
    ) / (theta * fit.sigma_r**2 * (1.0 - fit.rho**2))
    assert np.isclose(optimal_capital_weight(forecast, fit, theta), expected)
