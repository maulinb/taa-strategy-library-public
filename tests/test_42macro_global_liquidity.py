#!/usr/bin/env python3
"""Synthetic tests for the independent G6 Global Liquidity Proxy."""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_global_liquidity import (
    build_global_liquidity_proxy,
    latest_global_liquidity_snapshot,
)


def make_inputs(start=2010, end=2025):
    cbta = []
    world_bank = []
    move = []
    direct_bis = ("US", "GB", "JP", "CN", "CH")
    direct_wb = ("USA", "GBR", "JPN", "CHN", "CHE")
    euro_members = (
        "AUT",
        "BEL",
        "HRV",
        "CYP",
        "EST",
        "FIN",
        "FRA",
        "DEU",
        "GRC",
        "IRL",
        "ITA",
        "LVA",
        "LTU",
        "LUX",
        "MLT",
        "NLD",
        "PRT",
        "SVK",
        "SVN",
        "ESP",
    )
    for year in range(start, end + 1):
        growth = year - start
        for i, (iso2, iso3) in enumerate(zip(direct_bis, direct_wb, strict=True)):
            cbta.append(
                {
                    "iso2": iso2,
                    "period": f"{year}-Q4",
                    "value_usd_bn": (100.0 + 25.0 * i) * (1.04**growth),
                }
            )
            world_bank.extend(
                [
                    {
                        "iso3": iso3,
                        "indicator": "FM.LBL.BMNY.GD.ZS",
                        "year": year,
                        "value": 80.0 + i,
                    },
                    {
                        "iso3": iso3,
                        "indicator": "NY.GDP.MKTP.CD",
                        "year": year,
                        "value": 1e12 * (1.05**growth),
                    },
                    {
                        "iso3": iso3,
                        "indicator": "FI.RES.XGLD.CD",
                        "year": year,
                        "value": 1e11 * (1.03**growth),
                    },
                ]
            )
        cbta.append(
            {
                "iso2": "XM",
                "period": f"{year}-Q4",
                "value_usd_bn": 150.0 * (1.04**growth),
            }
        )
        for iso3 in euro_members:
            world_bank.extend(
                [
                    {
                        "iso3": iso3,
                        "indicator": "FM.LBL.BMNY.GD.ZS",
                        "year": year,
                        "value": 80.0,
                    },
                    {
                        "iso3": iso3,
                        "indicator": "NY.GDP.MKTP.CD",
                        "year": year,
                        "value": 5e10 * (1.05**growth),
                    },
                ]
            )
        world_bank.append(
            {
                "iso3": "EMU",
                "indicator": "FI.RES.XGLD.CD",
                "year": year,
                "value": 1e11 * (1.03**growth),
            }
        )
        move.extend(
            [
                {"date": f"{year}-01-15", "value": 90.0},
                {"date": f"{year}-06-15", "value": 110.0},
                {"date": f"{year}-12-15", "value": 100.0},
            ]
        )
    return pd.DataFrame(cbta), pd.DataFrame(world_bank), pd.DataFrame(move)


def test_global_liquidity_proxy_sums_six_usd_components():
    cbta, world_bank, move = make_inputs(2024, 2025)
    panel = build_global_liquidity_proxy(cbta, world_bank, move)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    expected_cbta = sum((100.0 + 25.0 * i) * 1.04 for i in range(5)) + 150.0 * 1.04
    expected_broad_money = (
        sum((1e12 * 1.05) * (80.0 + i) / 100.0 / 1e9 for i in range(5)) + 20 * (5e10 * 1.05) * 80.0 / 100.0 / 1e9
    )
    expected_reserves = 6 * (1e11 * 1.03) / 1e9
    assert np.isclose(row["global_central_bank_assets_usd_bn"], expected_cbta)
    assert np.isclose(row["global_broad_money_usd_bn"], expected_broad_money)
    assert np.isclose(row["global_fx_reserves_ex_gold_usd_bn"], expected_reserves)
    assert np.isclose(
        row["global_liquidity_proxy_usd_bn"],
        expected_cbta + expected_broad_money + expected_reserves,
    )
    assert row["wdi_g6_coverage"] == 6
    assert row["euro_area_broad_money_member_count"] == 20


