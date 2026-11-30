import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_allstock import (
    GeneticProgrammingMaxSharpePortfolio,
    paper_allstock_generation_grid,
    select_allstock_validation_config,
)
from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import GPConfig


def _panel(seed=4, months=24, assets=30):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-31", periods=months, freq="ME")
    rows = []
    for date in dates:
        signal = rng.normal(size=assets)
        noise = rng.normal(size=assets)
        excess = 0.004 * signal + 0.01 * rng.normal(size=assets)
        for i in range(assets):
            rows.append({
                "date": date,
                "asset": f"S{i:03d}",
                "signal": signal[i],
                "noise": noise[i],
                "next_excess_ret": excess[i],
            })
    return pd.DataFrame(rows)


def _config(**kwargs):
    values = dict(
        population=8,
        generations=1,
        ensemble_runs=1,
        top_models=1,
        min_assets_per_month=10,
        random_state=19,
    )
    values.update(kwargs)
    return GPConfig(**values)


def test_allstock_weights_have_exact_requested_gross_exposure():
    panel = _panel()
    model = GeneticProgrammingMaxSharpePortfolio(_config()).fit(
        panel, ["signal", "noise"]
    )
    weights = model.portfolio_weights(panel, gross_exposure=0.5)
    gross = weights.groupby(panel["date"]).apply(lambda x: x.abs().sum())
    np.testing.assert_allclose(gross.to_numpy(), 0.5, atol=1e-10)
    full_gross = model.portfolio_weights(panel, gross_exposure=1.0)
    gross_full = full_gross.groupby(panel["date"]).apply(lambda x: x.abs().sum())
    np.testing.assert_allclose(gross_full.to_numpy(), 1.0, atol=1e-10)


def test_allstock_returns_use_excess_returns_and_do_not_require_market_cap():
    panel = _panel()
    model = GeneticProgrammingMaxSharpePortfolio(_config()).fit(
        panel, ["signal", "noise"]
    )
    returns = model.portfolio_returns(panel, gross_exposure=0.5)
    assert len(returns) == panel["date"].nunique()
    assert np.isfinite(returns.to_numpy()).all()


def test_allstock_fit_requires_next_month_excess_return():
    panel = _panel().drop(columns="next_excess_ret")
    with pytest.raises(ValueError, match="next_excess_ret"):
        GeneticProgrammingMaxSharpePortfolio(_config()).fit(panel, ["signal", "noise"])


def test_allstock_generation_grid_matches_appendix_a():
    grid = paper_allstock_generation_grid()
    assert [(c.population, c.generations) for c in grid] == [
        (200, 10), (200, 20), (200, 40)
    ]
    assert all(c.ensemble_runs == 5 and c.top_models == 5 for c in grid)


def test_allstock_validation_selection_requires_strictly_later_dates():
    training = _panel(seed=1, months=15)
    validation = _panel(seed=2, months=12)
    validation["date"] = pd.date_range(
        training["date"].max() + pd.offsets.MonthEnd(1),
        periods=12,
        freq="ME",
    ).repeat(validation["asset"].nunique())
    cfg = _config()
    selected, score = select_allstock_validation_config(
        training, validation, ["signal", "noise"], [cfg]
    )
    assert selected == cfg
    assert np.isfinite(score)
    with pytest.raises(ValueError, match="strictly before"):
        select_allstock_validation_config(
            training, training, ["signal", "noise"], [cfg]
        )



def test_allstock_weights_align_to_shuffled_input_index():
    panel = _panel().sample(frac=1.0, random_state=31)
    panel.index = np.arange(5000, 5000 + len(panel))
    model = GeneticProgrammingMaxSharpePortfolio(_config()).fit(
        panel, ["signal", "noise"]
    )
    weights = model.portfolio_weights(panel, gross_exposure=0.5)
    assert weights.index.equals(panel.index)
    gross = weights.groupby(panel["date"]).apply(lambda x: x.abs().sum())
    np.testing.assert_allclose(gross.to_numpy(), 0.5, atol=1e-10)
