#!/usr/bin/env python3
"""Synthetic tests for the independent Four Horsemen risk dashboard."""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_four_horsemen import (
    build_demographics,
    build_four_horsemen_dashboard,
    build_leverage,
    build_politics,
)


def make_wpp():
    rows = []
    values = {
        "AAA": {"base": 1000.0, "future": 900.0, "older": 450.0},
        "BBB": {"base": 1000.0, "future": 1100.0, "older": 330.0},
        "CCC": {"base": 1000.0, "future": 1000.0, "older": 400.0},
    }
    for iso3, item in values.items():
        for year in (2026, 2031):
            working = item["base"] if year == 2026 else item["future"]
            older = 300.0 if year == 2026 else item["older"]
            for age_start in range(15, 65, 5):
                rows.append(
                    {
                        "iso3": iso3,
                        "country": iso3,
                        "year": year,
                        "age_start": age_start,
                        "population": working / 10.0,
                    }
                )
            for age_start in (65, 70, 75):
                rows.append(
                    {
                        "iso3": iso3,
                        "country": iso3,
                        "year": year,
                        "age_start": age_start,
                        "population": older / 3.0,
                    }
                )
    return pd.DataFrame(rows)


def make_bis():
    periods = pd.period_range("2021Q1", periods=21, freq="Q").astype(str)
    credit_rows = []
    dsr_rows = []
    for iso3, latest_credit, latest_dsr in (
        ("AAA", 125.0, 30.0),
        ("BBB", 80.0, 12.0),
        ("CCC", 102.0, 19.0),
    ):
        history = np.linspace(90.0, 100.0, 20)
        dsr_history = np.linspace(16.0, 20.0, 20)
        for i, period in enumerate(periods):
            credit_rows.append(
                {
                    "iso3": iso3,
                    "period": period,
                    "value": history[i] if i < 20 else latest_credit,
                }
            )
            dsr_rows.append(
                {
                    "iso3": iso3,
                    "period": period,
                    "value": dsr_history[i] if i < 20 else latest_dsr,
                }
            )
    return pd.DataFrame(credit_rows), pd.DataFrame(dsr_rows)


def make_world_bank():
    rows = []
    values = {
        "AAA": {"gini": 45.0, "ca": -4.0, "fiscal": -8.0},
        "BBB": {"gini": 30.0, "ca": 2.0, "fiscal": 1.0},
        "CCC": {"gini": 37.0, "ca": -1.0, "fiscal": -4.0},
    }
    mapping = {
        "gini": "SI.POV.GINI",
        "ca": "BN.CAB.XOKA.GD.ZS",
        "fiscal": "GC.NLD.TOTL.GD.ZS",
    }
    for iso3, item in values.items():
        for metric, indicator in mapping.items():
            rows.append(
                {
                    "iso3": iso3,
                    "country": iso3,
                    "indicator": indicator,
                    "year": 2024,
                    "value": item[metric],
                }
            )
    return pd.DataFrame(rows)


def make_ilo():
    return pd.DataFrame(
        [
            {"iso3": "AAA", "year": 2025, "value": 68.0},
            {"iso3": "BBB", "year": 2025, "value": 82.0},
            {"iso3": "CCC", "year": 2025, "value": 75.0},
        ]
    )


def test_demographics_uses_five_year_forward_dependency_and_working_age_cagr():
    result = build_demographics(make_wpp()).set_index("iso3")
    assert np.isclose(result.loc["AAA", "old_age_dependency_ratio_forward"], 50.0)
    assert np.isclose(result.loc["BBB", "old_age_dependency_ratio_forward"], 30.0)
    assert result.loc["AAA", "working_age_population_cagr_5y"] < 0.0
    assert result.loc["BBB", "working_age_population_cagr_5y"] > 0.0


def test_leverage_zscores_use_twenty_prior_quarters_not_current_value():
    credit, dsr = make_bis()
    result = build_leverage(credit, dsr).set_index("iso3")
    assert result.loc["AAA", "credit_gdp_z5y"] > 0.0
    assert result.loc["BBB", "credit_gdp_z5y"] < 0.0
    assert result.loc["AAA", "debt_service_z5y"] > 0.0
    assert result.loc["BBB", "debt_service_z5y"] < 0.0
    assert result.loc["AAA", "credit_gdp_history_quarters"] == 20


def test_leverage_requires_full_five_year_history():
    credit, dsr = make_bis()
    short_credit = credit[credit["period"] != credit["period"].iloc[-1]]
    result = build_leverage(short_credit, dsr).set_index("iso3")
    assert result["credit_gdp_z5y"].isna().all()


def test_politics_and_balance_of_payments_enforce_staleness_limits():
    world_bank = make_world_bank()
    world_bank.loc[
        (world_bank["iso3"] == "AAA")
        & (world_bank["indicator"] == "SI.POV.GINI"),
        "year",
    ] = 2010
    world_bank.loc[
        (world_bank["iso3"] == "AAA")
        & (world_bank["indicator"] == "BN.CAB.XOKA.GD.ZS"),
        "year",
    ] = 2020
    ilo = make_ilo()
    ilo.loc[ilo["iso3"] == "AAA", "year"] = 2019
    politics = (
        build_politics(world_bank, ilo, current_year=2026)
        .set_index("iso3")
        .reindex(["AAA", "BBB", "CCC"])
    )
    assert pd.isna(politics.loc["AAA", "gini"])
    assert pd.isna(politics.loc["AAA", "prime_age_epr"])
    bop = build_four_horsemen_dashboard(
        make_wpp(),
        *make_bis(),
        world_bank,
        make_ilo(),
        current_year=2026,
    ).set_index("iso3")
    assert pd.isna(bop.loc["AAA", "current_account_pct_gdp"])


def test_full_dashboard_ranks_worst_synthetic_country_as_highest_risk():
    credit, dsr = make_bis()
    dashboard = build_four_horsemen_dashboard(
        make_wpp(),
        credit,
        dsr,
        make_world_bank(),
        make_ilo(),
    ).set_index("iso3")
    assert dashboard.loc["AAA", "overall_risk_score"] > dashboard.loc[
        "CCC", "overall_risk_score"
    ]
    assert dashboard.loc["CCC", "overall_risk_score"] > dashboard.loc[
        "BBB", "overall_risk_score"
    ]
    assert dashboard.loc["AAA", "pillar_coverage"] == 4
    assert dashboard.loc["BBB", "demographics_risk_score"] < dashboard.loc[
        "AAA", "demographics_risk_score"
    ]


def test_overall_score_is_missing_without_all_four_pillars():
    credit, dsr = make_bis()
    world_bank = make_world_bank()
    world_bank = world_bank[world_bank["iso3"] != "CCC"]
    dashboard = build_four_horsemen_dashboard(
        make_wpp(), credit, dsr, world_bank, make_ilo()
    ).set_index("iso3")
    assert pd.isna(dashboard.loc["CCC", "overall_risk_score"])
    assert dashboard.loc["CCC", "pillar_coverage"] < 4