def test_ecb_m3_fills_missing_euro_area_world_bank_broad_money():
    cbta, world_bank, move = make_inputs(2024, 2025)
    euro_members = {
        "AUT",
        "BEL",
        "HRV",
        "CYP",
        "EST",
        "FIN",
        "FRA",
        "DEU",
        "GRC",
        "IRL",
        "ITA",
        "LVA",
        "LTU",
        "LUX",
        "MLT",
        "NLD",
        "PRT",
        "SVK",
        "SVN",
        "ESP",
    }
    world_bank = world_bank[~(world_bank["iso3"].isin(euro_members) & world_bank["indicator"].eq("FM.LBL.BMNY.GD.ZS"))]
    ecb = pd.DataFrame(
        [
            {"date": f"{year}-12-01", "m3_eur_mn": 1_000_000.0 + (year - 2024) * 100_000.0, "usd_per_eur": 1.1}
            for year in (2024, 2025)
        ]
    )
    panel = build_global_liquidity_proxy(cbta, world_bank, move, euro_area_m3=ecb)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    expected_euro_area_m3_usd_bn = 1_100_000.0 * 1.1 / 1000.0
    direct_broad_money = sum(1e12 * 1.05 * (80.0 + i) / 100.0 / 1e9 for i in range(5))
    assert np.isclose(
        row["global_broad_money_usd_bn"],
        direct_broad_money + expected_euro_area_m3_usd_bn,
    )
    assert row["euro_area_broad_money_source"] == "ECB_M3_USD"


def test_snb_m3_fills_missing_swiss_world_bank_broad_money():
    cbta, world_bank, move = make_inputs(2024, 2025)
    world_bank = world_bank[
        ~(world_bank["iso3"].eq("CHE") & world_bank["indicator"].eq("FM.LBL.BMNY.GD.ZS") & world_bank["year"].eq(2025))
    ]
    world_bank = pd.concat(
        [
            world_bank,
            pd.DataFrame([{"iso3": "CHE", "indicator": "PA.NUS.FCRF", "year": 2025, "value": 0.9}]),
        ],
        ignore_index=True,
    )
    swiss_m3 = pd.DataFrame([{"date": "2025-12-01", "m3_chf_mn": 1_200_000.0}])
    panel = build_global_liquidity_proxy(cbta, world_bank, move, swiss_m3=swiss_m3)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    swiss_m3_usd_bn = 1_200_000.0 / 0.9 / 1000.0
    other_direct_broad_money = sum(1e12 * 1.05 * (80.0 + i) / 100.0 / 1e9 for i in range(4))
    euro_area_broad_money = 20 * 5e10 * 1.05 * 80.0 / 100.0 / 1e9
    assert np.isclose(
        row["global_broad_money_usd_bn"],
        other_direct_broad_money + swiss_m3_usd_bn + euro_area_broad_money,
    )
    assert row["switzerland_broad_money_source"] == "SNB_M3_USD"
    assert row["wdi_broad_money_coverage"] == 6



def test_pboc_m2_and_boe_m4_fill_2025_broad_money_gaps():
    cbta, world_bank, move = make_inputs(2024, 2025)
    missing = world_bank["year"].eq(2025) & world_bank["indicator"].eq("FM.LBL.BMNY.GD.ZS")
    world_bank = world_bank[~(missing & world_bank["iso3"].isin(["CHN", "GBR"]))]
    fx_rows = pd.DataFrame(
        [
            {"iso3": "CHN", "indicator": "PA.NUS.FCRF", "year": 2025, "value": 7.2},
            {"iso3": "GBR", "indicator": "PA.NUS.FCRF", "year": 2025, "value": 0.8},
        ]
    )
    world_bank = pd.concat([world_bank, fx_rows], ignore_index=True)
    china_m2 = pd.DataFrame([{"date": "2025-12-31", "m2_cny_trn": 340.29}])
    boe_m4 = pd.DataFrame([{"date": "2025-12-31", "m4_gbp_mn": 3_231_546.0}])
    panel = build_global_liquidity_proxy(cbta, world_bank, move, china_m2=china_m2, boe_uk_m4=boe_m4)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    other_direct = sum(1e12 * 1.05 * (80.0 + i) / 100.0 / 1e9 for i in (0, 2, 4))
    china_usd_bn = 340.29 * 1000.0 / 7.2
    uk_usd_bn = 3_231_546.0 / 0.8 / 1000.0
    euro_area_broad_money = 20 * 5e10 * 1.05 * 80.0 / 100.0 / 1e9
    assert np.isclose(
        row["global_broad_money_usd_bn"],
        other_direct + china_usd_bn + uk_usd_bn + euro_area_broad_money,
    )
    assert row["china_broad_money_source"] == "PBOC_M2_USD"
    assert row["uk_broad_money_source"] == "BOE_M4_USD"
    assert row["wdi_broad_money_coverage"] == 6



