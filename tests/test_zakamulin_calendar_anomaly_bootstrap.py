import numpy as np
import pandas as pd

from research.sandbox.zakamulin_calendar_anomaly_bootstrap import (
    bootstrap_calendar_family_test,
    calendar_rule_masks,
    stationary_bootstrap_indices,
)


def test_stationary_bootstrap_indices_are_bounded_and_reproducible():
    first = stationary_bootstrap_indices(500, 8.0, np.random.default_rng(17))
    second = stationary_bootstrap_indices(500, 8.0, np.random.default_rng(17))
    assert first.shape == (500,)
    assert first.min() >= 0
    assert first.max() < 500
    assert np.array_equal(first, second)


def test_calendar_family_rule_universes_and_sell_in_may_definition():
    dates = pd.bdate_range("2020-01-01", "2021-12-31")
    dow = calendar_rule_masks(dates, "day_of_week")
    wom = calendar_rule_masks(dates, "week_of_month")
    moy = calendar_rule_masks(dates, "month_of_year")
    sim = calendar_rule_masks(dates, "sell_in_may")
    assert list(dow.columns) == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    assert len(wom.columns) == 5
    assert len(moy.columns) == 12
    assert len(sim.columns) == 12
    canonical = sim["six_month_window_start_Nov"]
    assert canonical.loc["2020-11-02"]
    assert canonical.loc["2021-04-30"]
    assert not canonical.loc["2021-05-03"]
    assert not canonical.loc["2021-10-29"]


def test_max_t_bootstrap_detects_injected_weekday_effect():
    dates = pd.bdate_range("2000-01-03", "2006-12-29")
    rng = np.random.default_rng(123)
    values = rng.normal(0.0002, 0.01, len(dates))
    values[dates.weekday == 0] += 0.0022
    returns = pd.Series(values, index=dates)
    result = bootstrap_calendar_family_test(
        returns,
        "day_of_week",
        bootstrap_reps=199,
        mean_block_length=5.0,
        seed=99,
    )
    monday = result.loc[result["rule"].eq("Monday")].iloc[0]
    assert monday["mean_difference"] > 0.0
    assert monday["family_adjusted_p"] < 0.05
    assert result["family_adjusted_p_value"].nunique() == 1
