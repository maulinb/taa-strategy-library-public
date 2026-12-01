#!/usr/bin/env python3
"""Independent public-data Global Liquidity Cycle Monitor.

The public 42 Macro presentation describes a G6 liquidity proxy as the sum of
central-bank balance sheets, broad money, and FX reserves excluding gold. A
later public slide adds a log-volatility denominator. This module implements
the transparent G6 sum and reports a separate MOVE-adjusted sensitivity;
neither is an exact Bloomberg/vendor reconstruction.
"""
import numpy as np
import pandas as pd

G6_BIS = ("US", "XM", "GB", "JP", "CN", "CH")
G6_WB = ("USA", "EMU", "GBR", "JPN", "CHN", "CHE")
EURO_AREA_MEMBERS = (
    "AUT", "BEL", "HRV", "CYP", "EST", "FIN", "FRA", "DEU", "GRC", "IRL",
    "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "PRT", "SVK", "SVN", "ESP",
)
WB_INDICATORS = {
    "FM.LBL.BMNY.GD.ZS": "broad_money_pct_gdp",
    "NY.GDP.MKTP.CD": "gdp_current_usd",
    "FI.RES.XGLD.CD": "fx_reserves_ex_gold_usd",
}


def _require_columns(frame, columns, label):
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{label} is missing required columns: {missing}")


def _g6_world_bank_annual(world_bank):
    _require_columns(
        world_bank, ["iso3", "indicator", "year", "value"], "World Bank data"
    )
    data = world_bank.copy()
    data["year"] = pd.to_numeric(data["year"], errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data[
        data["iso3"].isin((*G6_WB, *EURO_AREA_MEMBERS))
        & data["indicator"].isin(WB_INDICATORS)
    ].dropna(subset=["year", "value"])
    panel = data.pivot_table(
        index=["iso3", "year"],
        columns="indicator",
        values="value",
        aggfunc="last",
    ).reset_index()
    required = list(WB_INDICATORS)
    for column in required:
        if column not in panel.columns:
            panel[column] = np.nan
    panel["broad_money_usd_bn"] = (
        panel["NY.GDP.MKTP.CD"] * panel["FM.LBL.BMNY.GD.ZS"] / 100.0 / 1e9
    )
    panel["fx_reserves_ex_gold_usd_bn"] = panel["FI.RES.XGLD.CD"] / 1e9
    return panel


def _annual_world_bank_components(world_bank):
    panel = _g6_world_bank_annual(world_bank)
    direct_codes = set(G6_WB) - {"EMU"}
    rows = []
    for year, group in panel.groupby("year"):
        direct = group[group["iso3"].isin(direct_codes)].dropna(
            subset=["broad_money_usd_bn", "fx_reserves_ex_gold_usd_bn"]
        )
        direct_complete = set(direct["iso3"]) == direct_codes
        emu = group[group["iso3"] == "EMU"]
        emu_broad = (
            float(emu["broad_money_usd_bn"].iloc[-1])
            if not emu.empty and pd.notna(emu["broad_money_usd_bn"].iloc[-1])
            else np.nan
        )
        emu_fx = (
            float(emu["fx_reserves_ex_gold_usd_bn"].iloc[-1])
            if not emu.empty and pd.notna(emu["fx_reserves_ex_gold_usd_bn"].iloc[-1])
            else np.nan
        )
        euro_members = group[group["iso3"].isin(EURO_AREA_MEMBERS)]
        euro_money = euro_members.dropna(subset=["broad_money_usd_bn"])
        euro_fx = euro_members.dropna(subset=["fx_reserves_ex_gold_usd_bn"])
        euro_money_count = int(euro_money["iso3"].nunique())
        euro_fx_count = int(euro_fx["iso3"].nunique())
        if pd.isna(emu_broad) and euro_money_count >= 15:
            emu_broad = float(euro_money["broad_money_usd_bn"].sum())
            emu_broad_source = f"member_sum_{euro_money_count}"
        else:
            emu_broad_source = "EMU_aggregate" if pd.notna(emu_broad) else "missing"
        if pd.isna(emu_fx) and euro_fx_count >= 15:
            emu_fx = float(euro_fx["fx_reserves_ex_gold_usd_bn"].sum())
            emu_fx_source = f"member_sum_{euro_fx_count}"
        else:
            emu_fx_source = "EMU_aggregate" if pd.notna(emu_fx) else "missing"
        euro_complete = pd.notna(emu_broad) and pd.notna(emu_fx)
        coverage = int(direct["iso3"].nunique()) + int(euro_complete)
        complete = direct_complete and euro_complete
        rows.append(
            {
                "year": int(year),
                "global_broad_money_usd_bn": (
                    float(direct["broad_money_usd_bn"].sum()) + emu_broad
                    if complete
                    else np.nan
                ),
                "global_fx_reserves_ex_gold_usd_bn": (
                    float(direct["fx_reserves_ex_gold_usd_bn"].sum()) + emu_fx
                    if complete
                    else np.nan
                ),
                "wdi_g6_coverage": coverage,
                "euro_area_broad_money_member_count": euro_money_count,
                "euro_area_fx_reserves_member_count": euro_fx_count,
                "euro_area_broad_money_source": emu_broad_source,
                "euro_area_fx_reserves_source": emu_fx_source,
            }
        )
    return pd.DataFrame(rows)

