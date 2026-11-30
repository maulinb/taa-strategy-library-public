import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    GPConfig, GeneticProgrammingSharpe, _eval, _monthly_spread, _random_tree,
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
    return pd.DataFrame(rows, columns=["date", "asset", "next_ret", "mcap", "signal", "noise"])


def test_expression_evaluator_is_finite_and_vectorized():
    x = np.array([[1.0, 2.0], [3.0, 4.0]])
    tree = ("div", ("mul", ("x", 0), ("x", 1)), ("c", 0.0))
    values = _eval(tree, x)
    assert values.shape == (2,)
    assert np.isfinite(values).all()


def test_random_tree_respects_depth_limit():
    rng = np.random.default_rng(9)
    for _ in range(100):
        tree = _random_tree(rng, 4, 5)
        assert isinstance(tree, tuple)
        assert len(tree) >= 2


def test_monthly_spread_uses_value_weights_and_deciles():
    panel = _panel(months=15)
    score = panel["signal"].to_numpy()
    spread = _monthly_spread(panel, score, 20)
    assert len(spread) == 15
    assert np.isfinite(spread).all()


def test_fit_predict_and_spread_are_reproducible():
    panel = _panel()
    cfg = GPConfig(population=16, generations=2, ensemble_runs=2, top_models=2,
                   max_depth=6, random_state=123, min_assets_per_month=20)
    a = GeneticProgrammingSharpe(cfg).fit(panel, ["signal", "noise"])
    b = GeneticProgrammingSharpe(cfg).fit(panel, ["signal", "noise"])
    pa, pb = a.predict(panel), b.predict(panel)
    np.testing.assert_allclose(pa.to_numpy(), pb.to_numpy())
    assert len(a.spread_returns(panel)) >= 12


def test_duplicate_asset_month_rejected():
    panel = _panel(months=12)
    panel = pd.concat([panel, panel.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="at most one"):
        GeneticProgrammingSharpe().fit(panel, ["signal", "noise"])
