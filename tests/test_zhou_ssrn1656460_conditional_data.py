from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from research.sandbox.prepare_zhou_ssrn1656460_conditional_factors import (
    align_monthly_to_daily,
    build_conditional_predictor_panel,
    build_nber_recession,
    parse_baker_wurgler_sentiment,
    parse_fred_default_spread,
    parse_nber_recession,
    parse_pastor_stambaugh_liquidity,
)


def test_baker_wurgler_parser_differences_historical_composite_levels():
    levels = pd.DataFrame(
        {
            "yearmo": [196501, 196502, 196503, 196504],
            "SENT": [0.10, 0.35, 0.20, np.nan],
            "SENT^": [0.05, 0.15, 0.10, np.nan],
        }
    )
    out = parse_baker_wurgler_sentiment(levels)
    assert np.isnan(out["SentimentChange"].iloc[0])
    assert out["SentimentChange"].iloc[1] == pytest.approx(0.25)
    assert out["SentimentChange"].iloc[2] == pytest.approx(-0.15)
    assert out["SentimentChangeOrthogonalized"].iloc[1] == pytest.approx(0.10)
    assert out["SentimentChangeOrthogonalized"].iloc[2] == pytest.approx(-0.05)
    assert np.isnan(out["SentimentChange"].iloc[3])


def test_baker_wurgler_parser_accepts_explicit_change_columns():
    source = pd.DataFrame(
        {
            "yearmo": [196501, 196502, 196503],
            "DELTA_SENT": [0.01, -0.02, 0.03],
            "DELTA_SENT_ORTH": [0.02, -0.01, 0.04],
        }
    )
    out = parse_baker_wurgler_sentiment(source)
    assert out.iloc[0, 0] == pytest.approx(0.01)
    assert out.iloc[1, 1] == pytest.approx(-0.01)


@pytest.mark.parametrize(
    "orth_column", ["DELTA_SENT_ORTH", "SENT_ORTH_CHANGE", "DSENT_ORTH"]
)
def test_baker_wurgler_parser_accepts_explicit_orthogonalized_change_aliases(
    orth_column,
):
    source = pd.DataFrame(
        {
            "YEARMO": [200001, 200002, 200003],
            "DELTA_SENT": [0.01, 0.02, 0.03],
            orth_column: [0.05, 0.08, 0.12],
        }
    )
    out = parse_baker_wurgler_sentiment(source)
    assert out["SentimentChangeOrthogonalized"].iloc[1] == pytest.approx(0.08)
    assert out["SentimentChangeOrthogonalized"].iloc[2] == pytest.approx(0.12)


def test_baker_wurgler_parser_requires_both_raw_and_orthogonalized_series():
    source = pd.DataFrame(
        {"YEARMO": [200001, 200002], "SENT": [0.1, 0.2]}
    )
    with pytest.raises(ValueError, match="orthogonalized sentiment"):
        parse_baker_wurgler_sentiment(source)


def test_pastor_stambaugh_parser_selects_traded_liq_v_and_keeps_aggregate():
    source = (
        "% LIQUIDITY FACTORS OF PASTOR AND STAMBAUGH\n"
        "% Month Agg Liq. Innov Liq (eq8) Traded Liq (LIQ_V)\n"
        "196801 -0.02 0.01 -99\n"
        "196802 -0.03 0.02 0.015\n"
        "196803 -0.01 -0.01 -0.005\n"
    )
    out = parse_pastor_stambaugh_liquidity(source)
    assert out.index[0] == pd.Timestamp("1968-01-01")
    assert np.isnan(out["Liquidity"].iloc[0])
    assert out["Liquidity"].iloc[1] == pytest.approx(0.015)
    assert out["LiquidityAggregate"].iloc[0] == pytest.approx(0.01)
    assert out["AggregateLiquidityLevel"].iloc[2] == pytest.approx(-0.01)


def test_fred_default_spread_is_baa_minus_aaa():
    source = pd.DataFrame(
        {
            "DATE": ["2000-01-01", "2000-02-01"],
            "AAA": [6.0, 6.2],
            "BAA": [7.5, 7.9],
        }
    )
    out = parse_fred_default_spread(source)
    assert out.iloc[0] == pytest.approx(1.5)
    assert out.iloc[1] == pytest.approx(1.7)


