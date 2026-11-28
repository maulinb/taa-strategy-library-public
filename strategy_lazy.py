#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lazy portfolios on the standard registry path.

SOURCE
------
Original research (Maulin, Jan 2026). 158 static allocation portfolios
defined in portfolios.py — equal-weight baskets, classic 60/40 variants,
factor tilts, and single-fund portfolios. No external paper; the
"paper" is the set of portfolio definitions themselves.

ALGORITHM INTUITION
-------------------
Pure periodic rebalancing: hold target weights, let them drift with
market moves, snap back to target every N trading days (63 = quarterly,
252 = annual). The simplest possible strategy — no signals, no timing.

WHEN IT WORKS / WHEN IT DOESN'T
-------------------------------
Works as a buy-and-hold baseline; diversified variants smooth single-asset
drawdowns. Doesn't adapt to regimes — a 60/40 holds 60/40 through a crash.

PAPER-UNIQUE ITEMS
------------------
Rebalance periods are 63 (quarterly) or 252 (annual) trading days, per
portfolio definition. One portfolio uses a zero-yield CASH leg (synthesized
as 1.0 in the runner, matching the pre-consolidation bespoke block).

DRAWDOWN ANATOMY
----------------
Varies by portfolio; see individual results. Equity-heavy variants tracked
the 2022 drawdown; bond-heavy variants were hit by the rate shock.

WHERE TO FIND RESULTS
---------------------
Full library run CSV, "Lazy: <name>" rows. portfolios.py holds descriptions.

MAINTENANCE NOTE FOR AI AGENTS
------------------------------
Identical contract wording in every file: modifying logic / thresholds /
universe / rebalance / data MUST update the matching sections above; stale
docs are worse than no docs; mark "needs review" over wrong.

Consolidation note (2026-10-15): lazy portfolios moved from the bespoke
runner block to the standard MODE_REGISTRY path. LAZY_MODE_REGISTRY is
built from portfolios.py at import. The "Lazy: <name>" label format is
preserved via LABEL_FORMAT so historical results stay comparable.
"""

from lazy_portfolios import portfolios as _portfolios
from lp_algo import LazyPortfolioAlgo

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Union of tickers used by the 158 lazy portfolios (lazy_portfolios.py); all verified present in data/taa_prices.csv. 'CASH' legs excluded (synthesized, not a price ticker).
DATA_SOURCES = {
    "yahoo": [
        "AAPL",
        "ADBE",
        "ADSK",
        "AGG",
        "AMZN",
        "APD",
        "AVDV",
        "AVUV",
        "BABA",
        "BCI",
        "BIDU",
        "BIL",
        "BND",
        "BNDW",
        "BNDX",
        "BSV",
        "BTC-USD",
        "BWX",
        "CL",
        "CRM",
        "CSCO",
        "DBC",
        "DGRO",
        "DGS",
        "DIG",
        "DLS",
        "EDV",
        "EEM",
        "EFA",
        "EFV",
        "EMR",
        "ETH-USD",
        "EWJ",
        "FNDE",
        "FREL",
        "FSTA",
        "FUTY",
        "GDE",
        "GLD",
        "GLDM",
        "GLW",
        "GOOG",
        "GOOGL",
        "GOVT",
        "GSG",
        "HDV",
        "HPQ",
        "HYG",
        "IAU",
        "IBM",
        "IDLV",
        "IEF",
        "IEFA",
        "IEI",
        "IEMG",
        "IGOV",
        "IJH",
        "IJR",
        "IJS",
        "IJT",
        "IMOM",
        "INTC",
        "IVOV",
        "IVV",
        "IWD",
        "IWM",
        "IWN",
        "IWO",
        "JNJ",
        "KMB",
        "KO",
        "LTPZ",
        "META",
        "MFDX",
        "MFEM",
        "MFUS",
        "MMM",
        "MSFT",
        "NFLX",
        "NTSX",
        "NVDA",
        "ORCL",
        "PDBC",
        "PDP",
        "PEY",
        "QCOM",
        "QMOM",
        "QQQ",
        "REM",
        "RPV",
        "RSBT",
        "RSST",
        "RSSY",
        "SCHD",
        "SCHH",
        "SCHO",
        "SCHP",
        "SCHR",
        "SCZ",
        "SGOL",
        "SHOP",
        "SHY",
        "SLYV",
        "SPSM",
        "SPY",
        "SPYD",
        "SSO",
        "STIP",
        "SWAN",
        "TAIL",
        "TCEHY",
        "TIP",
        "TLT",
        "TSLA",
        "TXN",
        "UBT",
        "UGL",
        "UPRO",
        "USHY",
        "USRT",
        "UST",
        "VB",
        "VBR",
        "VEA",
        "VEU",
        "VGIT",
        "VGK",
        "VGLT",
        "VGSH",
        "VIG",
        "VIGI",
        "VIOO",
        "VIOV",
        "VNQ",
        "VNQI",
        "VO",
        "VOO",
        "VPL",
        "VSS",
        "VT",
        "VTI",
        "VTIP",
        "VTV",
        "VV",
        "VWO",
        "VWOB",
        "VXUS",
        "VYM",
        "VYMI",
        "WMT",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# ──────────────────────────────────────────────────────────────────────────────
# Registry: one entry per lazy portfolio.
# Built from portfolios.py so the definitions stay in one place.
# ──────────────────────────────────────────────────────────────────────────────
LAZY_MODE_REGISTRY = {}
for _name, _cfg in _portfolios.items():
    LAZY_MODE_REGISTRY[_name] = {
        "weights": dict(_cfg["weights"]),
        "rebalance_period": _cfg.get("default_rebalance", 63),
        "tickers": list(_cfg["tickers"]),
        "description": _cfg.get("description", ""),
    }
del _name, _cfg


class LazyPortfolio(LazyPortfolioAlgo):
    """Lazy static-allocation portfolio on the registry path."""

    # Preserve the historical "Lazy: <name>" label format.
    LABEL_FORMAT = "Lazy: {mode}"

    @classmethod
    def from_registry(cls, mode, **kwargs):
        cfg = LAZY_MODE_REGISTRY[mode]
        return cls(cfg["weights"], cfg["rebalance_period"])

    def required_tickers(self):
        """Tickers needed for this portfolio (feeds runner discovery)."""
        return list(self.target_weights.index)
