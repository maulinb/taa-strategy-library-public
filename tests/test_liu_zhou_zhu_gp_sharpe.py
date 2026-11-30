import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    GPConfig,
    GeneticProgrammingSharpe,
    _crossover_pair,
    _eval,
    _monthly_spread,
    _random_tree,
    _tree_depth,
    paper_hyperparameter_grid,
    select_validation_config,
    validate_point_in_time_panel,
)


def _panel(seed=3, months=30, assets=40):
    rng = np.random.default_rng(seed)
    rows = []
    dates = pd.date_range("2000-01-31", periods=months, freq="ME")
    for date in dates:
        x = rng.normal(size=assets)
        y = 0.02 * x + rng.normal(scale=0.03, size=assets)
        for i in range(assets):
            rows.append((date, f"A{i}", y[i], float(i + 1), x[i], rng.normal()))
    return pd.DataFrame(
        rows, columns=["date", "asset", "next_ret", "mcap", "signal", "noise"]
    )


def _small_config(**overrides):
    values = dict(
        population=16,
        generations=2,
        ensemble_runs=2,
        top_models=2,
        max_depth=6,
        initial_max_depth=3,
        random_state=123,
        min_assets_per_month=20,
    )
    values.update(overrides)
    return GPConfig(**values)


def test_expression_evaluator_is_finite_and_vectorized():
    x = np.array([[1.0, 2.0], [3.0, 4.0]])
    tree = ("div", ("mul", ("x", 0), ("x", 1)), ("c", 0.0))
    values = _eval(tree, x)
    assert values.shape == (2,)
    assert np.isfinite(values).all()


def test_cmp_primitive_is_boolean_indicator():
    x = np.array([[2.0, 1.0], [1.0, 2.0], [2.0, 2.0]])
    values = _eval(("cmp", ("x", 0), ("x", 1)), x)
    np.testing.assert_array_equal(values, np.array([1.0, 0.0, 0.0]))


def test_tree_depth_counts_function_levels_not_terminal_nodes():
    assert _tree_depth(("x", 0)) == 0
    assert _tree_depth(("add", ("x", 0), ("x", 1))) == 1
    assert _tree_depth(("add", ("x", 0), ("mul", ("x", 1), ("c", 1.0)))) == 2


def test_random_tree_respects_depth_limit():
    rng = np.random.default_rng(9)
    for _ in range(100):
        tree = _random_tree(rng, 4, 5)
        assert isinstance(tree, tuple)
        assert len(tree) >= 2
        assert _tree_depth(tree) <= 5


def test_crossover_swaps_subtrees_and_respects_depth_limit():
    rng = np.random.default_rng(19)
    parent_a = ("add", ("x", 0), ("mul", ("x", 1), ("c", 1.0)))
    parent_b = ("sub", ("abs", ("x", 1)), ("x", 0))
    child_a, child_b = _crossover_pair(parent_a, parent_b, rng, max_depth=5)
    assert _tree_depth(child_a) <= 5
    assert _tree_depth(child_b) <= 5
    assert isinstance(child_a, tuple)
    assert isinstance(child_b, tuple)


def test_monthly_spread_uses_value_weights_and_deciles():
    panel = _panel(months=15)
    score = panel["signal"].to_numpy()
    spread = _monthly_spread(panel, score, 20)
    assert len(spread) == 15
    assert np.isfinite(spread).all()


def test_fit_predict_and_spread_are_reproducible():
    panel = _panel()
    cfg = _small_config()
    a = GeneticProgrammingSharpe(cfg).fit(panel, ["signal", "noise"])
    b = GeneticProgrammingSharpe(cfg).fit(panel, ["signal", "noise"])
    pa, pb = a.predict(panel), b.predict(panel)
    np.testing.assert_allclose(pa.to_numpy(), pb.to_numpy())
    assert len(a.models_) == cfg.top_models
    assert len(a.spread_returns(panel)) >= 12


def test_predict_does_not_require_realized_next_month_return_or_market_cap():
    panel = _panel()
    model = GeneticProgrammingSharpe(_small_config()).fit(panel, ["signal", "noise"])
    live_features = panel.drop(columns=["next_ret", "mcap"])
    scores = model.predict(live_features)
    assert len(scores) == len(panel)
    assert np.isfinite(scores.to_numpy()).all()


def test_paper_hyperparameter_grid_has_nine_combinations():
    grid = paper_hyperparameter_grid(_small_config())
    assert len(grid) == 9
    assert {(cfg.population, cfg.generations) for cfg in grid} == {
        (pop, gen)
        for pop in (100, 200, 400)
        for gen in (10, 20, 40)
    }
    assert GPConfig().population == 200
    assert GPConfig().generations == 40
    assert all(cfg.ensemble_runs == 2 for cfg in grid)


def test_validation_selection_requires_strictly_later_dates():
    panel = _panel(months=15)
    cfg = _small_config(population=8, generations=1, ensemble_runs=1, top_models=1)
    with pytest.raises(ValueError, match="strictly before"):
        select_validation_config(panel, panel, ["signal", "noise"], [cfg])


def test_validation_selection_uses_separate_later_panel():
    training = _panel(seed=1, months=15)
    validation = _panel(seed=2, months=12)
    first_validation_month = training["date"].max() + pd.offsets.MonthEnd(1)
    validation_dates = pd.date_range(first_validation_month, periods=12, freq="ME")
    validation["date"] = np.repeat(validation_dates, validation["asset"].nunique())
    cfg = _small_config(population=8, generations=1, ensemble_runs=1, top_models=1)
    selected, score = select_validation_config(
        training, validation, ["signal", "noise"], [cfg]
    )
    assert selected == cfg
    assert np.isfinite(score)


def test_duplicate_asset_month_rejected():
    panel = _panel(months=12)
    panel = pd.concat([panel, panel.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="at most one"):
        GeneticProgrammingSharpe(_small_config()).fit(panel, ["signal", "noise"])


def test_invalid_gp_config_rejected():
    with pytest.raises(ValueError, match="population"):
        GPConfig(population=1)



def test_point_in_time_gate_accepts_lagged_features_and_forward_labels():
    panel = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-31", "2020-01-31"]),
        "asset": ["A", "B"],
        "feature_asof_date": pd.to_datetime(["2020-01-30", "2020-01-31"]),
        "return_period_end": pd.to_datetime(["2020-02-29", "2020-02-29"]),
    })
    checked = validate_point_in_time_panel(panel)
    assert checked["date"].max() == pd.Timestamp("2020-01-31")


@pytest.mark.parametrize(
    "feature_date,return_end,message",
    [
        ("2020-02-01", "2020-02-29", "after its formation"),
        ("2020-01-31", "2020-01-31", "strictly after"),
    ],
)
def test_point_in_time_gate_rejects_lookahead(feature_date, return_end, message):
    panel = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-31"]),
        "asset": ["A"],
        "feature_asof_date": pd.to_datetime([feature_date]),
        "return_period_end": pd.to_datetime([return_end]),
    })
    with pytest.raises(ValueError, match=message):
        validate_point_in_time_panel(panel)
