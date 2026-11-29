import io
import zipfile

import numpy as np
import pandas as pd

import research.sandbox.zakamulin_ten_dataset_tsmom as ten
from data.pull_french_tsmom_daily import parse_value_weighted_daily_archive


def _ten_asset_inputs():
    index = pd.date_range("2000-01-31", periods=24, freq="ME")
    columns = [f"P{i:02d}" for i in range(10)]
    values = np.tile(np.array([0.02] * 5 + [-0.01] * 5), (24, 1))
    industry_excess = pd.DataFrame(values, index=index, columns=columns)
    market_excess = pd.Series([0.01] * 12 + [-0.03] * 12, index=index, name="Mkt-RF")
    volatility = pd.DataFrame(0.05, index=index, columns=columns)
    return industry_excess, market_excess, volatility


def test_paper_universe_is_exactly_four_ten_portfolio_and_six_twentyfive_portfolio_datasets():
    assert len(ten.DATASET_SPECS) == 10
    counts = [spec["n_portfolios"] for spec in ten.DATASET_SPECS.values()]
    assert counts.count(10) == 4
    assert counts.count(25) == 6
    assert len(ten.MODE_REGISTRY) == 10


def test_french_daily_parser_reads_only_value_weighted_section_and_replaces_sentinels():
    csv_text = (
        "French daily test file\n"
        "Average Value Weighted Returns -- Daily\n"
        ",Lo 10,Hi 10\n"
        "20200102,1.00,2.00\n"
        "20200103,-99.99,3.00\n"
        "\n"
        "Average Equal Weighted Returns -- Daily\n"
        ",Lo 10,Hi 10\n"
        "20200102,4.00,5.00\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample.csv", csv_text)
    panel = parse_value_weighted_daily_archive(buffer.getvalue(), expected_portfolios=2)
    assert list(panel.columns) == ["Lo 10", "Hi 10"]
    assert panel.index[0] == pd.Timestamp("2020-01-02")
    assert np.isclose(panel.iloc[0, 0], 1.0)
    assert pd.isna(panel.iloc[1, 0])
    assert len(panel) == 2


def test_french_parser_selects_exact_deciles_from_expanded_univariate_archive():
    columns = [
        "<= 0",
        "Lo 30",
        "Med 40",
        "Hi 30",
        "Lo 20",
        "Qnt 2",
        "Qnt 3",
        "Qnt 4",
        "Hi 20",
        "Lo 10",
        "Dec 2",
        "Dec 3",
        "Dec 4",
        "Dec 5",
        "Dec 6",
        "Dec 7",
        "Dec 8",
        "Dec 9",
        "Hi 10",
    ]
    values = list(range(1, len(columns) + 1))
    csv_text = (
        "French daily test file\n"
        "Average Value Weighted Returns -- Daily\n"
        + ","
        + ",".join(columns)
        + "\n"
        + "20200102,"
        + ",".join(str(value) for value in values)
        + "\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample.csv", csv_text)
    panel = parse_value_weighted_daily_archive(buffer.getvalue(), expected_portfolios=10)
    assert list(panel.columns) == [
        "Lo 10",
        "Dec 2",
        "Dec 3",
        "Dec 4",
        "Dec 5",
        "Dec 6",
        "Dec 7",
        "Dec 8",
        "Dec 9",
        "Hi 10",
    ]
    assert panel.iloc[0].tolist() == [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0]


def test_french_parser_preserves_all_25_bivariate_portfolios_in_source_order():
    columns = [f"Portfolio {i:02d}" for i in range(1, 26)]
    values = list(range(1, 26))
    csv_text = (
        "French daily test file\n"
        "Average Value Weighted Returns -- Daily\n"
        + "," + ",".join(columns) + "\n"
        + "20200102," + ",".join(str(value) for value in values) + "\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample.csv", csv_text)
    panel = parse_value_weighted_daily_archive(buffer.getvalue(), expected_portfolios=25)
    assert list(panel.columns) == columns
    assert panel.iloc[0].tolist() == [float(value) for value in values]