def test_nber_parser_accepts_fred_observation_date_header():
    source = pd.DataFrame(
        {
            "observation_date": ["2000-01-01", "2000-02-01", "2000-03-01"],
            "USREC": [0, 1, 1],
        }
    )
    out = parse_nber_recession(source)
    assert list(out.values) == [0, 1, 1]
    assert out.index[1] == pd.Timestamp("2000-02-01")


def test_monthly_availability_lag_and_same_month_retrospective_state():
    monthly = pd.Series(
        [1.0, 2.0],
        index=pd.to_datetime(["2000-01-31", "2000-02-29"]),
        name="signal",
    )
    daily = pd.bdate_range("2000-01-03", "2000-04-28")
    lagged = align_monthly_to_daily(monthly, daily, lag_months=1)
    same_month = align_monthly_to_daily(monthly, daily, lag_months=0)
    assert lagged.loc["2000-01"].isna().all()
    assert (lagged.loc["2000-02"] == 1.0).all()
    assert (lagged.loc["2000-03"] == 2.0).all()
    assert (same_month.loc["2000-01"] == 1.0).all()
    assert (same_month.loc["2000-02"] == 2.0).all()
    with pytest.raises(ValueError):
        align_monthly_to_daily(monthly, daily, lag_months=-1)


def test_conditional_panel_has_causal_predictors_and_retrospective_nber():
    daily = pd.bdate_range("2000-01-03", "2000-05-31")
    sentiment = pd.DataFrame(
        {
            "SentimentChange": [0.1, 0.2, 0.3],
            "SentimentChangeOrthogonalized": [0.05, 0.1, 0.15],
        },
        index=pd.to_datetime(["2000-01-31", "2000-02-29", "2000-03-31"]),
    )
    liquidity = pd.DataFrame(
        {
            "Liquidity": [0.01, 0.02, 0.03],
            "LiquidityAggregate": [0.04, 0.05, 0.06],
        },
        index=pd.to_datetime(["2000-01-31", "2000-02-29", "2000-03-31"]),
    )
    default = pd.Series(
        [1.0, 1.1, 1.2],
        index=pd.to_datetime(["2000-01-31", "2000-02-29", "2000-03-31"]),
    )
    recession = pd.Series(
        [0, 1, 0],
        index=pd.to_datetime(["2000-01-01", "2000-02-01", "2000-03-01"]),
    )
    out = build_conditional_predictor_panel(
        daily, sentiment, liquidity, default, recession
    )
    assert len(out) == len(daily)
    assert out.loc["2000-01", "SentimentChange"].isna().all()
    assert (out.loc["2000-02", "SentimentChange"] == 0.1).all()
    assert (out.loc["2000-03", "Liquidity"] == 0.02).all()
    assert (
        out["LiquidityTradedProxy"].equals(out["Liquidity"])
    )
    assert (out.loc["2000-01", "NBER_Recession"] == 0).all()
    assert (out.loc["2000-02", "NBER_Recession"] == 1).all()
    assert (out.loc["2000-03", "NBER_Recession"] == 0).all()

def test_nber_recession_builder_uses_peak_plus_one_month_through_trough():
    out = build_nber_recession("1969-12-01", "2009-07-01")
    assert out.loc["1969-12-01"] == 0.0
    assert out.loc["1970-01-01"] == 1.0
    assert out.loc["1970-11-01"] == 1.0
    assert out.loc["1970-12-01"] == 0.0
    assert out.loc["2007-12-01"] == 0.0
    assert out.loc["2008-01-01"] == 1.0
    assert out.loc["2009-06-01"] == 1.0
    assert out.loc["2009-07-01"] == 0.0



def test_conditional_panel_withholds_unverified_sentiment_vintage():
    daily = pd.bdate_range("2000-01-03", "2000-02-29")
    liquidity = pd.DataFrame(
        {
            "Liquidity": [0.01, 0.02],
            "LiquidityAggregate": [0.04, 0.05],
        },
        index=pd.to_datetime(["2000-01-31", "2000-02-29"]),
    )
    default = pd.Series([1.0, 1.1], index=liquidity.index)
    recession = pd.Series(
        [0, 1], index=pd.to_datetime(["2000-01-01", "2000-02-01"])
    )
    out = build_conditional_predictor_panel(
        daily, None, liquidity, default, recession
    )
    assert out["SentimentChange"].isna().all()
    assert out["SentimentChangeOrthogonalized"].isna().all()
    assert out["DefaultSpread"].notna().any()
    assert out["Liquidity"].notna().any()
