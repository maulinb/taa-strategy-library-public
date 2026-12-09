import numpy as np
import pandas as pd
import pytest

import research.sandbox.zakamulin_robust_moving_average as module
from data import pull_historical_us_rf as historical_rf_module

from research.sandbox.zakamulin_robust_moving_average import (
    ROBUST_DECAY,
    ZakamulinRobustMovingAverage,
    build_decision_weights,
    convex_ema_price_change_indicator,
    price_change_indicator,
    align_historical_risk_free,
    apply_one_way_turnover_cost,
    monthly_performance_stats,
)


def test_convex_ema_uses_current_and_prior_price_changes_with_paper_weights():
    idx = pd.date_range("2000-01-31", periods=6, freq="ME")
    prices = pd.Series([100, 101, 103, 102, 106, 107], index=idx, dtype=float)
    indicator = convex_ema_price_change_indicator(prices, window=3, decay=0.5)
    # At t=3, changes ordered latest-to-oldest are -1, +2, +1.
    expected = (1.0 * -1.0 + 0.5 * 2.0 + 0.25 * 1.0) / 1.75
    assert np.isclose(indicator.iloc[3], expected)
    assert indicator.iloc[:3].isna().all()


def test_paper_robust_decay_is_fixed_and_comparator_weights_are_distinct():
    idx = pd.date_range("2000-01-31", periods=15, freq="ME")
    prices = pd.Series(np.arange(100.0, 115.0), index=idx)
    robust = convex_ema_price_change_indicator(prices, 4, 0.87)
    equal = price_change_indicator(prices, 4, "equal")
    linear = price_change_indicator(prices, 4, "linear")
    assert robust.notna().sum() == len(prices) - 4
    assert equal.notna().sum() == len(prices) - 4
    assert linear.notna().sum() == len(prices) - 4
    assert ROBUST_DECAY == 0.87
    assert np.allclose(robust.dropna(), equal.dropna())
    assert np.allclose(linear.dropna(), equal.dropna())


def test_signal_is_causal_under_future_price_perturbation():
    idx = pd.date_range("2000-01-31", periods=30, freq="ME")
    rng = np.random.default_rng(2612307)
    prices = pd.Series(100 * np.cumprod(1 + rng.normal(0.005, 0.04, len(idx))), index=idx)
    original = convex_ema_price_change_indicator(prices, 12)
    cutoff = idx[19]
    changed = prices.copy()
    changed.loc[changed.index > cutoff] *= 1.7
    altered = convex_ema_price_change_indicator(changed, 12)
    pd.testing.assert_series_equal(original.loc[:cutoff], altered.loc[:cutoff])


def test_modes_create_long_cash_decision_weights_and_exactly_one_framework_lag(monkeypatch):
    idx = pd.date_range("2000-01-31", periods=40, freq="ME")
    prices = pd.Series(np.linspace(100, 140, len(idx)), index=idx)
    weights = build_decision_weights(prices, "zakamulin_2612307_robust_k12")
    assert weights.loc[idx[12]:, "MARKET"].notna().all()
    assert (weights.loc[idx[12]:, "MARKET"] == 1.0).all()
    assert (weights.loc[idx[12]:, "CASH"] == 0.0).all()

    market_total = pd.Series(0.01, index=idx)
    rf = pd.Series(0.001, index=idx)
    inputs = pd.DataFrame({"P": prices, "D": 1.0}, index=idx)
    monkeypatch.setattr(
        ZakamulinRobustMovingAverage,
        "load_monthly_inputs",
        staticmethod(lambda: (inputs, market_total, rf)),
    )
    algo = ZakamulinRobustMovingAverage(mode="zakamulin_2612307_robust_k12")
    assert "run" not in type(algo).__dict__
    result = algo.run(pd.DataFrame(), log_progress=False)
    decision_date = idx[12]
    execution_date = idx[13]
    assert np.isclose(result.B.loc[decision_date, "MARKET"], 1.0)
    assert np.isclose(result.r.loc[execution_date], 1.01)



def test_historical_rf_alignment_requires_complete_short_term_bill_series():
    idx = pd.date_range("1875-01-31", periods=3, freq="ME")
    source = pd.DataFrame(
        {"risk_free_return": [0.001, 0.002, 0.003]},
        index=idx,
    )
    got = align_historical_risk_free(idx, source)
    np.testing.assert_allclose(got.to_numpy(), [0.001, 0.002, 0.003])
    with pytest.raises(ValueError, match="risk_free_return"):
        align_historical_risk_free(idx, pd.DataFrame({"Rate": [3.0] * 3}, index=idx))