def test_monthly_input_builder_uses_daily_excess_returns_for_ewma(monkeypatch):
    daily_index = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily_total = pd.DataFrame(
        {"A": [0.01, 0.02, -0.01, 0.03], "B": [0.02, 0.01, 0.01, 0.02]},
        index=daily_index,
    )
    daily_market = pd.Series([0.001, 0.002, -0.001, 0.003], index=daily_index)
    daily_rf = pd.Series([0.0001, 0.0001, 0.0001, 0.0001], index=daily_index)
    captured = {}

    def fake_ewma(daily_excess, decision_dates, **kwargs):
        captured["daily_excess"] = daily_excess.copy()
        return pd.DataFrame(0.10, index=decision_dates, columns=daily_total.columns)

    monkeypatch.setattr(ten, "ewma_annualized_volatility", fake_ewma)
    total, excess, market, rf, vol = ten.build_monthly_dataset_inputs(daily_total, daily_market, daily_rf)
    pd.testing.assert_frame_equal(
        captured["daily_excess"],
        daily_total.sub(daily_rf, axis=0),
    )
    assert len(total) == len(excess) == len(market) == len(rf) == len(vol) == 2
    assert np.isclose(excess.iloc[0, 0], total.iloc[0, 0] - rf.iloc[0])
    market_total = (1.0 + daily_market.iloc[:2] + daily_rf.iloc[:2]).prod() - 1.0
    monthly_rf = (1.0 + daily_rf.iloc[:2]).prod() - 1.0
    assert np.isclose(market.iloc[0], market_total - monthly_rf)
    assert not np.isclose(market.iloc[0], (1.0 + daily_market.iloc[:2]).prod() - 1.0)


def test_buy_and_hold_variants_do_not_require_momentum_warmup_and_volatility_scaling_is_uncapped():
    industry, market, volatility = _ten_asset_inputs()
    buy_hold, _ = ten.build_decision_weights(industry, market, volatility, "buy_hold")
    buy_hold_vol, _ = ten.build_decision_weights(industry, market, volatility, "buy_hold_vol")
    first = industry.index[0]
    assert np.allclose(buy_hold.loc[first, industry.columns], [0.1] * 10)
    assert np.isclose(buy_hold.loc[first, "CASH"], 0.0)
    date = industry.index[11]
    assert np.allclose(buy_hold_vol.loc[date, industry.columns], [0.2] * 10)
    assert np.isclose(buy_hold_vol.loc[date, "CASH"], -1.0)


def test_own_and_market_signals_use_exact_long_short_and_long_only_mappings():
    industry, market, volatility = _ten_asset_inputs()
    own_ls, _ = ten.build_decision_weights(industry, market, volatility, "own_longshort")
    own_lo, _ = ten.build_decision_weights(industry, market, volatility, "own_longonly")
    market_ls, _ = ten.build_decision_weights(industry, market, volatility, "market_longshort")
    market_lo, _ = ten.build_decision_weights(industry, market, volatility, "market_longonly")
    positive_date = industry.index[11]
    negative_date = industry.index[23]

    assert np.allclose(own_ls.loc[positive_date, industry.columns], [0.1] * 5 + [-0.1] * 5)
    assert np.allclose(own_lo.loc[positive_date, industry.columns], [0.1] * 5 + [0.0] * 5)
    assert np.isclose(own_lo.loc[positive_date, "CASH"], 0.5)
    assert np.allclose(market_ls.loc[negative_date, industry.columns], [-0.1] * 10)
    assert np.isclose(market_ls.loc[negative_date, "CASH"], 2.0)
    assert np.allclose(market_lo.loc[negative_date, industry.columns], [0.0] * 10)
    assert np.isclose(market_lo.loc[negative_date, "CASH"], 1.0)


