#!/usr/bin/env python3
"""Build and print the independent G6 Global Liquidity Cycle Monitor."""

import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_global_liquidity import (
    build_global_liquidity_proxy,
    latest_global_liquidity_snapshot,
)

DATA_DIR = os.path.join(ROOT, "data", "global_liquidity")


def read_input(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing {path}; run data/pull_42macro_global_liquidity_data.py first")
    return pd.read_csv(path)


def main():
    cbta = read_input("bis_cbta.csv")
    world_bank = read_input("world_bank.csv")
    move = read_input("move.csv")
    euro_area_m3 = read_input("ecb_euro_area_m3.csv")
    swiss_m3 = read_input("snb_swiss_m3.csv")
    china_m2 = read_input("china_m2.csv")
    boe_uk_m4 = read_input("boe_uk_m4.csv")
    panel = build_global_liquidity_proxy(
        cbta,
        world_bank,
        move,
        euro_area_m3=euro_area_m3,
        swiss_m3=swiss_m3,
        china_m2=china_m2,
        boe_uk_m4=boe_uk_m4,
    )
    snapshot = latest_global_liquidity_snapshot(panel)
    output = os.path.join(ROOT, "data", "global_liquidity_monitor.csv")
    panel.to_csv(output, index=False)
    print(f"GLOBAL_LIQUIDITY_LATEST={snapshot}")
    print("GLOBAL_LIQUIDITY_RECENT_HISTORY=")
    print(
        panel[
            [
                "year",
                "global_central_bank_assets_usd_bn",
                "global_broad_money_usd_bn",
                "global_fx_reserves_ex_gold_usd_bn",
                "wdi_broad_money_coverage",
                "wdi_fx_reserves_coverage",
                "direct_broad_money_missing",
                "switzerland_broad_money_source",
                "china_broad_money_source",
                "uk_broad_money_source",
                "direct_fx_reserves_missing",
                "global_liquidity_proxy_usd_bn",
                "global_liquidity_yoy_pct",
                "global_liquidity_impulse_pp",
                "global_liquidity_growth_z10y",
                "move_annual_average",
                "volatility_adjusted_proxy_usd_bn",
            ]
        ]
        .tail(12)
        .to_string(index=False)
    )
    print(f"GLOBAL_LIQUIDITY_OUTPUT={output}")


if __name__ == "__main__":
    main()
