import numpy as np
import pandas as pd

from research.sandbox.zakamulin_2209048_secular_mean_reversion import (
    forecast_at_origin,
    forecast_mspe_table,
    forward_k_year_returns,
    mean_variance_allocation_weight,
    overlapping_ac1,
    overlapping_variance_ratio,
    permutation_bias_table,
    recursive_forecasts,
    randomization_diagnostics,
    select_mean_reversion_horizon,
)


def _panel(start=1871, end=2011):
    years = np.arange(start, end + 1)
    t = np.arange(len(years), dtype=float)
    returns = 0.004 + 0.025 * np.sin(t * 0.37) + 0.008 * np.cos(t * 0.11)
    return pd.DataFrame(
        {
            "annual_log_real_total_return": returns,
            "log_pe10": np.log(15.0 + 2.0 * np.sin(t * 0.04)),
            "log_pd": np.log(30.0 + 3.0 * np.cos(t * 0.03)),
            "log_lty": np.log(4.0 + 0.5 * np.sin(t * 0.02)),
        },
        index=pd.Index(years, name="year"),
    )


def test_forward_k_year_returns_are_overlapping_and_start_year_labeled():
    returns = pd.Series([0.01, 0.02, -0.01, 0.03, 0.04], index=pd.Index(range(2000, 2005)))
    actual = forward_k_year_returns(returns, 3)
    assert actual.index.tolist() == [2000, 2001, 2002]
    assert np.allclose(actual.to_numpy(), [0.02, 0.04, 0.06])


def test_overlapping_ac1_is_the_ols_slope_and_vr_uses_overlapping_blocks():
    values = pd.Series(
        [0.03, -0.02, 0.01, 0.04, -0.01, 0.02, -0.03, 0.05, 0.01, -0.02, 0.04, 0.03],
        index=pd.Index(range(2000, 2012)),
    )
    k = 2
    forward = forward_k_year_returns(values, k)
    starts = forward.index[k:]
    y = forward.loc[starts].to_numpy()
    x = forward.reindex(starts - k).to_numpy()
    expected_slope = np.polyfit(x, y, 1)[0]
    assert np.isclose(overlapping_ac1(values, k), expected_slope)
    expected_vr = forward.var(ddof=1) / (k * values.var(ddof=1))
    assert np.isclose(overlapping_variance_ratio(values, k), expected_vr)


def test_permutation_bias_table_is_reproducible_and_applies_paper_correction():
    returns = _panel(1871, 1930)["annual_log_real_total_return"]
    first = permutation_bias_table(
        returns, horizons=(2, 3, 4), n_permutations=250, bins=2, random_state=2209048
    )
    second = permutation_bias_table(
        returns, horizons=(2, 3, 4), n_permutations=250, bins=2, random_state=2209048
    )
    pd.testing.assert_frame_equal(first, second)
    assert np.allclose(first["bias_adjusted"], first["observed"] - first["null_mean"])
    assert first["one_tailed_p_value"].between(0.0, 1.0).all()


def test_horizon_selector_chooses_lowest_bias_adjusted_ac1():
    history = _panel(1871, 1920)["annual_log_real_total_return"]
    selected, table = select_mean_reversion_horizon(
        history, horizons=(2, 3, 4), n_permutations=300, random_state=17
    )
    expected = int(table.sort_values(["bias_adjusted", "horizon"]).iloc[0]["horizon"])
    assert selected == expected


def test_forecast_at_origin_uses_only_prior_returns_and_origin_predictors():
    panel = _panel()
    origin = 1921
    base = forecast_at_origin(panel, origin, 10)

    changed = panel.copy()
    changed.loc[origin + 1 :, "annual_log_real_total_return"] += 0.5
    changed.loc[origin + 1 :, ["log_pe10", "log_pd", "log_lty"]] += 1.0
    revised = forecast_at_origin(changed, origin, 10)
    for key in ("forecast_HM", "forecast_MR", "forecast_PE10", "forecast_PD", "forecast_LTY"):
        assert np.isclose(base[key], revised[key], equal_nan=True)

    changed_origin_predictor = panel.copy()
    changed_origin_predictor.loc[origin, "log_pe10"] += 0.5
    revised_origin = forecast_at_origin(changed_origin_predictor, origin, 10)
    assert not np.isclose(base["forecast_PE10"], revised_origin["forecast_PE10"])


