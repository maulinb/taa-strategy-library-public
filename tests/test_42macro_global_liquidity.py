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

G6_BIS = ("US", "XM", "GB", "JP", "CN", "CH")
G6_WB = ("USA", "EMU", "GBR", "JPN", "CHN", "CHE")


def make_inputs(start=2010, end=2025):
    cbta = []
    world_bank = []
    move = []
    direct_bis = ("US", "GB", "JP", "CN", "CH")
    direct_wb = ("USA", "GBR", "JPN", "CHN", "CHE")
    euro_members = (
        "AUT", "BEL", "HRV", "CYP", "EST", "FIN", "FRA", "DEU", "GRC", "IRL",
        "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "PRT", "SVK", "SVN", "ESP",
    )
    for year in range(start, end + 1):
        for i, (iso2, iso3) in enumerate(zip(direct_bis, direct_wb)):
            cbta.append(
                {
                    "iso2": iso2,
                    "period": f"{year}-Q4",
                    "value_usd_bn": (100.0 + 25.0 * i) * (1.04 ** (year - start)),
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
                        "value": 1e12 * (1.05 ** (year - start)),
                    },
                    {
                        "iso3": iso3,
                        "indicator": "FI.RES.XGLD.CD",
                        "year": year,
                        "value": 1e11 * (1.03 ** (year - start)),
                    },
                ]
            )
        for i, iso3 in enumerate(euro_members):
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
                        "value": 5e10 * (1.05 ** (year - start)),
                    },
                ]
            )
        world_bank.append(
            {
                "iso3": "EMU",
                "indicator": "FI.RES.XGLD.CD",
                "year": year,
                "value": 1e11 * (1.03 ** (year - start)),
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