def test_historical_rf_builder_matches_paper_pre1920_regression_and_starts_1857(monkeypatch):
    cp_index = pd.date_range("1857-01-31", "1971-12-31", freq="ME")
    middle_index = pd.date_range("1920-01-31", "1933-12-31", freq="ME")
    post_index = pd.date_range("1934-01-31", "2020-12-31", freq="ME")
    cp = pd.Series(8.81, index=cp_index)
    middle = pd.Series(3.0, index=middle_index)
    post = pd.Series(4.0, index=post_index)

    def fake_load_fred_series(series_id, column):
        if column == "commercial_paper_percent":
            return cp.copy()
        if series_id == historical_rf_module.SERIES["treasury_1920_1933"]:
            return middle.copy()
        if series_id == historical_rf_module.SERIES["treasury_1934_onward"]:
            return post.copy()
        raise AssertionError(f"Unexpected FRED source: {series_id}, {column}")

    monkeypatch.setattr(historical_rf_module, "load_fred_series", fake_load_fred_series)
    panel = historical_rf_module.build_historical_rf()

    assert panel.index.min() == pd.Timestamp("1857-01-31")
    assert panel.index.max() == pd.Timestamp("2020-12-31")
    assert len(panel) == 164 * 12
    expected_pre1920_yield = -0.00039 + 0.9156 * 8.81 / 100.0
    assert panel.loc["1857-01-31", "annual_yield_decimal"] == pytest.approx(
        expected_pre1920_yield
    )
    assert panel.loc["1857-01-31", "risk_free_return"] == pytest.approx(
        expected_pre1920_yield / 12.0
    )
    assert panel.loc["1920-01-31", "risk_free_return"] == pytest.approx(0.03 / 12.0)
    assert panel.loc["1934-01-31", "risk_free_return"] == pytest.approx(0.04 / 12.0)
    assert panel.loc["1857-01-31", "source"] == (
        "Paper-regression estimate from New York commercial paper"
    )
    assert panel.notna().all().all()


def test_monthly_loader_uses_historical_tbill_not_shiller_long_rate_and_stops_2014(monkeypatch):
    idx = pd.date_range("1874-12-31", "2015-01-31", freq="ME")
    frame = pd.DataFrame(
        {
            "Date": idx,
            "P": np.linspace(10.0, 100.0, len(idx)),
            "D": np.full(len(idx), 1.0),
            # Deliberately very different: Shiller Rate is a long-term rate,
            # not the short-term Treasury-bill return used by the paper.
            "Rate": np.full(len(idx), 12.0),
        }
    )
    rf_idx = pd.date_range("1875-01-31", "2014-12-31", freq="ME")
    rf_frame = pd.DataFrame({"risk_free_return": np.full(len(rf_idx), 0.001)}, index=rf_idx)
    monkeypatch.setattr(module, "ensure_cache", lambda _name: None)
    monkeypatch.setattr(module.pd, "read_csv", lambda *args, **kwargs: frame.copy())
    monkeypatch.setattr(module.pd, "read_parquet", lambda *args, **kwargs: rf_frame.copy())

    inputs, market, rf = module.ZakamulinRobustMovingAverage.load_monthly_inputs()
    assert inputs.index.min() == pd.Timestamp("1875-01-31")
    assert inputs.index.max() == pd.Timestamp("2014-12-31")
    assert market.index.equals(inputs.index)
    np.testing.assert_allclose(rf.to_numpy(), 0.001)
    assert not np.isclose(rf.iloc[0], 12.0 / 1200.0)


def test_one_way_cost_is_charged_on_following_month_signal_flip_only():
    idx = pd.date_range("2020-01-31", periods=4, freq="ME")
    weights = pd.DataFrame(
        {"MARKET": [0.0, 1.0, 1.0, 0.0], "CASH": [1.0, 0.0, 0.0, 1.0]},
        index=idx,
    )
    market = pd.Series([0.10, 0.20, -0.10, 0.05], index=idx)
    rf = pd.Series(0.001, index=idx)
    result = apply_one_way_turnover_cost(weights, market, rf, one_way_cost=0.005)
    assert np.isnan(result["net_return"].iloc[0])
    assert result["turnover"].iloc[1] == 0.0
    assert result["turnover"].iloc[2] == 1.0
    assert np.isclose(result["net_return"].iloc[2], market.iloc[2] - 0.005)
    assert result["turnover"].iloc[3] == 0.0