def test_recursive_forecasts_use_expanding_window_and_actual_target_starts_at_origin():
    panel = _panel(1871, 1950)
    forecasts, selections = recursive_forecasts(
        panel,
        oos_start=1910,
        oos_end=1912,
        horizons=(2, 3, 4),
        n_permutations=100,
        random_state=123,
    )
    assert forecasts["origin_year"].tolist() == [1910, 1911, 1912]
    assert set(selections["origin_year"]) == {1910, 1911, 1912}
    for row in forecasts.itertuples():
        expected = forward_k_year_returns(
            panel["annual_log_real_total_return"], int(row.k)
        ).loc[int(row.origin_year)]
        assert np.isclose(row.actual_k_year_return, expected)


def test_recursive_forecast_for_first_origin_is_invariant_to_future_perturbation():
    panel = _panel(1871, 1950)
    kwargs = dict(
        oos_start=1910,
        oos_end=1910,
        horizons=(2, 3, 4),
        n_permutations=100,
        random_state=456,
    )
    base, _ = recursive_forecasts(panel, **kwargs)
    changed = panel.copy()
    changed.loc[1910:, "annual_log_real_total_return"] += 0.25
    changed.loc[1911:, ["log_pe10", "log_pd", "log_lty"]] += 0.75
    revised, _ = recursive_forecasts(changed, **kwargs)
    assert base.loc[0, "k"] == revised.loc[0, "k"]
    for column in ("forecast_HM", "forecast_MR", "forecast_PE10", "forecast_PD", "forecast_LTY"):
        assert np.isclose(base.loc[0, column], revised.loc[0, column], equal_nan=True)


def test_mean_variance_weight_uses_q_over_k_and_does_not_clip_leverage():
    weight = mean_variance_allocation_weight(
        forecast_k_year_return=0.30,
        k=10,
        q=1,
        forecast_q_year_variance=0.01,
        risk_aversion=5.0,
    )
    assert np.isclose(weight, 0.6)
    leveraged = mean_variance_allocation_weight(1.0, 10, 15, 0.01, 5.0)
    assert leveraged > 1.0


def test_mspe_table_uses_same_restricted_sample_and_paper_subperiods():
    rows = []
    for year in range(1921, 1998):
        actual = 0.02 * np.sin(year)
        rows.append(
            {
                "origin_year": year,
                "actual_k_year_return": actual,
                "forecast_HM": 0.0,
                "forecast_MR": 0.01 * np.sin(year),
                "forecast_PE10": 0.015 * np.sin(year),
                "forecast_PD": 0.005 * np.sin(year),
                "forecast_LTY": -0.01 * np.sin(year),
            }
        )
    table = forecast_mspe_table(pd.DataFrame(rows))
    assert table["period"].unique().tolist() == ["1921-1997", "1921-1959", "1959-1997"]
    assert set(table["model"]) == {"MR", "PE10", "PD", "LTY"}
    assert (table["observations"] > 0).all()


def test_randomization_diagnostics_covers_ac1_vr_windows_and_bins():
    panel = _panel(1871, 1950)
    table = randomization_diagnostics(
        panel,
        n_permutations=40,
        windows=(("test-window", 1871, 1950),),
        bins=(1, 2),
        random_state=2209048,
    )
    assert set(table["statistic"]) == {"ac1", "vr"}
    assert set(table["bins"]) == {1, 2}
    assert table.loc[table["statistic"] == "ac1", "horizon"].min() == 10
    assert table.loc[table["statistic"] == "ac1", "horizon"].max() == 20
    assert table.loc[table["statistic"] == "vr", "horizon"].min() == 20
    assert table.loc[table["statistic"] == "vr", "horizon"].max() == 40
    assert len(table) == 2 * 2 * (11 + 21)
