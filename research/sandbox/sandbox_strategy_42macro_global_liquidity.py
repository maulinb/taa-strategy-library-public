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
WB_INDICATORS = {
    "FM.LBL.BMNY.GD.ZS": "broad_money_pct_gdp",
    "NY.GDP.MKTP.CD": "gdp_current_usd",
    "FI.RES.XGLD.CD": "fx_reserves_ex_gold_usd",
    "PA.NUS.FCRF": "local_currency_per_usd",
}


def _require_columns(frame, columns, label):
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{label} is missing required columns: {missing}")


def _g6_world_bank_annual(world_bank):
    _require_columns(world_bank, ["iso3", "indicator", "year", "value"], "World Bank data")
    data = world_bank.copy()
    data["year"] = pd.to_numeric(data["year"], errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data[data["iso3"].isin((*G6_WB, *EURO_AREA_MEMBERS)) & data["indicator"].isin(WB_INDICATORS)].dropna(
        subset=["year", "value"]
    )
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
    panel["broad_money_usd_bn"] = panel["NY.GDP.MKTP.CD"] * panel["FM.LBL.BMNY.GD.ZS"] / 100.0 / 1e9
    panel["fx_reserves_ex_gold_usd_bn"] = panel["FI.RES.XGLD.CD"] / 1e9
    return panel


def _annual_world_bank_components(world_bank, euro_area_m3=None, swiss_m3=None):
    panel = _g6_world_bank_annual(world_bank)
    direct_codes = set(G6_WB) - {"EMU"}
    ecb_annual = {}
    if euro_area_m3 is not None and not euro_area_m3.empty:
        _require_columns(euro_area_m3, ["date", "m3_eur_mn", "usd_per_eur"], "ECB euro-area M3 data")
        ecb = euro_area_m3.copy()
        ecb["date"] = pd.to_datetime(ecb["date"], errors="coerce")
        ecb["m3_eur_mn"] = pd.to_numeric(ecb["m3_eur_mn"], errors="coerce")
        ecb["usd_per_eur"] = pd.to_numeric(ecb["usd_per_eur"], errors="coerce")
        ecb = ecb.dropna(subset=["date", "m3_eur_mn", "usd_per_eur"])
        ecb = ecb[ecb["date"].dt.month == 12].sort_values("date")
        ecb_annual = {
            int(row.date.year): float(row.m3_eur_mn * row.usd_per_eur / 1000.0) for row in ecb.itertuples(index=False)
        }
    swiss_annual = {}
    if swiss_m3 is not None and not swiss_m3.empty:
        _require_columns(swiss_m3, ["date", "m3_chf_mn"], "SNB Swiss M3 data")
        swiss = swiss_m3.copy()
        swiss["date"] = pd.to_datetime(swiss["date"], errors="coerce")
        swiss["m3_chf_mn"] = pd.to_numeric(swiss["m3_chf_mn"], errors="coerce")
        swiss = swiss.dropna(subset=["date", "m3_chf_mn"])
        swiss = swiss[swiss["date"].dt.month == 12].sort_values("date")
        swiss_annual = {int(row.date.year): float(row.m3_chf_mn) for row in swiss.itertuples(index=False)}
    rows = []
    for year, group in panel.groupby("year"):
        direct = group[group["iso3"].isin(direct_codes)]
        direct_broad = direct.dropna(subset=["broad_money_usd_bn"])
        direct_fx = direct.dropna(subset=["fx_reserves_ex_gold_usd_bn"])
        broad_codes = set(direct_broad["iso3"])
        fx_codes = set(direct_fx["iso3"])
        direct_broad_total = float(direct_broad["broad_money_usd_bn"].sum())
        swiss_source = "World_Bank"
        if "CHE" not in broad_codes and int(year) in swiss_annual:
            che = group[group["iso3"] == "CHE"]
            chf_per_usd = (
                float(che["local_currency_per_usd"].iloc[-1])
                if not che.empty and pd.notna(che["local_currency_per_usd"].iloc[-1])
                else np.nan
            )
            if pd.notna(chf_per_usd) and chf_per_usd > 0:
                direct_broad_total += swiss_annual[int(year)] / chf_per_usd / 1000.0
                broad_codes.add("CHE")
                swiss_source = "SNB_M3_USD"
        direct_broad_complete = broad_codes == direct_codes
        direct_fx_complete = fx_codes == direct_codes
        emu = group[group["iso3"] == "EMU"]
        emu_broad_wb = (
            float(emu["broad_money_usd_bn"].iloc[-1])
            if not emu.empty and pd.notna(emu["broad_money_usd_bn"].iloc[-1])
            else np.nan
        )
        emu_broad = emu_broad_wb if pd.notna(emu_broad_wb) else ecb_annual.get(int(year), np.nan)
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
        elif pd.notna(emu_broad):
            emu_broad_source = "ECB_M3_USD" if pd.isna(emu_broad_wb) else "EMU_aggregate"
        else:
            emu_broad_source = "missing"
        if pd.isna(emu_fx) and euro_fx_count >= 15:
            emu_fx = float(euro_fx["fx_reserves_ex_gold_usd_bn"].sum())
            emu_fx_source = f"member_sum_{euro_fx_count}"
        else:
            emu_fx_source = "EMU_aggregate" if pd.notna(emu_fx) else "missing"
        euro_broad_complete = pd.notna(emu_broad)
        euro_fx_complete = pd.notna(emu_fx)
        broad_coverage = int(direct_broad["iso3"].nunique()) + int(euro_broad_complete)
        fx_coverage = int(direct_fx["iso3"].nunique()) + int(euro_fx_complete)
        rows.append(
            {
                "year": int(year),
                "global_broad_money_usd_bn": (
                    direct_broad_total + emu_broad if direct_broad_complete and euro_broad_complete else np.nan
                ),
                "switzerland_broad_money_source": swiss_source,
                "global_fx_reserves_ex_gold_usd_bn": (
                    float(direct_fx["fx_reserves_ex_gold_usd_bn"].sum()) + emu_fx
                    if direct_fx_complete and euro_fx_complete
                    else np.nan
                ),
                "wdi_g6_coverage": min(broad_coverage, fx_coverage),
                "wdi_broad_money_coverage": broad_coverage,
                "wdi_fx_reserves_coverage": fx_coverage,
                "direct_broad_money_missing": ";".join(sorted(direct_codes - broad_codes)),
                "direct_fx_reserves_missing": ";".join(sorted(direct_codes - fx_codes)),
                "euro_area_broad_money_member_count": euro_money_count,
                "euro_area_fx_reserves_member_count": euro_fx_count,
                "euro_area_broad_money_source": emu_broad_source,
                "euro_area_fx_reserves_source": emu_fx_source,
            }
        )
    return pd.DataFrame(rows)


def _annual_cbta_components(cbta):
    _require_columns(cbta, ["iso2", "period", "value_usd_bn"], "BIS CBTA data")
    data = cbta.copy()
    data["value_usd_bn"] = pd.to_numeric(data["value_usd_bn"], errors="coerce")
    data = data[data["iso2"].isin(G6_BIS)].dropna(subset=["period", "value_usd_bn"])
    data["year"] = pd.to_numeric(data["period"].astype(str).str[:4], errors="coerce")
    data = data.dropna(subset=["year"])
    data["year"] = data["year"].astype(int)
    data = data.sort_values(["iso2", "period"]).drop_duplicates(["iso2", "year"], keep="last")
    rows = []
    for year, group in data.groupby("year"):
        coverage = int(group["iso2"].nunique())
        rows.append(
            {
                "year": int(year),
                "global_central_bank_assets_usd_bn": (
                    float(group["value_usd_bn"].sum()) if set(group["iso2"]) == set(G6_BIS) else np.nan
                ),
                "cbta_g6_coverage": coverage,
            }
        )
    return pd.DataFrame(rows)


def _annual_move(move):
    if move is None or len(move) == 0:
        return pd.DataFrame(columns=["year", "move_annual_average"])
    _require_columns(move, ["date", "value"], "MOVE data")
    data = move.copy()
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data.dropna(subset=["date", "value"])
    data["year"] = data["date"].dt.year
    return data.groupby("year")["value"].mean().rename("move_annual_average").reset_index()


def build_global_liquidity_proxy(cbta, world_bank, move=None, zscore_years=10, euro_area_m3=None, swiss_m3=None):
    """Build the annual G6 global liquidity proxy and MOVE sensitivity.

    The main proxy is the sum of G6 central-bank assets, G6 broad money, and
    G6 FX reserves excluding gold, all expressed in USD billions. G6 is the
    US, euro area, UK, Japan, China, and Switzerland. World Bank broad money
    is converted to USD using broad money as a share of GDP times current-USD
    GDP. A complete six-economy observation is required for every component.
    """
    if int(zscore_years) < 3:
        raise ValueError("zscore_years must be at least three")
    cbta_annual = _annual_cbta_components(cbta)
    wb_annual = _annual_world_bank_components(world_bank, euro_area_m3=euro_area_m3, swiss_m3=swiss_m3)
    result = cbta_annual.merge(wb_annual, on="year", how="outer")
    result = result.sort_values("year").reset_index(drop=True)
    result = result.merge(_annual_move(move), on="year", how="left")
    component_columns = [
        "global_central_bank_assets_usd_bn",
        "global_broad_money_usd_bn",
        "global_fx_reserves_ex_gold_usd_bn",
    ]
    result["global_liquidity_proxy_usd_bn"] = result[component_columns].sum(axis=1, min_count=3)
    result["global_liquidity_yoy_pct"] = result["global_liquidity_proxy_usd_bn"].pct_change(fill_method=None) * 100.0
    result["global_liquidity_impulse_pp"] = result["global_liquidity_yoy_pct"].diff()
    prior_growth = result["global_liquidity_yoy_pct"].shift(1)
    prior_mean = prior_growth.rolling(int(zscore_years), min_periods=int(zscore_years)).mean()
    prior_std = prior_growth.rolling(int(zscore_years), min_periods=int(zscore_years)).std(ddof=1)
    zscore_column = f"global_liquidity_growth_z{int(zscore_years)}y"
    result[zscore_column] = (result["global_liquidity_yoy_pct"] - prior_mean) / prior_std.where(prior_std > 0)
    log_volatility = np.log10(result["move_annual_average"].where(result["move_annual_average"] > 1.0))
    result["volatility_adjusted_proxy_usd_bn"] = result["global_liquidity_proxy_usd_bn"] / log_volatility
    return result


def latest_global_liquidity_snapshot(panel):
    """Return the latest complete proxy observation and component shares."""
    if panel.empty:
        raise ValueError("Global liquidity panel is empty")
    complete = panel.dropna(
        subset=[
            "global_central_bank_assets_usd_bn",
            "global_broad_money_usd_bn",
            "global_fx_reserves_ex_gold_usd_bn",
            "global_liquidity_proxy_usd_bn",
        ]
    )
    if complete.empty:
        raise ValueError("No year has complete G6 global liquidity components")
    row = complete.iloc[-1]
    total = float(row["global_liquidity_proxy_usd_bn"])
    return {
        "year": int(row["year"]),
        "global_liquidity_proxy_usd_bn": total,
        "central_bank_assets_share": float(row["global_central_bank_assets_usd_bn"] / total),
        "broad_money_share": float(row["global_broad_money_usd_bn"] / total),
        "fx_reserves_share": float(row["global_fx_reserves_ex_gold_usd_bn"] / total),
        "global_liquidity_yoy_pct": float(row["global_liquidity_yoy_pct"]),
        "global_liquidity_impulse_pp": float(row["global_liquidity_impulse_pp"]),
        "growth_z10y": float(row["global_liquidity_growth_z10y"]),
        "move_annual_average": float(row["move_annual_average"]) if pd.notna(row["move_annual_average"]) else np.nan,
        "volatility_adjusted_proxy_usd_bn": float(row["volatility_adjusted_proxy_usd_bn"])
        if pd.notna(row["volatility_adjusted_proxy_usd_bn"])
        else np.nan,
    }
