#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Centralized definition of all ticker universes used across tactical asset allocation strategies.
Single source of truth — all strategy files should import from here.
Updated: October 5, 2026 — added Active Combined Asset (ACA) universe.
"""

from typing import List, Optional, Set

# =============================================================================
# 1. COMMON / SHARED TICKERS
# =============================================================================

BENCHMARKS = {"^GSPC", "SPY", "^IXIC"}  # S&P 500, SPY ETF, Nasdaq


GPM = {
    "risk": ["SPY", "QQQ", "IWM", "VGK", "EWJ", "EEM", "VNQ", "DBC", "GLD", "HYG", "LQD", "TLT"],
    "cp": ["IEF", "SHY"],
}

GPMV = {
    "risk": [
        "VFINX",
        "OTCFX",
        "VIMSX",
        "VEURX",
        "VPACX",
        "VEIEX",
        "VGSIX",
        "VGENX",
        "VGRLX",
        "VWEHX",
        "VWESX",
        "VUSTX",
        "PRNEX",
        "VGPMX",  # Risk proxies
    ],
    "cp": ["VFITX", "VFISX", "VBMFX"],  # Capital preservation
}

CASH_LIKE = {
    "VFISX",  # Vanguard Short-Term Treasury (mutual fund era)
    "SHY",  # iShares 1-3 Year Treasury Bond ETF
    "BIL",  # SPDR Bloomberg 1-3 Month T-Bill ETF
}

# =============================================================================
# 2. STRATEGY-SPECIFIC UNIVERSES
# =============================================================================

# ── Active Combined Asset (ACA) — Dick Stoken ──────────────────────────────
ACA = {
    "classic": {
        "label": "Stoken Active Combined Asset",
        "risky": ["SPY", "GLD", "VNQ"],
        "defensive": ["IEF", "TLT"],
        "cash": "BIL",
        "fallback_cash": "VFISX",
    },
    "daily_dynamic_bond": {
        "label": "Stoken's ACA - Daily [Dynamic Bond] (BestFolio card)",
        "risky": ["SPY", "GLD", "VNQ"],
        "defensive": ["IEF", "TLT"],
        "cash": "BIL",
        "fallback_cash": "VFISX",
    },
    "gold_sleeve": {
        "label": "ACA Gold Sleeve (GLD/TLT) standalone",
        "risky": ["GLD"],
        "defensive": ["TLT"],
        "cash": "BIL",
        "fallback_cash": "VFISX",
    },
    "reit_sleeve": {
        "label": "ACA REIT Sleeve (VNQ/IEF) standalone",
        "risky": ["VNQ"],
        "defensive": ["IEF"],
        "cash": "BIL",
        "fallback_cash": "VFISX",
    },
    "stocks_sleeve": {
        "label": "ACA Stocks Sleeve (SPY/IEF) standalone",
        "risky": ["SPY"],
        "defensive": ["IEF"],
        "cash": "BIL",
        "fallback_cash": "VFISX",
    },
}

# ── Classical Asset Allocation (CAA) — Keller, Butler & Kipnis 2015 ─────────
CAA = {
    "n8_core_tv10": {
        "label": "CAA N=8, TV 10% (paper universe, ETF proxies)",
        "risky": ["SPY", "EFA", "EEM", "XLK", "EWJ", "HYG"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.1,
    },
    "n8_core_tv5": {
        "label": "CAA N=8, TV 5% (paper universe, ETF proxies)",
        "risky": ["SPY", "EFA", "EEM", "XLK", "EWJ", "HYG"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
    "n16_broad_tv10": {
        "label": "CAA N=16, TV 10% (ETF approximation)",
        "risky": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "LQD", "HYG", "BWX", "EMB", "EWJ"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.1,
    },
    "n16_broad_tv5": {
        "label": "CAA N=16, TV 5% (ETF approximation)",
        "risky": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "LQD", "HYG", "BWX", "EMB", "EWJ"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
    "n16_broad_tv15": {
        "label": "CAA N=16, TV 15% (not a paper setting)",
        "risky": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "LQD", "HYG", "BWX", "EMB", "EWJ"],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.15,
    },
    "n39_extended_tv10": {
        "label": "CAA N=39, TV 10% (ETF approximation)",
        "risky": [
            "SPY",
            "QQQ",
            "IWM",
            "IWD",
            "IWF",
            "EFA",
            "EEM",
            "VGK",
            "VPL",
            "EWJ",
            "FXI",
            "INDA",
            "XLK",
            "XLF",
            "XLV",
            "XLE",
            "XLI",
            "XLP",
            "XLU",
            "XLY",
            "XLB",
            "XOP",
            "SMH",
            "SHY",
            "TLT",
            "TIP",
            "LQD",
            "HYG",
            "BND",
            "BWX",
            "EMB",
            "MUB",
            "GLD",
            "SLV",
            "DBC",
            "USO",
            "VNQ",
        ],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.1,
    },
    "n39_extended_tv5": {
        "label": "CAA N=39, TV 5% (ETF approximation)",
        "risky": [
            "SPY",
            "QQQ",
            "IWM",
            "IWD",
            "IWF",
            "EFA",
            "EEM",
            "VGK",
            "VPL",
            "EWJ",
            "FXI",
            "INDA",
            "XLK",
            "XLF",
            "XLV",
            "XLE",
            "XLI",
            "XLP",
            "XLU",
            "XLY",
            "XLB",
            "XOP",
            "SMH",
            "SHY",
            "TLT",
            "TIP",
            "LQD",
            "HYG",
            "BND",
            "BWX",
            "EMB",
            "MUB",
            "GLD",
            "SLV",
            "DBC",
            "USO",
            "VNQ",
        ],
        "uncapped": ["IEF", "BIL"],
        "risky_cap": 0.25,
        "target_vol": 0.05,
    },
}
CAA["n8"] = CAA["n8_core_tv10"]
CAA["n16"] = CAA["n16_broad_tv10"]
CAA["n39"] = CAA["n39_extended_tv10"]

# ── Kipp's Defensive Allocation (KDA) ────────────────────────────────────────
KDA = {
    "offensive": ["SPY", "VGK", "EWJ", "EEM", "VNQ", "RWX", "IEF", "TLT", "DBC", "GLD"],
    "canary": ["EEM", "AGG"],
    "cash": "SHY",
}

# ── Defensive Asset Allocation (DAA) ────────────────────────────────────────
DAA = {
    "risky": [
        "VFINX",
        "NAESX",
        "FDIVX",
        "VEIEX",
        "VGSIX",
        "VUSTX",
        "VWEHX",
        "VBMFX",
        "PCRIX",
        "VFITX",
    ],
    "canary": ["VEIEX", "VBMFX"],
    "cash": "VFISX",
    "gold_proxies": ["SCGDX", "SGGDX"],
}

# ── Hybrid Asset Allocation (HAA) ───────────────────────────────────────────
HAA = {
    "balanced_g8t4": {
        "offensive": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VFITX", "VUSTX"],
        "defensive": ["VFISX", "VFITX"],
        "canary": ["VIPSX"],
        "non_investable": ["VIPSX"],
    },
    "balanced_g9t4": {
        "offensive": ["VFINX", "QQQ", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VFITX", "VUSTX"],
        "defensive": ["VFISX", "VFITX"],
        "canary": ["VIPSX"],
        "non_investable": ["VIPSX"],
    },
    "simple_spy": {
        "offensive": ["VFINX"],
        "defensive": ["VFISX", "VFITX"],
        "canary": ["VIPSX"],
        "non_investable": ["VIPSX"],
    },
    "simple_qqq": {
        "offensive": ["QQQ"],
        "defensive": ["VFISX", "VFITX"],
        "canary": ["VIPSX"],
        "non_investable": ["VIPSX"],
    },
    "gold_g10t4": {
        "offensive": [
            "SPY",
            "QQQ",
            "IWM",
            "VEA",
            "VWO",
            "VNQ",
            "DBC",
            "IEF",
            "TLT",
            "GLDM",
        ],
        "defensive": ["IEF", "BIL"],
        "canary": ["TIP"],
        "non_investable": ["TIP"],
    },
    "gold_2x_ugl": {
        "offensive": [
            "SPY",
            "QQQ",
            "IWM",
            "VEA",
            "VWO",
            "VNQ",
            "DBC",
            "IEF",
            "TLT",
            "GLDM",
        ],
        "defensive": ["IEF", "BIL"],
        "canary": ["TIP"],
        "non_investable": ["TIP"],
        "execution": ["UGL"],
    },
    "simple_2x_qld": {
        "offensive": ["SPY"],
        "defensive": ["IEF", "BIL"],
        "canary": ["TIP"],
        "non_investable": ["TIP"],
        "execution": ["QLD"],
    },
}

# ── Bold Asset Allocation (BAA) ─────────────────────────────────────────────
BAA = {
    "baa_g12": {
        "label": "BAA Paper G12 (Balanced)",
        "offensive_assets": [
            "VFINX",
            "QQQ",
            "NAESX",
            "VGK",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "GLD",
            "VUSTX",
            "VWEHX",
            "VWESX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": ["VFINX", "VEIEX", "VGTSX", "VBMFX"],
        "top_offensive": 6,
        "top_defensive": 3,
        "use_trend_filter": False,
    },
    "baa_g12_t": {
        "label": "BAA G12 + 200D Trend Filter",
        "offensive_assets": [
            "VFINX",
            "QQQ",
            "NAESX",
            "VGK",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "GLD",
            "VUSTX",
            "VWEHX",
            "VWESX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": ["VFINX", "VEIEX", "VGTSX", "VBMFX"],
        "top_offensive": 6,
        "top_defensive": 3,
        "use_trend_filter": True,
    },
    "baa_g4": {
        "label": "BAA Paper G4 (Aggressive)",
        "offensive_assets": ["QQQ", "VEIEX", "VGTSX", "VBMFX"],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": ["VFINX", "VEIEX", "VGTSX", "VBMFX"],
        "top_offensive": 1,
        "top_defensive": 3,
        "use_trend_filter": False,
    },
    "baa_g4_t": {
        "label": "BAA G4 + 200D Trend Filter",
        "offensive_assets": ["QQQ", "VEIEX", "VGTSX", "VBMFX"],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": ["VFINX", "VEIEX", "VGTSX", "VBMFX"],
        "top_offensive": 1,
        "top_defensive": 3,
        "use_trend_filter": True,
    },
}

# ── Flexible Asset Allocation (FAA) ─────────────────────────────────────────
FAA = {"core": ["VTI", "VEA", "VWO", "BND", "SHY", "DBC", "VNQ"]}

# ── Protective Asset Allocation (PAA) ───────────────────────────────────────
PAA = {
    "aggressive": [
        "VTI",
        "EFA",
        "VEIEX",
        "VNQ",
        "DBC",
        "GLD",
        "TLT",
        "IEF",
    ],
    "safe": "VFISX",
}

# ── Resilient Asset Allocation (RAA) ────────────────────────────────────────
RAA = {
    "core": {
        "risky": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash": ["IEF", "TLT"],
        "canaries": ["VWO", "BND"],
    }
}

# ── Dividend & Growth Allocation (DGA) ──────────────────────────────────────
DGA = {
    "offensive": ["QQQ", "SCHD"],
    "defensive": ["BIL", "TLT", "DBC"],
    "canary": ["TIP"],
}

# ── Adaptive Asset Allocation (AAA) ─────────────────────────────────────────
AAA = {
    "primer_ex5": {
        "assets": ["SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "HYG", "LQD"],
        "safe": "SHY",
        "canaries": [],
    },
    "extended": {
        "assets": ["VTI", "VEA", "VWO", "VNQ", "DBC", "GLD", "TLT", "BND", "HYG", "LQD"],
        "safe": "SHY",
        "canaries": ["VWO", "BND"],
    },
}

# ── Ivy Portfolio ───────────────────────────────────────────────────────────
IVY = {
    "classic": {
        "assets": ["VTI", "VEU", "VNQ", "DBC", "IEF"],
        "safe": "SHY",
        "sma_period": 10,
    },
    "rotation": {
        "assets": ["VTI", "VEU", "VNQ", "DBC", "IEF"],
        "safe": "CASH",
        "momentum_periods": [3, 6, 12],
        "sma_period": 10,
    },
}

# ── Momentum Based Balancing – Virag (2014) ─────────────────────────────────
VIRAG = {
    "model1": {
        "label": "Equal Balance (Model 1)",
        "mode": 1,
        "assets": [
            "VFINX",
            "EFA",
            "EEM",
            "IYR",
            "RWX",
            "DBC",
            "GLD",
            "TLT",
            "LQD",
            "VFIAX",
            "IEF",
            "TIP",
            "IWM",
            "XLB",
        ],
        "cash": "CASH",
    },
    "model2": {
        "label": "Winners Only (Model 2)",
        "mode": 2,
        "assets": [
            "VFINX",
            "EFA",
            "EEM",
            "IYR",
            "RWX",
            "DBC",
            "GLD",
            "TLT",
            "LQD",
            "VFIAX",
            "IEF",
            "TIP",
            "IWM",
            "XLB",
        ],
        "cash": "CASH",
    },
    "model3": {
        "label": "Drop One (Model 3)",
        "mode": 3,
        "assets": [
            "VFINX",
            "EFA",
            "EEM",
            "IYR",
            "RWX",
            "DBC",
            "GLD",
            "TLT",
            "LQD",
            "VFIAX",
            "IEF",
            "TIP",
            "IWM",
            "XLB",
        ],
        "cash": "CASH",
    },
    "model4": {
        "label": "Drop Two (Model 4)",
        "mode": 4,
        "assets": [
            "VFINX",
            "EFA",
            "EEM",
            "IYR",
            "RWX",
            "DBC",
            "GLD",
            "TLT",
            "LQD",
            "VFIAX",
            "IEF",
            "TIP",
            "IWM",
            "XLB",
        ],
        "cash": "CASH",
    },
}

# ── Lethargic Asset Allocation (LAA) ────────────────────────────────────────
LAA = {
    "classic_laa": {
        "label": "Classic Keller LAA",
        "risky": ["QQQ", "IWD", "GLD", "IEF"],
        "defensive": ["SHY"],
        "static": ["IWD", "GLD", "IEF"],
        "canary": ["UNRATE", "SPY"],
    },
    "paper": {
        "label": "LAA Paper",
        "risky": ["VFINX", "NAESX", "VUSTX"],
        "defensive": ["VFISX"],
        "canary": ["UNRATE", "VFINX"],
        "unemployment_threshold": 0.5,
    },
    "gt": {
        "label": "LAA GT",
        "risky": ["VFINX", "NAESX", "VUSTX"],
        "defensive": ["VFISX"],
        "canary": ["UNRATE", "VFINX"],
        "unemployment_threshold": 0.4,
    },
    "gt60": {
        "label": "LAA GT 60/40",
        "risky": ["VFINX", "NAESX", "VUSTX"],
        "defensive": ["VFISX"],
        "canary": ["UNRATE", "VFINX"],
    },
    "gtpp": {
        "label": "LAA GT Permanent Portfolio",
        "risky": ["VFINX", "SCGDX", "VUSTX", "VFISX"],
        "defensive": ["VFISX"],
        "canary": ["UNRATE", "VFINX"],
    },
    "gtdual": {
        "label": "LAA GT Dual Momentum",
        "risky": ["VFINX", "NAESX", "VUSTX"],
        "defensive": ["VFISX"],
        "canary": ["UNRATE", "VFINX"],
    },
}

# ── Dual Momentum – Antonacci style ─────────────────────────────────────────
DUAL_MOMENTUM = {
    "dm_paper": {"label": "DM Paper", "us": "SPY", "intl": "VGTSX", "safe": "VUSTX", "lookback_months": 12},
}

# ── Vigilant Asset Allocation (VAA) ─────────────────────────────────────────
VAA = {
    "g12": {
        "label": "VAA Global 12 (G12/T2)",
        "offensive": [
            "VFINX",
            "NAESX",
            "QQQ",
            "VGTSX",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "USERX",
            "VUSTX",
            "VBMFX",
            "VIGRX",
        ],
        "defensive": ["VFISX", "VFITX", "VUSTX"],
        "canary": ["VFINX", "VGTSX"],
        "top_offensive": 2,
        "breadth_B": 4,
    },
}

# ── Vanguard Dual Momentum ──────────────────────────────────────────────────
VANGUARD_DUAL = {"assets": ["VWELX", "VWINX", "PRPFX", "VMNFX"], "safe": "^IRX"}

# ── Global Equities Momentum (GEM) variants ─────────────────────────────────
GEM = {
    "core": [
        "SPY",
        "VEU",
        "VEA",
        "VWO",
        "AGG",
        "BIL",
        "VFITX",
        "VUSTX",
    ]
}

# ── Global Tactical Asset Allocation (GTAA) variants ─────────────────────────
GTAA = {
    "gtaa_5_original": {"assets": ["VFINX", "VGTSX", "VFITX", "PCRIX", "VGSIX"], "safe": "VFISX"},
    "gtaa_5_faber_update": {"assets": ["VFINX", "VGTSX", "VFITX", "PCRIX", "VGSIX"], "safe": "VFISX"},
    "gtaa_5_modern_1m": {"assets": ["VFINX", "VGTSX", "VFITX", "PCRIX", "VGSIX"], "safe": "VFISX"},
    "gtaa_5_modern_3m": {"assets": ["VFINX", "VGTSX", "VFITX", "PCRIX", "VGSIX"], "safe": "VFISX"},
    "gtaa_top3_aggr": {
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "safe": "VFISX",
    },
    "gtaa_top6_aggr": {
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "safe": "VFISX",
    },
    "gtaa_top3_modern_1m": {
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "safe": "VFISX",
    },
    # PortfolioDB Oct 2026 batch — modern 13-asset ETF universe (Faber via PortfolioDB gtaa.py)
    "gtaa_agg6": {
        "assets": ["IWD", "MTUM", "IWN", "IWM", "EFA", "EEM", "IEF", "BWX", "LQD", "TLT", "DBC", "GLD", "VNQ"],
        "safe": "BIL",
    },
    "gtaa_agg3": {
        "assets": ["IWD", "MTUM", "IWN", "IWM", "EFA", "EEM", "IEF", "BWX", "LQD", "TLT", "DBC", "GLD", "VNQ"],
        "safe": "BIL",
    },
    "gtaa13": {
        "assets": ["IWD", "MTUM", "IWN", "EFA", "EEM", "IEF", "BWX", "LQD", "TLT", "DBC", "GLD", "VNQ"],
        "safe": "BIL",
    },
    "gtaa5": {"assets": ["SPY", "EFA", "IEF", "VNQ", "DBC"], "safe": "BIL"},
}

# ── Defense First — Thomas Carlson / AllocateSmartly ────────────────────────
DEFENSE_FIRST = {
    "exact": {
        "label": "Defense First (Carlson)",
        "defensive": ["TLT", "GLD", "DBC", "UUP"],
        "fallback": "SPY",
        "hurdle": "BIL",
    }
}

# ── BestFolio October 2026 batch ────────────────────────────────────────────
# VIX Adaptive Momentum — Andrew Miller (2017), via BestFolio Oct 2026
VIX_ADAPTIVE = {
    "top1": {
        "label": "VIX Adaptive Momentum Top 1",
        "funds": ["SPY", "VXF", "EFA", "AGG"],
        "cash": "BIL",
        "vix": "^VIX",
    },
    "top2": {
        "label": "VIX Adaptive Momentum Top 2",
        "funds": ["SPY", "VXF", "EFA", "AGG"],
        "cash": "BIL",
        "vix": "^VIX",
    },
}

# AWEA — u/Separate-Ad-9633 (r/LETFs), via BestFolio Oct 2026
AWEA = {
    "standard": {
        "label": "AWEA Standard",
        "book": {"TQQQ": 0.30, "MIDU": 0.15, "EDC": 0.15, "UTSL": 0.15, "UGL": 0.10, "SDCI": 0.15},
        "ladder": ["EDV", "GLD", "IEF", "BIL"],
    },
    "europe": {
        "label": "AWEA Europe (10pts to 3x Europe)",
        "book": {"TQQQ": 0.20, "EURL": 0.10, "MIDU": 0.15, "EDC": 0.15, "UTSL": 0.15, "UGL": 0.10, "SDCI": 0.15},
        "ladder": ["EDV", "GLD", "IEF", "BIL"],
    },
}

# Chimeric Asset Allocation — u/Separate-Ad-9633 (r/LETFs), via BestFolio Oct 2026
# NOTE: GLD is the assumed 10th offensive fund (see strategy_chimeric.py).
CHIMERIC = {
    "standard": {
        "label": "Chimeric Standard (partial retreat)",
        "offensive": ["TQQQ", "UPRO", "TNA", "EDC", "EURL", "ERX", "UGL", "TMF", "PDBC", "GLD"],
        "defensive": ["BIL", "IEF"],
        "canary": ["TIP"],
    },
    "full_retreat": {
        "label": "Chimeric Full Retreat",
        "offensive": ["TQQQ", "UPRO", "TNA", "EDC", "EURL", "ERX", "UGL", "TMF", "PDBC", "GLD"],
        "defensive": ["BIL", "IEF"],
        "canary": ["TIP"],
    },
}

# Five-Asset Momentum Rotation — Paper to Profit (2026) / Macijauskas & Maditinos (2014)
FIVE_ASSET = {
    "standard": {
        "label": "Five-Asset Momentum Rotation",
        "funds": ["VTI", "AGG", "VNQ", "DBC", "GLD"],
    }
}

# FAA BestFolio variant — Keller & van Putten (2012), 7-asset top-3 version
FAA_BESTFOLIO = {
    "top3": {
        "label": "FAA BestFolio (7 assets, top 3)",
        "funds": ["VTI", "VEA", "BND", "GSG", "VWO", "VNQ", "SHY"],
        "cash": "SHY",
    }
}

# ── BestFolio new-research batch 2 (Oct 2026) ──────────────────────────

# Defensive Rotation — BestFolio Research (Oct 2026). Ballast-sleeve family;
# default variant holds whichever of IEF/TIP/BIL had the highest trailing
# 12-month total return. (Six further sleeves exist in the Pro research
# article but their rules are not public; default only.)
DEFROT = {
    "default": {
        "label": "Defensive Rotation (IEF/TIP/BIL, 12m momentum)",
        "funds": ["IEF", "TIP", "BIL"],
    }
}

# Permanent Portfolio (Lequeux) — Nicolas Lequeux, via BestFolio Sep 2026.
# 20% VT + 20% TLT + 20% gold permanent; 40% sleeve rotates monthly among
# SPY/VEU/BIL on 12-month rate of change (Antonacci-style dual momentum).
PERMLEQUEUX = {
    "standard": {
        "label": "Permanent Portfolio (Lequeux)",
        "permanent": ["VT", "TLT", "GLD"],
        "sleeve": ["SPY", "VEU", "BIL"],
    }
}

# Permanent Portfolio (Gave) — Charles Gave, via BestFolio Sep 2026.
# Always 1/3 SPY + 1/3 BIL; third sleeve is GLD when the month-end GLD/IEF
# ratio is above its 84-month MA, else IEF. Monthly rebalance.
PERMGAVE = {
    "standard": {
        "label": "Permanent Portfolio (Gave)",
        "funds": ["SPY", "BIL", "GLD", "IEF"],
    }
}

# Trinity Portfolio — Mebane Faber, via BestFolio Sep 2026.
# 1/3 each VTI/VEU/AGG; per asset, hold if above 200-day SMA else BIL.
TRINITY = {
    "standard": {
        "label": "Trinity Portfolio (VTI/VEU/AGG, 200-day SMA)",
        "funds": ["VTI", "VEU", "AGG"],
        "cash": "BIL",
    }
}

# TQQQ Quadrant Stack — u/Separate-Ad-9633 (r/LETFs), via BestFolio Sep 2026.
# Base 30% TQQQ / 20% ZROZ / 20% AVDV / 20% RSST / 10% GDE, steered by two
# independent 200-day trend gates (SPY gates the TQQQ sleeve, TLT gates ZROZ).
QUADSTACK = {
    "standard": {
        "label": "TQQQ Quadrant Stack",
        "base": {"TQQQ": 0.30, "ZROZ": 0.20, "AVDV": 0.20, "RSST": 0.20, "GDE": 0.10},
        "gate_assets": ["SPY", "TLT"],
        "defensive": ["GLD", "DBMF"],
    }
}

# ── Scoreboard Sep 2026 batch A ────────────────────────────────────────

# Dynamic Macro Allocation — Bill Sadek (BestFolio adaptation).
# RULES NOT PUBLIC: reconstruction only.
DYNAMICMACRO = {
    "reconstruction": {
        "label": "Dynamic Macro Allocation (reconstruction)",
        "funds": ["SPY", "TLT", "GLD", "DBC", "SHY"],
    }
}

# Mama Bear Portfolio — Brian Livingston (2018)
MAMABEAR = {
    "standard": {
        "label": "Mama Bear Portfolio",
        "funds": ["VONE", "VIOO", "VEA", "VWO", "VNQ", "PDBC", "IAU", "VGLT", "SHV"],
        "standins": ["IWB", "IJR", "EFA", "EEM", "VGSIX", "DBC", "TLT", "VFISX"],
    }
}

# Inflation Compass — David Varadi (CSS Analytics, 2026)
INFLATIONCOMPASS = {
    "standard": {
        "label": "Inflation Compass",
        "funds": ["SPY", "XLE", "XLI", "XLF", "XLB", "XLU", "XLV", "XLP", "XLK", "IEF"],
    }
}

# Carlson's Adaptive 60/40 — Tom Carlson (2025)
ADAPTIVE6040 = {
    "standard": {
        "label": "Carlson's Adaptive 60/40 (standard)",
        "funds": ["SPY", "TLT", "GLD", "DBC"],
        "cash": "SHY",
    },
    "cash_filter": {
        "label": "Carlson's Adaptive 60/40 (with cash filter)",
        "funds": ["SPY", "TLT", "GLD", "DBC"],
        "cash": "SHY",
    },
}

# Equity + Managed Futures — BestFolio Research (fixed allocation;
# weights ASSUMED — not published)
EQUITYMF = {
    "standard": {
        "label": "Equity + Managed Futures (60/20/20)",
        "funds": ["VTI", "KMLM", "GLD"],
        "standins": ["RYMFX"],
    },
    "50_25_25": {
        "label": "Equity + Managed Futures (50/25/25)",
        "funds": ["VTI", "KMLM", "GLD"],
        "standins": ["RYMFX"],
    },
    "70_30": {
        "label": "Equity + Managed Futures (70/30, scoreboard-inferred)",
        "funds": ["VTI", "KMLM", "GLD"],
        "standins": ["RYMFX"],
    },
}

# Century Momentum — BestFolio Research (2026)
CENTURYMOMENTUM = {
    "standard": {
        "label": "Century Momentum",
        "funds": ["SPMO", "IEF"],
    }
}

# =============================================================================
# Scoreboard Group B — BestFolio TAA Scoreboard September 2026 (added Oct 9 2026)
# =============================================================================

# Sector Rotation (Faber QTAA-Sectors) — top 3 by 3m ROC
QTAA_SECTORS = {
    "top3_no_filter": {
        "label": "Sector Rotation (Faber QTAA-Sectors), Top-3 No Filter",
        "sectors": ["XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "cash": "BIL",
        "market": "^GSPC",
    },
    "top3_sma_filter": {
        "label": "Sector Rotation (Faber QTAA-Sectors), Top-3 with SMA Filter",
        "sectors": ["XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "cash": "BIL",
        "market": "^GSPC",
    },
}

# Momentum-Correlation Triplet — BestFolio Research (2024)
MC_TRIPLET = {
    "standard": {
        "label": "Momentum-Correlation Triplet (Standard)",
        "funds": ["SPY", "QQQ", "SCZ", "EEM", "VGK", "EWJ", "VNQ", "RWX", "TLT", "IEF", "TIP", "BWX", "GLD", "DBC"],
        "cash": "BIL",
    },
    "smartleverage_15x": {
        "label": "Triplet SmartLeverage 1.5x",
        "funds": ["SPY", "QQQ", "SCZ", "EEM", "VGK", "EWJ", "VNQ", "RWX", "TLT", "IEF", "TIP", "BWX", "GLD", "DBC"],
        "cash": "BIL",
        "letfs": ["UPRO", "TQQQ", "EDC", "DRN", "TMF", "TYD", "UGL"],
    },
}

# Risk Parity Momentum — Schwoerer
RP_MOMENTUM = {
    "filter": {
        "label": "Risk Parity Momentum (QQQ/GLD/TLT, 200d SMA filter)",
        "risky": ["QQQ", "GLD", "TLT"],
        "cash": "BIL",
    },
    "no_filter": {
        "label": "Risk Parity Momentum (QQQ/GLD/TLT, no filter)",
        "risky": ["QQQ", "GLD", "TLT"],
        "cash": "BIL",
    },
}

# Composite Momentum — BestFolio Research (2024)
COMPOSITE_MOMENTUM = {
    "standard": {
        "label": "Composite Momentum (Standard, top 4)",
        "funds": ["SPY", "QQQ", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"],
    },
    "aggressive": {
        "label": "Composite Momentum (Aggressive, top 3)",
        "funds": ["SPY", "QQQ", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"],
    },
}

# Gold Cross-Asset Momentum — Dujava (Quantpedia) via Allocate Smartly
GOLD_X_MOMENTUM = {
    "standard": {
        "label": "Gold Cross-Asset Momentum (GLD+IEF)",
        "gold": "GLD",
        "bond": "IEF",
        "cash": "BIL",
    },
}

# RP Gold+SCV — Schwoerer (2025)
RP_GOLD_SCV = {
    "standard": {
        "label": "RP Gold+SCV (GLD/VIOV/IEF, 200d SMA filter)",
        "risky": ["GLD", "VIOV", "IEF"],
        "cash": "BIL",
    },
    "no_filter": {
        "label": "RP Gold+SCV (GLD/VIOV/IEF, no filter)",
        "risky": ["GLD", "VIOV", "IEF"],
        "cash": "BIL",
    },
}

# The Russell — Dual Momentum Systems
RUSSELL_DMS = {
    "standard": {
        "label": "The Russell (DMS, smart leverage 2X)",
        "funds": ["IWB", "IWP", "IWM"],
        "leveraged": ["SSO", "QLD", "UWM"],
        "defensive": "TLT",
    },
    "no_leverage": {
        "label": "The Russell (DMS, 1X only)",
        "funds": ["IWB", "IWP", "IWM"],
        "leveraged": ["SSO", "QLD", "UWM"],
        "defensive": "TLT",
    },
}

# ── BestFolio Sep 2026 scoreboard — leveraged group ─────────────────────────
# VIX Shield — BestFolio Original (2025); daily VIX-regime allocation.
VIXSHIELD = {
    "standard": {
        "label": "VIX Shield Standard",
        "funds": ["SPY", "DBMF", "GLD"],
        "vix": "^VIX",
    },
    "leveraged": {
        "label": "VIX Shield Leveraged (scoreboard variant)",
        "funds": ["UPRO", "DBMF", "GLD"],
        "vix": "^VIX",
    },
}

# TQQQ/QQQ 200MA Band (+4%/-3%) — XXXMrHOLLYWOOD (r/TQQQ)
TQQQBAND = {
    "standard": {
        "label": "TQQQ/QQQ 200MA Band (+4%/-3%) Standard",
        "funds": ["TQQQ", "QQQ"],
        "signal": "SPY",
    }
}

# A-RVol Shifter — u/Wongkok (Reddit, 2024); 3-state TQQQ/QLD/cash machine.
RVOLSHIFTER = {
    "cashonly": {
        "label": "A-RVol Shifter Cash-Only (scoreboard variant)",
        "funds": ["TQQQ", "QLD", "BIL"],
        "signals": ["SPY", "^VIX", "HYG"],
    }
}

# TQQQ/UPRO Trend SMA — BestFolio (2024); monthly 3-regime rotation.
TQQQUPTREND = {
    "standard": {
        "label": "TQQQ/UPRO Trend SMA Standard",
        "defense": ["CTA", "KMLM", "UGL", "IEI", "USMV", "ZROZ"],
        "qwin": ["TQQQ", "UPRO", "CTA", "KMLM"],
        "swin": ["CTAP", "MATE"],
        "signals": ["SPY", "QQQ"],
    }
}

# TQQQ/TLT Dual-Gate (+4%/-3%) — u/HBCTIA (r/TQQQ)
DUALGATE = {
    "standard": {
        "label": "TQQQ/TLT Dual-Gate (+4%/-3%) Standard",
        "funds": ["TQQQ", "TLT"],
        "signals": ["SPY", "QQQ"],
    }
}

# Predicting US Treasury Returns — Baltussen, Martens & Penninga (2020), via BestFolio
TREASURYRET = {
    "four_signal": {
        "label": "Predicting US Treasury Returns (4-signal ensemble)",
        "bond": "IEF",
        "cash": "BIL",
        "signal_assets": ["SPY", "^SPGSCI"],
    }
}

# KISS Momentum — community research (Reddit), via BestFolio
KISSMOM = {
    "combined": {
        "label": "KISS Momentum Combined 50/50",
        "assets": ["SPY", "EFA", "EEM", "XLE", "TLT", "IEF", "GLD", "DBC"],
        "cash": "BIL",
    }
}

# Global Growth Cycle Enhanced Momentum — Grzegorz Link (2025), via BestFolio
GGCEM = {
    "link_original": {
        "label": "GGCEM Link Original (SPY/VEU, IEF/BIL)",
        "risk_on": ["SPY", "VEU"],
        "risk_off": ["IEF", "BIL"],
    }
}

# Faber's 12-Month High Switch — Meb Faber (2019), via BestFolio
FABERHIGH = {
    "dynamic_bond": {
        "label": "Faber's 12-Month High Switch (Dynamic Bond)",
        "risky": ["SPY", "EFA", "VNQ", "PDBC", "IEF"],
        "bond": "IEF",
        "cash": "BIL",
    }
}

# Composite Dual Momentum — Gary Antonacci ("Risk Premia Harvesting
# Through Dual Momentum"), via PortfolioDB
COMPOSITEDM = {
    "standard": {
        "label": "Composite Dual Momentum (Antonacci, 4 modules)",
        "modules": {
            "equities": ["SPY", "EFA"],
            "credit": ["HYG", "LQD"],
            "real_estate": ["VNQ", "REM"],
            "economic_stress": ["TLT", "GLD"],
        },
        "cash": "BIL",
    }
}

# Volatility-Weighted Global Momentum Portfolio — via PortfolioDB
VOLWEIGHTEDMOM = {
    "standard": {
        "label": "Volatility-Weighted Global Momentum (top 3, inv-vol)",
        "funds": ["SPY", "QQQ", "EEM", "EFA", "GLD", "TLT", "IEF", "XLE"],
        "top_n": 3,
    }
}

# Papa Bear Portfolio — Brian Livingston (Muscular Portfolios 2018),
# via PortfolioDB (card's 14-ticker allocation table)
PAPABEAR = {
    "standard": {
        "label": "Papa Bear Portfolio (Livingston, top 3)",
        "funds": [
            "EEM",
            "IWF",
            "VNQ",
            "IWN",
            "IWO",
            "TLT",
            "GLD",
            "DBC",
            "IWD",
            "EFA",
            "IEF",
            "LQD",
            "BNDX",
            "BWX",
        ],
        "top_n": 3,
    }
}

# Tactical Permanent Portfolio — ReSolve (2012), via PortfolioDB
TACTICALPP = {
    "standard": {
        "label": "Tactical Permanent Portfolio (ReSolve, 7% vol target)",
        "funds": ["SPY", "IEF", "GLD"],
        "cash": "BIL",
    }
}

# The Trend is Our Friend — Global (Clare/Seaton/Smith/Thomas), via PortfolioDB
TRENDFRIEND = {
    "global": {
        "label": "The Trend is Our Friend — Global (risk parity + 10M trend)",
        "funds": ["SPY", "EEM", "IEF", "BWX", "DBC", "VNQ", "RWO"],
        "cash": "BIL",
    }
}

# Ben Felix Model Portfolio — Timing (10M SMA sleeve overlay), via PortfolioDB
BENFELIXTIMING = {
    "timing": {
        "label": "Ben Felix Model Portfolio — Timing (10M SMA overlay)",
        "sleeves": {
            "SPY": 0.30,
            "VTI": 0.30,
            "EFA": 0.16,
            "IWN": 0.10,
            "EEM": 0.08,
            "AVDV": 0.06,
        },
        "cash": "BIL",
    }
}

# Quint Switching Filtered (Lewis Glenn), via PortfolioDB
QUINTSWITCH = {
    "filtered": {
        "label": "Quint Switching Filtered (unanimity filter)",
        "risk_assets": ["SPY", "QQQ", "EFA", "EEM", "TLT"],
        "defensive": "IEF",
    }
}

# Paired Switching (Lewis Glenn: SPY vs TLT), via PortfolioDB
PAIREDSWITCH = {
    "spy_tlt": {
        "label": "Paired Switching (SPY vs TLT, 3M)",
        "assets": ["SPY", "TLT"],
    }
}

# Three-Way Model (Ned Davis: SPY/TLT/GLD), via PortfolioDB
THREEWAY = {
    "standard": {
        "label": "Three-Way Model (3M/10M SMA)",
        "assets": ["SPY", "TLT", "GLD"],
        "cash": "BIL",
    }
}

# Ivy Portfolio — Timing (Faber), via PortfolioDB
IVYTIMING = {
    "timing": {
        "label": "Ivy Portfolio — Timing (10M SMA)",
        "sleeves": {
            "VTI": 0.20,
            "VEU": 0.20,
            "VNQ": 0.20,
            "AGG": 0.20,
            "DBC": 0.20,
        },
        "cash": "BIL",
    }
}

# Trend Following Bonds (Paul Novell), via PortfolioDB
TRENDBONDS = {
    "top3": {
        "label": "Trend Following Bonds (Novell, top 3)",
        "funds": ["TLT", "LQD", "HYG", "EMB", "IEF", "TIP", "BNDX", "BWX"],
        "cash": "BIL",
        "top_n": 3,
    }
}

# Robust Asset Allocation (Alpha Architect: Gray & Vogel 2017), via PortfolioDB
ROBUSTAA = {
    "balanced": {
        "label": "Robust Asset Allocation — Balanced",
        "base_weights": {
            "MTUM": 0.10,
            "IWD": 0.10,
            "EFV": 0.10,
            "EFA": 0.10,
            "VNQ": 0.20,
            "DBC": 0.20,
            "IEF": 0.20,
        },
        "cash": "BIL",
    },
    "aggressive": {
        "label": "Robust Asset Allocation — Aggressive",
        "base_weights": {
            "MTUM": 0.20,
            "IWD": 0.20,
            "EFV": 0.20,
            "EFA": 0.20,
            "VNQ": 0.05,
            "DBC": 0.05,
            "IEF": 0.10,
        },
        "cash": "BIL",
    },
}

# GEM + Emerging Markets Dual Momentum, via PortfolioDB
GEMEM = {
    "gem_em": {
        "label": "GEM + Emerging Markets Dual Momentum",
        "equities": ["SPY", "EFA", "EEM"],
        "us": "SPY",
        "tbill": "BIL",
        "defensive": "AGG",
    }
}

# Adaptive Asset Allocation (ReSolve AAA), via PortfolioDB Oct 2026
ADAPTIVEAA = {
    "adaptiveaa_standard": {
        "label": "Adaptive Asset Allocation (ReSolve AAA)",
        "funds": ["SPY", "VGK", "EWJ", "EEM", "VNQ", "RWX", "IEF", "TLT", "DBC", "GLD"],
    }
}

# Ray Dalio All-Weather (retail), via PortfolioDB Oct 2026
ALLWEATHER = {
    "allweather": {
        "label": "Ray Dalio All-Weather Portfolio",
        "weights": {"TLT": 0.40, "SPY": 0.30, "IEF": 0.15, "GLD": 0.075, "DBC": 0.075},
    }
}

# Desert Portfolio, via PortfolioDB Oct 2026
DESERT = {
    "desert": {
        "label": "Desert Portfolio",
        "weights": {"IEF": 0.60, "VTI": 0.30, "GLD": 0.10},
    }
}

# =============================================================================
# 3. HELPER FUNCTIONS
# =============================================================================


def get_strategy_tickers(strategy: str, variant: Optional[str] = None, exclude_gold: bool = False) -> List[str]:
    tickers = set()
    strat = strategy

    if strat == "ACA":
        variant = variant or "classic"
        cfg = ACA.get(variant)
        if cfg:
            tickers.update(cfg["risky"], cfg["defensive"], [cfg["cash"], cfg["fallback_cash"]])

    elif strat == "DAA":
        cfg = DAA
        tickers.update(cfg["risky"], cfg["canary"], [cfg["cash"]])
        if not exclude_gold:
            tickers.update(cfg["gold_proxies"])

    elif strat == "GEM":
        cfg = GEM
        tickers.update(cfg["core"])

    elif strat == "CAA":
        variant = variant or "n8"
        cfg = CAA.get(variant)
        if cfg:
            tickers.update(cfg["risky"])
            tickers.update(cfg["uncapped"])
        else:
            tickers.update(CAA["n8"]["risky"])
            tickers.update(CAA["n8"]["uncapped"])

    elif strat == "VanguardDual":
        tickers.update(["VWELX", "VWINX", "PRPFX", "VMNFX", "^IRX"])

    elif strat == "HAA":
        variant = variant or "balanced_g8t4"
        cfg = HAA.get(variant)
        if cfg:
            for group in ["offensive", "defensive", "canary", "non_investable", "execution"]:
                if group in cfg:
                    tickers.update(cfg[group])

    elif strat == "BAA":
        # #39: dict keys are "baa_g12" etc. (not "g12"), and groups are
        # "offensive_assets" etc. (not "offensive"). Both mismatches made
        # this return [] for every variant.
        variant = variant or "baa_g12"
        cfg = BAA.get(variant)
        if cfg:
            for group in ["offensive_assets", "defensive_assets", "canary_assets"]:
                if group in cfg:
                    tickers.update(cfg[group])

    elif strat == "FAA":
        tickers.update(FAA["core"])

    elif strat == "PAA":
        tickers.update(PAA["aggressive"])
        tickers.add(PAA["safe"])

    elif strat == "RAA":
        cfg = RAA["core"]
        tickers.update(cfg["risky"], cfg["cash"], cfg["canaries"])

    elif strat == "DGA":
        cfg = DGA
        tickers.update(cfg["offensive"], cfg["defensive"], cfg["canary"])

    elif strat == "AAA":
        variant = variant or "primer_ex5"
        cfg = AAA.get(variant)
        if cfg:
            tickers.update(cfg["assets"])
            tickers.add(cfg["safe"])
            if "canaries" in cfg:
                tickers.update(cfg["canaries"])

    elif strat == "EAA":
        # #39: no EAA branch existed; the dict is named ADAPTIVEAA.
        variant = variant or "adaptiveaa_standard"
        cfg = ADAPTIVEAA.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "IVY":
        v = variant.lower() if variant else "classic"
        if v in IVY:
            tickers.update(IVY[v].get("assets", []))
            # #99: include the safe asset (SHY for classic, CASH for rotation)
            if IVY[v].get("safe"):
                tickers.add(IVY[v]["safe"])

    elif strat == "VIRAG":
        variant = variant or "model4"
        cfg = VIRAG.get(variant)
        if cfg:
            tickers.update(cfg["assets"])
            tickers.add(cfg["cash"])

    elif strat == "VAA":
        variant = variant or "g12"
        cfg = VAA.get(variant)
        if cfg:
            tickers.update(cfg["offensive"])
            tickers.update(cfg["defensive"])
            tickers.update(cfg["canary"])

    elif strat == "LAA":
        variant = variant or "paper"
        cfg = LAA.get(variant)
        if cfg:
            tickers.update(cfg.get("risky", []))
            tickers.update(cfg.get("static", []))
            def_asset = cfg["defensive"][0] if isinstance(cfg["defensive"], list) else cfg["defensive"]
            tickers.add(def_asset)
            tickers.update([t for t in cfg.get("canary", []) if t != "UNRATE"])

    elif strat == "DUAL_MOMENTUM":
        variant = variant or "dm_paper"
        cfg = DUAL_MOMENTUM.get(variant)
        if cfg:
            tickers.update([cfg["us"], cfg["intl"], cfg["safe"]])

    elif strat == "ADM":
        tickers.update(["VFINX", "NAESX", "VGTSX", "VUSTX", "VFISX"])

    elif strat == "GTAA":
        variant = variant or "gtaa_5_original"
        if variant in GTAA:
            cfg = GTAA[variant]
            tickers.update(cfg["assets"])
            tickers.add(cfg["safe"])
        else:
            all_gt = set()
            for v in GTAA.values():
                all_gt.update(v["assets"])
                all_gt.add(v["safe"])
            tickers.update(all_gt)

    elif strat == "KDA":
        tickers.update(KDA["offensive"], KDA["canary"], [KDA["cash"]])

    elif strat == "GPM":
        return GPM["risk"] + GPM["cp"]

    elif strat == "GPMv":
        return GPMV["risk"] + GPMV["cp"]

    elif strat == "DEFENSE_FIRST":
        variant = variant or "exact"
        cfg = DEFENSE_FIRST.get(variant)
        if cfg:
            tickers.update(cfg["defensive"])
            tickers.add(cfg["fallback"])
            tickers.add(cfg["hurdle"])

    elif strat == "VIX_ADAPTIVE":
        variant = variant or "top1"
        cfg = VIX_ADAPTIVE.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])
            tickers.add(cfg["vix"])

    elif strat == "AWEA":
        variant = variant or "standard"
        cfg = AWEA.get(variant)
        if cfg:
            tickers.update(cfg["book"].keys())
            tickers.update(cfg["ladder"])

    elif strat == "CHIMERIC":
        variant = variant or "standard"
        cfg = CHIMERIC.get(variant)
        if cfg:
            tickers.update(cfg["offensive"])
            tickers.update(cfg["defensive"])
            tickers.update(cfg["canary"])

    elif strat == "FIVE_ASSET":
        variant = variant or "standard"
        cfg = FIVE_ASSET.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "FAA_BESTFOLIO":
        variant = variant or "top3"
        cfg = FAA_BESTFOLIO.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "DEFROT":
        variant = variant or "default"
        cfg = DEFROT.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "PERMLEQUEUX":
        variant = variant or "standard"
        cfg = PERMLEQUEUX.get(variant)
        if cfg:
            tickers.update(cfg["permanent"])
            tickers.update(cfg["sleeve"])

    elif strat == "PERMGAVE":
        variant = variant or "standard"
        cfg = PERMGAVE.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "TRINITY":
        variant = variant or "standard"
        cfg = TRINITY.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "QUADSTACK":
        variant = variant or "standard"
        cfg = QUADSTACK.get(variant)
        if cfg:
            tickers.update(cfg["base"].keys())
            tickers.update(cfg["gate_assets"])
            tickers.update(cfg["defensive"])

    elif strat == "DYNAMICMACRO":
        variant = variant or "reconstruction"
        cfg = DYNAMICMACRO.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "MAMABEAR":
        variant = variant or "standard"
        cfg = MAMABEAR.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.update(cfg.get("standins", []))

    elif strat == "INFLATIONCOMPASS":
        variant = variant or "standard"
        cfg = INFLATIONCOMPASS.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "ADAPTIVE6040":
        variant = variant or "standard"
        cfg = ADAPTIVE6040.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "EQUITYMF":
        variant = variant or "standard"
        cfg = EQUITYMF.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.update(cfg.get("standins", []))

    elif strat == "CENTURYMOMENTUM":
        variant = variant or "standard"
        cfg = CENTURYMOMENTUM.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "QTAA_SECTORS":
        variant = variant or "top3_no_filter"
        cfg = QTAA_SECTORS.get(variant)
        if cfg:
            tickers.update(cfg["sectors"])
            tickers.add(cfg["cash"])
            tickers.add(cfg["market"])

    elif strat == "MC_TRIPLET":
        variant = variant or "standard"
        cfg = MC_TRIPLET.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])
            tickers.update(cfg.get("letfs", []))

    elif strat == "RP_MOMENTUM":
        variant = variant or "filter"
        cfg = RP_MOMENTUM.get(variant)
        if cfg:
            tickers.update(cfg["risky"])
            tickers.add(cfg["cash"])

    elif strat == "COMPOSITE_MOMENTUM":
        variant = variant or "standard"
        cfg = COMPOSITE_MOMENTUM.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "GOLD_X_MOMENTUM":
        variant = variant or "standard"
        cfg = GOLD_X_MOMENTUM.get(variant)
        if cfg:
            tickers.update([cfg["gold"], cfg["bond"], cfg["cash"]])

    elif strat == "RP_GOLD_SCV":
        variant = variant or "standard"
        cfg = RP_GOLD_SCV.get(variant)
        if cfg:
            tickers.update(cfg["risky"])
            tickers.add(cfg["cash"])

    elif strat == "RUSSELL_DMS":
        variant = variant or "standard"
        cfg = RUSSELL_DMS.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.update(cfg["leveraged"])
            tickers.add(cfg["defensive"])

    elif strat == "VIXSHIELD":
        variant = variant or "standard"
        cfg = VIXSHIELD.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["vix"])

    elif strat == "TQQQBAND":
        variant = variant or "standard"
        cfg = TQQQBAND.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["signal"])

    elif strat == "RVOLSHIFTER":
        variant = variant or "cashonly"
        cfg = RVOLSHIFTER.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.update(cfg["signals"])

    elif strat == "TQQQUPTREND":
        variant = variant or "standard"
        cfg = TQQQUPTREND.get(variant)
        if cfg:
            tickers.update(cfg["defense"])
            tickers.update(cfg["qwin"])
            tickers.update(cfg["swin"])
            tickers.update(cfg["signals"])

    elif strat == "DUALGATE":
        variant = variant or "standard"
        cfg = DUALGATE.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.update(cfg["signals"])

    elif strat == "TREASURYRET":
        variant = variant or "four_signal"
        cfg = TREASURYRET.get(variant)
        if cfg:
            tickers.add(cfg["bond"])
            tickers.add(cfg["cash"])
            tickers.update(cfg["signal_assets"])

    elif strat == "KISSMOM":
        variant = variant or "combined"
        cfg = KISSMOM.get(variant)
        if cfg:
            tickers.update(cfg["assets"])
            tickers.add(cfg["cash"])

    elif strat == "GGCEM":
        variant = variant or "link_original"
        cfg = GGCEM.get(variant)
        if cfg:
            tickers.update(cfg["risk_on"])
            tickers.update(cfg["risk_off"])

    elif strat == "FABERHIGH":
        variant = variant or "dynamic_bond"
        cfg = FABERHIGH.get(variant)
        if cfg:
            tickers.update(cfg["risky"])
            tickers.add(cfg["bond"])
            tickers.add(cfg["cash"])

    elif strat == "COMPOSITEDM":
        variant = variant or "standard"
        cfg = COMPOSITEDM.get(variant)
        if cfg:
            for pair in cfg["modules"].values():
                tickers.update(pair)
            tickers.add(cfg["cash"])

    elif strat == "VOLWEIGHTEDMOM":
        variant = variant or "standard"
        cfg = VOLWEIGHTEDMOM.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "PAPABEAR":
        variant = variant or "standard"
        cfg = PAPABEAR.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "TACTICALPP":
        variant = variant or "standard"
        cfg = TACTICALPP.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "TRENDFRIEND":
        variant = variant or "global"
        cfg = TRENDFRIEND.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "BENFELIXTIMING":
        variant = variant or "timing"
        cfg = BENFELIXTIMING.get(variant)
        if cfg:
            tickers.update(cfg["sleeves"].keys())
            tickers.add(cfg["cash"])

    elif strat == "QUINTSWITCH":
        variant = variant or "filtered"
        cfg = QUINTSWITCH.get(variant)
        if cfg:
            tickers.update(cfg["risk_assets"])
            tickers.add(cfg["defensive"])

    elif strat == "PAIREDSWITCH":
        variant = variant or "spy_tlt"
        cfg = PAIREDSWITCH.get(variant)
        if cfg:
            tickers.update(cfg["assets"])

    elif strat == "THREEWAY":
        variant = variant or "standard"
        cfg = THREEWAY.get(variant)
        if cfg:
            tickers.update(cfg["assets"])
            tickers.add(cfg["cash"])

    elif strat == "IVYTIMING":
        variant = variant or "timing"
        cfg = IVYTIMING.get(variant)
        if cfg:
            tickers.update(cfg["sleeves"].keys())
            tickers.add(cfg["cash"])

    elif strat == "TRENDBONDS":
        variant = variant or "top3"
        cfg = TRENDBONDS.get(variant)
        if cfg:
            tickers.update(cfg["funds"])
            tickers.add(cfg["cash"])

    elif strat == "ROBUSTAA":
        variant = variant or "balanced"
        cfg = ROBUSTAA.get(variant)
        if cfg:
            tickers.update(cfg["base_weights"].keys())
            tickers.add(cfg["cash"])

    elif strat == "GEMEM":
        variant = variant or "gem_em"
        cfg = GEMEM.get(variant)
        if cfg:
            tickers.update(cfg["equities"])
            tickers.add(cfg["us"])
            tickers.add(cfg["tbill"])
            tickers.add(cfg["defensive"])

    elif strat == "ADAPTIVEAA":
        variant = variant or "adaptiveaa_standard"
        cfg = ADAPTIVEAA.get(variant)
        if cfg:
            tickers.update(cfg["funds"])

    elif strat == "ALLWEATHER":
        variant = variant or "allweather"
        cfg = ALLWEATHER.get(variant)
        if cfg:
            tickers.update(cfg["weights"].keys())

    elif strat == "DESERT":
        variant = variant or "desert"
        cfg = DESERT.get(variant)
        if cfg:
            tickers.update(cfg["weights"].keys())

    return sorted(list(tickers))


def get_all_known_tickers() -> Set[str]:
    all_tickers = set(BENCHMARKS) | set(CASH_LIKE)

    all_tickers.update(get_strategy_tickers("ACA"))
    all_tickers.update(get_strategy_tickers("DAA"))
    all_tickers.update(get_strategy_tickers("FAA"))
    all_tickers.update(get_strategy_tickers("PAA"))
    all_tickers.update(get_strategy_tickers("RAA"))
    all_tickers.update(get_strategy_tickers("DGA"))
    all_tickers.update(get_strategy_tickers("ADM"))
    all_tickers.update(get_strategy_tickers("VanguardDual"))
    all_tickers.update(get_strategy_tickers("GEM"))
    all_tickers.update(get_strategy_tickers("GTAA"))
    all_tickers.update(get_strategy_tickers("KDA"))
    all_tickers.update(get_strategy_tickers("GPM"))
    all_tickers.update(get_strategy_tickers("GPMv"))
    all_tickers.update(get_strategy_tickers("DEFENSE_FIRST"))

    for v in ACA.keys():
        all_tickers.update(get_strategy_tickers("ACA", v))
    for v in CAA.keys():
        all_tickers.update(get_strategy_tickers("CAA", v))
    for v in HAA.keys():
        all_tickers.update(get_strategy_tickers("HAA", v))
    for v in BAA.keys():
        all_tickers.update(get_strategy_tickers("BAA", v))
    for v in AAA.keys():
        all_tickers.update(get_strategy_tickers("AAA", v))
    for v in IVY.keys():
        all_tickers.update(get_strategy_tickers("IVY", v))
    for v in VIRAG.keys():
        all_tickers.update(get_strategy_tickers("VIRAG", v))
    for v in VAA.keys():
        all_tickers.update(get_strategy_tickers("VAA", v))
    for v in LAA.keys():
        all_tickers.update(get_strategy_tickers("LAA", v))
    for v in DUAL_MOMENTUM.keys():
        all_tickers.update(get_strategy_tickers("DUAL_MOMENTUM", v))
    for v in DEFENSE_FIRST.keys():
        all_tickers.update(get_strategy_tickers("DEFENSE_FIRST", v))
    for v in VIX_ADAPTIVE.keys():
        all_tickers.update(get_strategy_tickers("VIX_ADAPTIVE", v))
    for v in AWEA.keys():
        all_tickers.update(get_strategy_tickers("AWEA", v))
    for v in CHIMERIC.keys():
        all_tickers.update(get_strategy_tickers("CHIMERIC", v))
    for v in FIVE_ASSET.keys():
        all_tickers.update(get_strategy_tickers("FIVE_ASSET", v))
    for v in FAA_BESTFOLIO.keys():
        all_tickers.update(get_strategy_tickers("FAA_BESTFOLIO", v))
    for v in DEFROT.keys():
        all_tickers.update(get_strategy_tickers("DEFROT", v))
    for v in PERMLEQUEUX.keys():
        all_tickers.update(get_strategy_tickers("PERMLEQUEUX", v))
    for v in PERMGAVE.keys():
        all_tickers.update(get_strategy_tickers("PERMGAVE", v))
    for v in TRINITY.keys():
        all_tickers.update(get_strategy_tickers("TRINITY", v))
    for v in QUADSTACK.keys():
        all_tickers.update(get_strategy_tickers("QUADSTACK", v))
    for v in DYNAMICMACRO.keys():
        all_tickers.update(get_strategy_tickers("DYNAMICMACRO", v))
    for v in MAMABEAR.keys():
        all_tickers.update(get_strategy_tickers("MAMABEAR", v))
    for v in INFLATIONCOMPASS.keys():
        all_tickers.update(get_strategy_tickers("INFLATIONCOMPASS", v))
    for v in ADAPTIVE6040.keys():
        all_tickers.update(get_strategy_tickers("ADAPTIVE6040", v))
    for v in EQUITYMF.keys():
        all_tickers.update(get_strategy_tickers("EQUITYMF", v))
    for v in CENTURYMOMENTUM.keys():
        all_tickers.update(get_strategy_tickers("CENTURYMOMENTUM", v))
    for v in QTAA_SECTORS.keys():
        all_tickers.update(get_strategy_tickers("QTAA_SECTORS", v))
    for v in MC_TRIPLET.keys():
        all_tickers.update(get_strategy_tickers("MC_TRIPLET", v))
    for v in RP_MOMENTUM.keys():
        all_tickers.update(get_strategy_tickers("RP_MOMENTUM", v))
    for v in COMPOSITE_MOMENTUM.keys():
        all_tickers.update(get_strategy_tickers("COMPOSITE_MOMENTUM", v))
    for v in GOLD_X_MOMENTUM.keys():
        all_tickers.update(get_strategy_tickers("GOLD_X_MOMENTUM", v))
    for v in RP_GOLD_SCV.keys():
        all_tickers.update(get_strategy_tickers("RP_GOLD_SCV", v))
    for v in RUSSELL_DMS.keys():
        all_tickers.update(get_strategy_tickers("RUSSELL_DMS", v))
    for v in VIXSHIELD.keys():
        all_tickers.update(get_strategy_tickers("VIXSHIELD", v))
    for v in TQQQBAND.keys():
        all_tickers.update(get_strategy_tickers("TQQQBAND", v))
    for v in RVOLSHIFTER.keys():
        all_tickers.update(get_strategy_tickers("RVOLSHIFTER", v))
    for v in TQQQUPTREND.keys():
        all_tickers.update(get_strategy_tickers("TQQQUPTREND", v))
    for v in DUALGATE.keys():
        all_tickers.update(get_strategy_tickers("DUALGATE", v))
    for v in TREASURYRET.keys():
        all_tickers.update(get_strategy_tickers("TREASURYRET", v))
    for v in KISSMOM.keys():
        all_tickers.update(get_strategy_tickers("KISSMOM", v))
    for v in GGCEM.keys():
        all_tickers.update(get_strategy_tickers("GGCEM", v))
    for v in FABERHIGH.keys():
        all_tickers.update(get_strategy_tickers("FABERHIGH", v))
    for v in COMPOSITEDM.keys():
        all_tickers.update(get_strategy_tickers("COMPOSITEDM", v))
    for v in VOLWEIGHTEDMOM.keys():
        all_tickers.update(get_strategy_tickers("VOLWEIGHTEDMOM", v))
    for v in PAPABEAR.keys():
        all_tickers.update(get_strategy_tickers("PAPABEAR", v))
    for v in TACTICALPP.keys():
        all_tickers.update(get_strategy_tickers("TACTICALPP", v))
    for v in TRENDFRIEND.keys():
        all_tickers.update(get_strategy_tickers("TRENDFRIEND", v))
    for v in BENFELIXTIMING.keys():
        all_tickers.update(get_strategy_tickers("BENFELIXTIMING", v))
    for v in QUINTSWITCH.keys():
        all_tickers.update(get_strategy_tickers("QUINTSWITCH", v))
    for v in PAIREDSWITCH.keys():
        all_tickers.update(get_strategy_tickers("PAIREDSWITCH", v))
    for v in THREEWAY.keys():
        all_tickers.update(get_strategy_tickers("THREEWAY", v))
    for v in IVYTIMING.keys():
        all_tickers.update(get_strategy_tickers("IVYTIMING", v))
    for v in TRENDBONDS.keys():
        all_tickers.update(get_strategy_tickers("TRENDBONDS", v))
    for v in ROBUSTAA.keys():
        all_tickers.update(get_strategy_tickers("ROBUSTAA", v))
    for v in GEMEM.keys():
        all_tickers.update(get_strategy_tickers("GEMEM", v))
    for v in GTAA.keys():
        all_tickers.update(get_strategy_tickers("GTAA", v))
    for v in ADAPTIVEAA.keys():
        all_tickers.update(get_strategy_tickers("ADAPTIVEAA", v))
    for v in ALLWEATHER.keys():
        all_tickers.update(get_strategy_tickers("ALLWEATHER", v))
    for v in DESERT.keys():
        all_tickers.update(get_strategy_tickers("DESERT", v))

    return all_tickers


if __name__ == "__main__":
    print(f"Total Unique Tickers: {len(get_all_known_tickers())}")
    print(", ".join(sorted(get_all_known_tickers())))