def test_g6_complete_coverage_is_required_for_each_component():
    cbta, world_bank, move = make_inputs(2024, 2025)
    cbta = cbta[~((cbta["iso2"] == "CH") & (cbta["period"] == "2025-Q4"))]
    panel = build_global_liquidity_proxy(cbta, world_bank, move)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    assert row["cbta_g6_coverage"] == 5
    assert pd.isna(row["global_central_bank_assets_usd_bn"])
    assert pd.isna(row["global_liquidity_proxy_usd_bn"])


def test_move_adjustment_is_separate_and_uses_log10_move():
    cbta, world_bank, move = make_inputs(2024, 2025)
    panel = build_global_liquidity_proxy(cbta, world_bank, move)
    row = panel.loc[panel["year"] == 2025].iloc[0]
    assert np.isclose(row["move_annual_average"], 100.0)
    assert np.isclose(
        row["volatility_adjusted_proxy_usd_bn"],
        row["global_liquidity_proxy_usd_bn"] / 2.0,
    )


def test_growth_zscore_uses_only_prior_annual_observations():
    cbta, world_bank, move = make_inputs(2000, 2015)
    panel = build_global_liquidity_proxy(cbta, world_bank, move, zscore_years=3).set_index("year")
    assert pd.isna(panel.loc[2003, "global_liquidity_growth_z3y"])
    assert np.isfinite(panel.loc[2004, "global_liquidity_growth_z3y"])


def test_historical_proxy_is_invariant_to_future_input_changes():
    cbta, world_bank, move = make_inputs(2000, 2015)
    cutoff = 2010
    original = build_global_liquidity_proxy(cbta, world_bank, move)
    changed_cbta = cbta.copy()
    changed_wb = world_bank.copy()
    changed_move = move.copy()
    changed_cbta.loc[changed_cbta["period"].str[:4].astype(int) > cutoff, "value_usd_bn"] *= 1.5
    changed_wb.loc[changed_wb["year"] > cutoff, "value"] *= 0.5
    changed_move.loc[pd.to_datetime(changed_move["date"]).dt.year > cutoff, "value"] *= 2.0
    altered = build_global_liquidity_proxy(changed_cbta, changed_wb, changed_move)
    columns = [
        "global_liquidity_proxy_usd_bn",
        "global_liquidity_yoy_pct",
        "global_liquidity_impulse_pp",
    ]
    pd.testing.assert_frame_equal(
        original.loc[original["year"] <= cutoff, columns].reset_index(drop=True),
        altered.loc[altered["year"] <= cutoff, columns].reset_index(drop=True),
    )


def test_latest_snapshot_reports_component_shares_and_current_impulse():
    cbta, world_bank, move = make_inputs(1995, 2025)
    panel = build_global_liquidity_proxy(cbta, world_bank, move)
    snapshot = latest_global_liquidity_snapshot(panel)
    assert snapshot["year"] == 2025
    shares = snapshot["central_bank_assets_share"] + snapshot["broad_money_share"] + snapshot["fx_reserves_share"]
    assert np.isclose(shares, 1.0)
    assert np.isfinite(snapshot["global_liquidity_yoy_pct"])
