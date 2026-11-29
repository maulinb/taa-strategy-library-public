import numpy as np
import pandas as pd

from research.sandbox.zakamulin_size_premium_forecast import (
    active_size_decile_returns,
    recursive_aic_forecasts,
    select_aic_model,
)


def test_aic_subset_selection_recovers_the_predictive_variable():
    index = pd.date_range("1927-01-31", periods=360, freq="ME")
    rng = np.random.default_rng(1951931)
    predictors = pd.DataFrame(
        {
            "signal": rng.normal(size=len(index)),
            "noise": rng.normal(size=len(index)),
        },
        index=index,
    )
    target = pd.Series(
        0.4 * predictors["signal"] + rng.normal(0.0, 0.15, len(index)),
        index=index,
    )
    model = select_aic_model(predictors, target)
    assert model["predictors"] == ("signal",)
    assert model["n_train"] == len(index)


def test_recursive_aic_forecasts_are_invariant_to_future_data_changes():
    index = pd.date_range("1927-01-31", periods=270, freq="ME")
    rng = np.random.default_rng(1951932)
    predictors = pd.DataFrame(
        {
            "MKT": rng.normal(0.005, 0.04, len(index)),
            "DEF": rng.normal(0.0, 0.01, len(index)),
        },
        index=index,
    )
    smb = pd.Series(
        0.25 * predictors["MKT"] - 0.15 * predictors["DEF"]
        + rng.normal(0.0, 0.02, len(index)),
        index=index,
    )
    original = recursive_aic_forecasts(predictors, smb, initial_window=200)

    cutoff = index[240]
    changed_predictors = predictors.copy()
    changed_smb = smb.copy()
    changed_predictors.loc[index[241] :] += 0.5
    changed_smb.loc[index[241] :] -= 0.3
    changed = recursive_aic_forecasts(
        changed_predictors, changed_smb, initial_window=200
    )
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff])


def test_first_recursive_forecast_uses_initial_window_and_next_month_target():
    raw_index = pd.date_range("1926-12-31", periods=246, freq="ME")
    target_index = raw_index[1:]
    rng = np.random.default_rng(1951933)
    raw_predictor = pd.Series(rng.normal(size=len(raw_index)), index=raw_index)
    # Target-month rows carry the predictor observed at the prior month-end.
    lagged_predictor = raw_predictor.iloc[:-1].to_numpy()
    predictors = pd.DataFrame({"MKT": lagged_predictor}, index=target_index)
    smb = pd.Series(
        0.3 * lagged_predictor + rng.normal(0.0, 0.01, len(target_index)),
        index=target_index,
    )
    forecasts = recursive_aic_forecasts(predictors, smb, initial_window=240)
    assert len(forecasts) == 5
    assert forecasts.index[0] == target_index[240]
    assert forecasts.iloc[0]["n_train"] == 240


def test_active_portfolios_switch_between_small_decile_and_s10_and_keep_missing():
    index = pd.date_range("2000-01-31", periods=3, freq="ME")
    forecasts = pd.DataFrame(
        {"forecast_smb": [0.02, -0.01, np.nan]}, index=index
    )
    size_returns = pd.DataFrame(
        {
            "S1": [0.10, 0.11, 0.12],
            "S2": [0.20, 0.21, 0.22],
            "S3": [0.30, 0.31, 0.32],
            "S4": [0.40, 0.41, 0.42],
            "S5": [0.50, 0.51, 0.52],
            "S10": [-0.10, -0.11, -0.12],
        },
        index=index,
    )
    active = active_size_decile_returns(forecasts, size_returns)
    assert active.loc[index[0], "S1_switch"] == 0.10
    assert active.loc[index[1], "S1_switch"] == -0.11
    assert pd.isna(active.loc[index[2], "S1_switch"])
    assert active.loc[index[0], "S5_switch"] == 0.50
    assert active.loc[index[1], "S5_switch"] == -0.11