def test_cost_sensitivity_stats_report_monthly_turnover_and_excess_sharpe():
    idx = pd.date_range("2020-01-31", periods=5, freq="ME")
    backtest = pd.DataFrame(
        {
            "net_return": [0.01, 0.02, -0.01, 0.015, 0.005],
            "excess_return": [0.009, 0.019, -0.011, 0.014, 0.004],
            "turnover": [0.0, 1.0, 0.0, 1.0, 0.0],
        },
        index=idx,
    )
    stats = monthly_performance_stats(backtest)
    assert stats["observations"] == 5
    assert np.isfinite(stats["sharpe"])
    assert np.isclose(stats["average_monthly_one_way_turnover_pct"], 40.0)



def test_shiller_csv_mirror_maps_fields_and_excludes_price_only_extension():
    from data.pull_shiller_sp500_price_monthly import parse_shiller_csv_mirror

    csv_content = (
        "Date,SP500,Dividend,Earnings,Consumer Price Index,Long Interest Rate,"
        "Real Price,Real Dividend,Real Earnings,PE10\n"
        "2023-05-01,4100,58,170,302,3.60,100,1.4,4.1,30\n"
        "2023-06-01,4200,59,175,303,3.70,101,1.4,4.2,31\n"
        "2023-07-01,4300,0,0,304,3.80,102,0,0,32\n"
    ).encode("utf-8")
    parsed = parse_shiller_csv_mirror(csv_content)

    assert parsed.index.tolist() == [
        pd.Timestamp("2023-05-31"),
        pd.Timestamp("2023-06-30"),
    ]
    assert parsed.loc["2023-06-30", "P"] == pytest.approx(4200.0)
    assert parsed.loc["2023-06-30", "D"] == pytest.approx(59.0)
    assert parsed.loc["2023-06-30", "Rate"] == pytest.approx(3.70)



def test_paper_weighting_families_match_their_limiting_shapes():
    from research.sandbox.zakamulin_robust_moving_average import paper_weighting_scheme

    np.testing.assert_allclose(paper_weighting_scheme(6, 0.0, "convex"), [1, 0, 0, 0, 0, 0])
    np.testing.assert_allclose(paper_weighting_scheme(6, 0.0, "concave"), np.full(6, 1 / 6))
    expected = np.array(
        [sum(0.99**j for j in range(6 - i)) for i in range(6)],
        dtype=float,
    )
    expected /= expected.sum()
    np.testing.assert_allclose(
        paper_weighting_scheme(6, 0.99, "concave"),
        expected,
        atol=1e-12,
    )


def test_hump_ema_has_its_peak_at_short_window_lag():
    from research.sandbox.zakamulin_robust_moving_average import paper_weighting_scheme

    weights = paper_weighting_scheme(8, 0.8, "hump")
    assert np.isclose(weights.sum(), 1.0)
    assert int(np.argmax(weights)) == 2  # s=floor(8/4)=2; peak at lag s+1


def test_robust_selection_ranks_all_300_shapes_for_each_window_and_block():
    from research.sandbox.zakamulin_robust_moving_average import robust_selection_rankings

    price_idx = pd.date_range("1980-01-31", "2009-12-31", freq="ME")
    rng = np.random.default_rng(2612307)
    prices = pd.Series(
        100.0 + np.cumsum(rng.normal(0.5, 2.0, len(price_idx))),
        index=price_idx,
    )
    return_idx = pd.date_range("2000-01-31", "2009-12-31", freq="ME")
    market = pd.Series(rng.normal(0.008, 0.04, len(return_idx)), index=return_idx)
    rf = pd.Series(0.001, index=return_idx)

    detail, summary = robust_selection_rankings(
        prices,
        market,
        rf,
        first_block_year=2000,
        last_block_year=2000,
    )
    assert detail.shape[0] == 15 * 300
    assert summary.shape[0] == 300
    assert (summary["rank_observations"] == 15).all()
    grouped = detail.groupby(["window", "block_start_year"])
    assert grouped.size().eq(300).all()
    assert grouped["rank"].min().eq(1.0).all()
    assert grouped["rank"].max().eq(300.0).all()
    assert grouped["rank"].nunique().eq(300).all()
    assert summary.iloc[0]["family"] in {"convex", "concave", "hump"}
