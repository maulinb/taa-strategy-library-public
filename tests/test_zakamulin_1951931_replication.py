import numpy as np
import pandas as pd
import pytest

from research.sandbox.run_zakamulin_1951931_replication import (
    _initial_training_observation_requirement,
    _monthly_fred_panel,
    _paper_performance_metrics,
    _performance_row,
    forecast_diagnostics,
)


def test_monthly_fred_panel_drops_daily_only_rows_before_month_end_alignment():
    dates = pd.to_datetime(
        [
            "2020-01-01",
            "2020-01-02",
            "2020-02-01",
            "2020-02-03",
            "2020-02-15",
        ]
    )
    raw = pd.DataFrame(
        {
            "BAA": [6.0, np.nan, 6.2, np.nan, 6.3],
            "AAA": [3.0, np.nan, 3.1, np.nan, 3.2],
            "DGS10": [np.nan, 1.8, np.nan, 1.9, 2.0],
        },
        index=dates,
    )
    monthly = _monthly_fred_panel(raw)

    assert monthly.index.is_unique
    assert monthly.index.tolist() == pd.to_datetime(
        ["2020-01-31", "2020-02-29"]
    ).tolist()
    assert monthly.loc["2020-01-31", "BAA"] == 6.0
    assert monthly.loc["2020-02-29", "BAA"] == 6.3


def test_performance_sharpe_uses_excess_return_volatility():
    index = pd.date_range("2000-01-31", periods=4, freq="ME")
    returns = pd.Series([1.0, 3.0, 2.0, 4.0], index=index)
    risk_free = pd.Series([0.5, 0.5, 0.5, 0.5], index=index)
    row = _performance_row(returns, risk_free, "synthetic")

    excess = (returns - risk_free) / 100.0
    expected = excess.mean() * np.sqrt(12.0) / excess.std(ddof=1)
    expected_monthly = excess.mean() / excess.std(ddof=1)
    assert row["annualized_sharpe"] == pytest.approx(expected)
    assert row["monthly_sharpe"] == pytest.approx(expected_monthly)


def test_forecast_diagnostics_reports_msfe_ratio_and_henriksson_merton_statistic():
    index = pd.date_range("2000-01-31", periods=4, freq="ME")
    forecasts = pd.DataFrame(
        {
            "forecast_smb": [0.15, -0.10, 0.20, 0.05],
            "historical_mean_forecast": [0.02, 0.01, 0.00, -0.01],
            "actual_smb": [0.10, -0.05, 0.25, 0.00],
        },
        index=index,
    )
    result = forecast_diagnostics(forecasts).iloc[0]
    mse_model = np.mean(
        np.square(forecasts["actual_smb"] - forecasts["forecast_smb"])
    )
    mse_historical = np.mean(
        np.square(
            forecasts["actual_smb"] - forecasts["historical_mean_forecast"]
        )
    )

    assert result["msfe_ratio_restricted_to_unrestricted"] == pytest.approx(
        mse_historical / mse_model
    )
    assert result["oos_r_squared_vs_historical_mean"] == pytest.approx(
        1.0 - mse_model / mse_historical
    )
    assert result["henriksson_merton_hm_s"] == pytest.approx(1.5)


def test_initial_training_requirement_allows_only_first_month_mom_boundary_gap():
    index = pd.date_range("1927-01-31", periods=240, freq="ME")
    predictors = pd.DataFrame(
        {
            "MOM": np.arange(240, dtype=float),
            "MKT": np.arange(240, dtype=float) / 100.0,
        },
        index=index,
    )
    predictors.iloc[0, predictors.columns.get_loc("MOM")] = np.nan
    target = pd.Series(np.linspace(-1.0, 1.0, 240), index=index)

    minimum, missing_dates, missing_predictors = (
        _initial_training_observation_requirement(predictors, target, 240)
    )

    assert minimum == 239
    assert missing_dates == ["1927-01-31"]
    assert missing_predictors == ["MOM"]

    unexpected = predictors.copy()
    unexpected.iloc[10, unexpected.columns.get_loc("MKT")] = np.nan
    with pytest.raises(ValueError, match="unexpected missing data"):
        _initial_training_observation_requirement(unexpected, target, 240)


def test_paper_performance_metrics_recover_monthly_capm_alpha():
    index = pd.date_range("2000-01-31", periods=120, freq="ME")
    rng = np.random.default_rng(1951935)
    risk_free = pd.Series(0.2, index=index)
    market = pd.Series(rng.normal(0.5, 2.0, len(index)), index=index)
    smb = pd.Series(rng.normal(0.0, 1.0, len(index)), index=index)
    hml = pd.Series(rng.normal(0.0, 1.0, len(index)), index=index)
    momentum = pd.Series(rng.normal(0.0, 1.0, len(index)), index=index)
    portfolio = risk_free + 0.5 + 0.8 * market + rng.normal(
        0.0, 0.2, len(index)
    )

    metrics = _paper_performance_metrics(
        portfolio,
        risk_free,
        market,
        smb,
        hml,
        momentum,
        portfolio="S1-S10",
        period="2000-2009",
        start="2000-01-31",
    )

    assert metrics["observations"] == 120
    assert metrics["monthly_sharpe"] > 0.0
    assert metrics["capm_alpha_pct_per_month"] == pytest.approx(0.5, abs=0.08)
    assert 0.0 <= metrics["capm_p_value"] <= 1.0
    assert np.isfinite(metrics["tm_gamma"])