def test_market_momentum_is_common_across_all_constituent_portfolios():
    industry, market, volatility = _ten_asset_inputs()
    weights, _ = ten.build_decision_weights(industry, market, volatility, "market_longonly")
    row = weights.loc[industry.index[11], industry.columns]
    assert np.allclose(row.to_numpy(), np.repeat(row.iloc[0], 10))


def test_future_monthly_returns_do_not_change_past_decision_weights():
    industry, market, volatility = _ten_asset_inputs()
    original, _ = ten.build_decision_weights(industry, market, volatility, "market_longshort")
    cutoff = industry.index[17]
    changed_industry = industry.copy()
    changed_market = market.copy()
    changed_industry.loc[changed_industry.index > cutoff] = 0.30
    changed_market.loc[changed_market.index > cutoff] = -0.50
    altered, _ = ten.build_decision_weights(changed_industry, changed_market, volatility, "market_longshort")
    pd.testing.assert_frame_equal(original.loc[:cutoff], altered.loc[:cutoff])


def test_base_algo_runner_applies_exactly_one_monthly_execution_lag(monkeypatch):
    industry_excess, market, volatility = _ten_asset_inputs()
    index = industry_excess.index
    rf = pd.Series(0.001, index=index)
    industry_total = industry_excess.add(rf, axis=0)
    inputs = (industry_total, industry_excess, market, rf, volatility)
    monkeypatch.setattr(ten, "load_dataset_inputs", lambda dataset_key: inputs)

    algo = ten.ZakamulinTenDatasetTSMOM(dataset="size", mode="market_longonly")
    assert "run" not in type(algo).__dict__
    result = algo.run(pd.DataFrame(), log_progress=False)

    decision = index[11]
    execution = index[12]
    held = result.B.loc[decision, industry_excess.columns]
    expected_relative = 1.0 + rf.loc[execution] + float((held * industry_excess.loc[execution]).sum())
    assert np.isclose(result.r.loc[execution], expected_relative, atol=1e-10)


def test_six_factor_alpha_is_annualized_monthly_ols_intercept():
    index = pd.period_range("1990-01", periods=120, freq="M")
    rng = np.random.default_rng(7318318)
    columns = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"]
    factors = pd.DataFrame(rng.normal(0.0, 0.03, (len(index), 6)), index=index, columns=columns)
    beta = np.array([0.4, 0.2, -0.1, 0.3, 0.15, 0.25])
    monthly_alpha = 0.0015
    y = pd.Series(
        monthly_alpha + factors.to_numpy() @ beta,
        index=index.to_timestamp(how="end").normalize(),
    )
    alpha = ten.estimate_six_factor_alpha(y, factors)
    assert np.isclose(alpha, monthly_alpha * 12.0, atol=1e-10)


def test_twelve_month_signal_includes_current_month_excess_return():
    index = pd.date_range("2000-01-31", periods=24, freq="ME")
    columns = [f"P{i:02d}" for i in range(10)]
    values = np.full((24, 10), 0.02)
    values[:11, :] = 0.01
    values[11, :] = -0.30
    industry = pd.DataFrame(values, index=index, columns=columns)
    market = pd.Series(0.02, index=index, name="Mkt-RF")
    market.iloc[:11] = 0.01
    market.iloc[11] = -0.30
    volatility = pd.DataFrame(0.05, index=index, columns=columns)

    weights, _ = ten.build_decision_weights(industry, market, volatility, "market_longonly")
    # At month 12, the 12-month average includes the -30% current month.
    # Omitting it would leave the signal positive and allocate 100% long.
    assert np.allclose(weights.loc[index[11], columns], 0.0)
    assert np.isclose(weights.loc[index[11], "CASH"], 1.0)
    # Once the -30% observation ages out of the 12-month window, the
    # signal becomes positive again and the strategy returns to full long.
    assert np.allclose(weights.loc[index[23], columns], 0.1)
    assert np.isclose(weights.loc[index[23], "CASH"], 0.0)
