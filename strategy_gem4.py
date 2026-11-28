#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gary Antonacci (2012/2016), "Risk Premia Harvesting Through Dual Momentum"
  - URL: SSRN abstract=2042750
  - Status: verified replication
  - What we implemented: US vs EAFE 12m relative momentum + absolute vs T-bills; T-bills if relative winner fails absolute.
  - Our deviations: Fallback = AGG not T-bills; absolute filter applied to US leg only vs paper's relative winner. gem_3way_equity: 3-way equity selection (best of SPY/VEA/VWO by 12m momentum) — fixed 2026-10-12 (was 2-way; emerging leg ignored). gem_dual_12_1: skip-month (12-1) momentum — fixed 2026-10-12 (skip_month flag was stored but never applied). gem_momentum_13612: 1-3-6-12 momentum — fixed 2026-10-12 (momentum_type was stored but never used; mode was byte-identical to gem_classic).
  - AUDIT FIX 2026-10-13 (MAJOR): gem_vol_target_10's vol_scale (0.2-2.0x, 10% vol target) was silently erased — the daily drift loop renormalized weights to sum 1.0 every day, making the mode byte-identical to gem_classic. The loop now preserves the target gross exposure (drifted/total * gross); all other modes have gross=1.0 so their economics are unchanged. gem_vol_target_10 results before this fix did not implement volatility targeting.
  - Validation: Ours 10.42%/0.6514/-33.72% (GEM gem_classic, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - AUDIT FIX 2026-10-15: momentum now computed on month-end closes per Antonacci's monthly-data convention (was iloc[-lb*21] daily steps, drifting a few days off true month-ends). Prior validation figures predate this fix and need re-running.
  - EXTENDED MODES 2026-11-24 (defensive-extension audit §2, pushed to the
    honest pre-GFC limit per Maulin's Nov 24 12:54 amendment; NEW modes only,
    originals unchanged): developed VEU→VGTSX (12m-momentum corr 0.9995) or
    VEU→EFA; cash-benchmark BIL→VFISX (BIL is only a momentum benchmark here
    — defensive months hold bonds, never BIL — so nearly free); bonds
    AGG→VBMFX (same Bloomberg Aggregate index; mode-level overlap cost vs
    AGG |dCAGR| <= 0.17pp); 3way emerging VWO→VEIEX (same Vanguard fund;
    overlap cost -0.10pp). Runner-verified windows/figures (paper map):
    gem_classic_ext 1997-04-30, 10.32%/0.70/−35.89% daily (−25.18% monthly);
    gem_robust_ext 1997-04-30, 10.18%/0.67/−37.82% daily (−27.96% monthly);
    gem_dual_12_1_ext 2002-08-30, 9.74%/0.64/−33.72% daily (−19.98% monthly);
    gem_momentum_13612_ext 1997-04-30, 11.07%/0.83/−22.22% daily (−20.05%
    monthly); gem_vol_target_10_sahm_ext 1997-04-30, 7.85%/0.72/−27.03%
    daily (−15.61% monthly); gem_3way_equity_ext 2002-08-30, 9.91%/0.64/
    −38.52% daily (−27.45% monthly). NOTE: runner starts run one month
    earlier than the audit's proof starts (e.g. classic 1997-04-30 here vs
    the audit's 2004-10-29 at the shorter proxy stage) — the audit's proof
    panel was unffilled, so its row-count warmup gate passed one month
    later; the runner's ffilled panel counts holiday rows, so the figures
    above (runner-trial verified) supersede the audit's. MaxDDs are reported
    on BOTH daily and monthly bases — do not compare across bases
    (attempt-37 figures are monthly-basis).
  - EXTENDED MODES 2026-11-25 (low-drawdown audit §2, batch E2; NEW modes
    only, originals unchanged): gem_trend_200d_ext, gem_trend_10m_ext,
    gem_trend_200d_sahm_ext, gem_trend_10m_sahm_ext — same proxy chain as
    the Nov-24 defensive extensions (developed VEU→VGTSX, cash-benchmark
    BIL→VFISX, bonds AGG→VBMFX). Seam: VGTSX first valid 1996-04-29 (the
    _ext window starts there; VEU's history is not used). Measured overlap
    costs (total-return legs, panel 1980-01-02→2026-11-23): VGTSX vs VEU
    −0.34pp/yr CAGR (monthly-return corr 0.998, 12m-momentum corr 0.9995);
    VBMFX vs AGG −0.01pp/yr; VFISX vs BIL +0.59pp/yr as a fund (benchmark
    only — BIL is never held in this engine, so no cash leg is swapped).
    KNOWN DISCREPANCY: VGTSX tracks the FTSE Global All Cap ex US index
    (adds emerging + small-cap vs VEU's developed-only FTSE index) — a
    labeled PROXY, not a same-index splice. Runner-verified windows/figures
    (paper map): Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026,
    EXIT=0, 79 runs, 0 omitted), daily leg: gem_trend_200d_ext
    1996-04-29→2026-11-23, 10.28%/0.90/MaxDD-d −23.11% (MaxDD-m −21.55%);
    gem_trend_10m_ext same window, 10.25%/0.89/MaxDD-d −23.11% (MaxDD-m
    −21.55%); gem_trend_200d_sahm_ext same window, 10.62%/0.91/MaxDD-d
    −23.42% (MaxDD-m −22.98%); gem_trend_10m_sahm_ext same window,
    10.85%/0.93/MaxDD-d −23.42% (MaxDD-m −22.98%). Overlap vs originals
    (2007-05-30→2026-11-23): −0.01pp / −0.03pp / +0.17pp / +0.16pp CAGR —
    all PASS (bar 0.30pp). The Sahm twins' +0.16–0.17pp comes from the
    BIL→VFISX benchmark swap moving the Sahm-gated signal slightly; the
    non-Sahm modes reproduce to the digit at 2dp.

strategy_gem4.py

GEM / Dual Momentum engine — monthly signals + daily fixed-shares drift
- HAA-style price filtering (S filtered to universe)
- Plots only start from first date with complete prices for the strategy
- Intra-month trend filter override (sell if SMA cross mid-month)

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months.

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Fallback = AGG not T-bills; absolute filter applied to US leg only vs paper's relative winner. Replication status: verified.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: strategy-dependent, typically -10% to -20% vs SPY -33.7%
    Cause: V-shaped recovery (whipsaw)
    Mechanism: 12m momentum stayed positive into the February crash (pre-crash trend dominated), keeping the strategy long; the signal flipped negative near the March bottom, moving to cash exactly for the rebound. Classic fast-crash/slow-signal mismatch.
    Recovery: Typically 3-6 months behind buy-hold; missed the fastest rebound months.
    Lesson: Turn OFF or expect underperformance when a V-shaped recovery is underway after the signal has already flipped defensive. The 12m lookback cannot distinguish a crash from a buying opportunity.
    [observed in validation (adapmom_fixed -15.1% in 2020)]
  - Episode: 2022: approximately -18% to -25%, tracking equity drawdown late
    Cause: grinding bear
    Mechanism: Slow signal exits months into the bleed as 12m momentum gradually turns negative; no single crash event for the absolute filter to catch cleanly. Stays invested through the first 10-15% of the decline.
    Recovery: Re-enters late; recovery lags the bottom by 2-4 months.
    Lesson: In slow, grinding bears with no capitulation event, expect the strategy to participate in most of the drawdown. It protects against crashes, not bleeds.
    [observed in validation (2022 ≈ buy-hold for slow momentum)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "EFA", "SPY", "VEA", "VEIEX", "VEU", "VBMFX", "VFISX", "VFITX", "VGTSX", "VUSTX", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# =============================================================================
# Variant registry — leveraged versions removed
# =============================================================================

GEM_MODE_REGISTRY = {
    "gem_classic": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM Classic – Antonacci (2014)",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_robust": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM Robust (intermediate+long bonds proxy)",
        "emerging": None,
        "bonds": ["VFITX", "VUSTX"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_dual_12_1": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM Dual Momentum 12,1 (with skip month)",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": True,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_momentum_13612": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM 1-3-6-12 Momentum (Keller/Keuning style extension)",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "13612",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_diversified": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        # Newfound / Allocate Smartly (Jan 2019): same GEM rules, but the
        # momentum signal is the average of 6,7,8,9,10,11,12-month returns
        # (diversifies timing luck across lookbacks).
        "label": "Diversified GEM (Newfound / Allocate Smartly Jan 2019)",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": [6, 7, 8, 9, 10, 11, 12],
        "momentum_type": "multi_lookback",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_trend_10m": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM + 10-month SMA Trend Filter",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": "sma_10m",
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_trend_200d": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM + 200d SMA Trend Filter",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": "sma_200d",
        "vol_target": None,
        "equity_mode": "2way",
    },
    "gem_3way_equity": {
        "tickers": {"us": "SPY", "developed": "VEA", "tbill": "BIL"},
        "label": "GEM 3-Way Equity (US / Dev ex-US / EM)",
        "emerging": "VWO",
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": None,
        "equity_mode": "3way",
    },
    "gem_vol_target_10": {
        "tickers": {"us": "SPY", "developed": "VEU", "tbill": "BIL"},
        "label": "GEM + 10% Volatility Target",
        "emerging": None,
        "bonds": ["AGG"],
        "lookback_months": 12,
        "momentum_type": "simple12",
        "absolute_on": "us_only",
        "skip_month": False,
        "trend_filter": None,
        "vol_target": 0.10,
        "equity_mode": "2way",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "GEMExact": [
        "gem_classic",
        "gem_robust",
        "gem_dual_12_1",
        "gem_momentum_13612",
        "gem_diversified",
        "gem_trend_10m",
        "gem_trend_200d",
        "gem_3way_equity",
        "gem_vol_target_10",
        "gem_classic_sahm",
        "gem_robust_sahm",
        "gem_dual_12_1_sahm",
        "gem_momentum_13612_sahm",
        "gem_diversified_sahm",
        "gem_trend_10m_sahm",
        "gem_trend_200d_sahm",
        "gem_3way_equity_sahm",
        "gem_vol_target_10_sahm",
        "gem_classic_ext",
        "gem_robust_ext",
        "gem_dual_12_1_ext",
        "gem_momentum_13612_ext",
        "gem_vol_target_10_sahm_ext",
        "gem_3way_equity_ext",
        "gem_trend_200d_ext",
        "gem_trend_10m_ext",
        "gem_trend_200d_sahm_ext",
        "gem_trend_10m_sahm_ext",
    ],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# absolute-momentum defensive trigger is gated by the Sahm Rule recession
# indicator: the strategy goes to bonds only when its defensive trigger
# fires AND the Sahm Rule signals a recession (research/beargate_reentry/,
# Oct 2026: +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer
# false defensive months). Existing modes are untouched.
for _k in list(GEM_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(GEM_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    GEM_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# --- Defensive-extension modes (Nov 24, 2026; defensive-extension audit §2,
# pushed to the honest pre-GFC limit per Maulin's Nov 24 12:54 amendment) ---
# Labeled proxy extensions of six existing modes. Proxy chains (all real
# funds, all labeled; overlap fidelity measured Nov 24, 2026 — see specs):
#   developed VEU→VGTSX (12m-momentum corr 0.9995) or VEU→EFA;
#   cash-benchmark BIL→VFISX (BIL is only a momentum benchmark in this
#   engine — defensive months hold bonds, never BIL — so nearly free);
#   bonds AGG→VBMFX (same Bloomberg Aggregate index, mutual fund, 1986;
#   mode-level overlap cost vs AGG: |dCAGR| <= 0.17pp, |dMaxDD| <= 0.42pp);
#   emerging VWO→VEIEX for 3way (same Vanguard fund, investor share class;
#   overlap cost vs VWO: dCAGR -0.10pp).
# Original modes are untouched. These are added AFTER the Sahm loop above
# on purpose: _ext modes are NOT auto-twinned with _sahm (the _sahm twin
# of a base mode is copied whole where the task names it, e.g.
# gem_vol_target_10_sahm_ext). Earliest honest starts (runner-verified):
# classic/13612/vol_sahm 1997-04-30 (VGTSX binds), dual_12_1 2002-08-30
# (EFA binds), 3way 2002-08-30 (EFA binds). gem_robust_ext needs no bond
# proxy (its bonds VFITX/VUSTX already reach 1991/1986).
_GEM_EXT_BASES = {
    "gem_classic_ext": ("gem_classic", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"], None),
    "gem_robust_ext": ("gem_robust", {"developed": "VGTSX", "tbill": "VFISX"}, None, None),
    "gem_dual_12_1_ext": ("gem_dual_12_1", {"developed": "EFA", "tbill": "VFISX"}, ["VBMFX"], None),
    "gem_momentum_13612_ext": ("gem_momentum_13612", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"], None),
    "gem_vol_target_10_sahm_ext": ("gem_vol_target_10_sahm", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"], None),
    "gem_3way_equity_ext": ("gem_3way_equity", {"developed": "EFA", "tbill": "VFISX"}, ["VBMFX"], "VEIEX"),
}
for _ext, (_base, _tk, _bonds, _em) in _GEM_EXT_BASES.items():
    _cfg = dict(GEM_MODE_REGISTRY[_base])
    _cfg["tickers"] = dict(_cfg["tickers"])
    _cfg["tickers"].update(_tk)
    if _bonds is not None:
        _cfg["bonds"] = list(_bonds)
    if _em is not None:
        _cfg["emerging"] = _em
    _chain = "/".join([_tk["developed"]] + ([_em] if _em else []) + [_tk["tbill"]] + (list(_bonds) if _bonds else []))
    _cfg["label"] = _cfg.get("label", _base) + f" [extended: {_chain} proxy]"
    GEM_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _tk, _bonds, _em, _cfg, _chain, _GEM_EXT_BASES


# --- Low-drawdown _ext modes (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extensions of the four trend-filter modes,
# same chain as the Nov-24 defensive extensions above:
#   developed VEU→VGTSX (same-index fund family proxy for VEU's
#   FTSE Developed ex-North-America exposure; VGTSX tracks the FTSE
#   Global All Cap ex US — broader, adds EM + small-cap; fund-level
#   overlap cost vs VEU −0.34pp/yr CAGR on 2007-03-08→2026-11-23,
#   monthly-return corr 0.998; 12m-momentum corr 0.9995);
#   cash-benchmark BIL→VFISX; bonds AGG→VBMFX (same Bloomberg
#   Aggregate index; mode-level overlap cost vs AGG |dCAGR| <= 0.17pp).
# BIL CHECK (Nov 25, code-read): BIL is NEVER held in this engine —
# defensive months hold bonds only; BIL appears solely as the
# absolute-momentum benchmark (mom_us <= mom_tbill). It is therefore
# a benchmark swap, NOT a held-cash swap: the DTB3-accrued cash series
# does not apply (no cash is ever held), and the defensive precedent
# (BIL→VFISX benchmark) is followed. The benchmark swap's effect is
# measured, not assumed: the trial bar is reproduction of the
# original's overlap-window figures to the digit.
# Original modes are untouched. Added AFTER the Sahm loop on purpose:
# _ext modes are NOT auto-twinned with _sahm (the _sahm twin of a base
# mode is copied whole where the task names it, e.g.
# gem_trend_200d_sahm_ext below). Earliest honest starts
# (runner-verified, §11): all four 1996-04-29 (VGTSX binds; the
# trend-filter NaN parks in bonds from day 1, so the curve starts at
# the VGTSX first-valid date).
_GEM_EXT_TREND = {
    "gem_trend_200d_ext": ("gem_trend_200d", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"]),
    "gem_trend_10m_ext": ("gem_trend_10m", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"]),
    "gem_trend_200d_sahm_ext": ("gem_trend_200d_sahm", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"]),
    "gem_trend_10m_sahm_ext": ("gem_trend_10m_sahm", {"developed": "VGTSX", "tbill": "VFISX"}, ["VBMFX"]),
}
for _ext, (_base, _tk, _bonds) in _GEM_EXT_TREND.items():
    _cfg = dict(GEM_MODE_REGISTRY[_base])
    _cfg["tickers"] = dict(_cfg["tickers"])
    _cfg["tickers"].update(_tk)
    _cfg["bonds"] = list(_bonds)
    _chain = "/".join([_tk["developed"], _tk["tbill"]] + list(_bonds))
    _cfg["label"] = _cfg.get("label", _base) + f" [extended: {_chain} proxy]"
    GEM_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _tk, _bonds, _cfg, _chain, _GEM_EXT_TREND


class GEMExact(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        if mode not in GEM_MODE_REGISTRY:
            raise ValueError(f"Unknown GEM mode: {mode}")
        cfg = GEM_MODE_REGISTRY[mode].copy()
        return cls(config=cfg, **cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        lb = kwargs.get("lookback_months", 12)
        max_lb = max(lb) if isinstance(lb, (list, tuple)) else lb
        super().__init__(min_history_months=max_lb)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.us = tickers["us"]
        self.developed = tickers["developed"]
        self.emerging = kwargs.get("emerging")
        self.bonds = kwargs.get("bonds", [])
        if isinstance(self.bonds, str):
            self.bonds = [self.bonds]
        self.tbill = tickers["tbill"]
        self.lookback_months = lb
        self.momentum_type = kwargs.get("momentum_type", "simple12")
        self.absolute_on = kwargs.get("absolute_on", "us_only")
        self.skip_month = kwargs.get("skip_month", False)
        self.trend_filter = kwargs.get("trend_filter")
        self.vol_target = kwargs.get("vol_target")
        self.equity_mode = kwargs.get("equity_mode", "2way")
        self.label = kwargs["label"]

        self.universe = {self.us, self.developed, self.tbill}
        if self.emerging:
            self.universe.add(self.emerging)
        self.universe.update(self.bonds)
        # Runner restricts its panel to these columns (common-period dropna
        # over the active mode's tickers only).
        self.PANEL_UNIVERSE = {t for t in self.universe if t}
        self.universe = [t for t in self.universe if t is not None]

    def init_weights(self):
        """Required by Algo base class"""
        return None

    def _compute_momentum(self, series: pd.Series, at_date=None) -> float:
        if at_date is None:
            at_date = series.index[-1]
        hist = series.loc[:at_date]
        # AUDIT FIX 2026-10-15: Antonacci (2012/2016, SSRN 2042750) works on
        # MONTHLY data ("All monthly return data begins in January 1974").
        # Momentum must be measured on month-end closes, not lb*21 daily
        # steps: e.g. 12m = current month-end close / month-end close 12
        # months ago - 1. The old iloc[-lb*21] drifted a few days off the
        # true month-end.
        me = hist.groupby(hist.index.to_period("M")).tail(1)
        # AUDIT FIX 2026-10-12: momentum_type (gem_momentum_13612) was
        # stored but never used — the "1-3-6-12" mode ran plain 12m
        # momentum, byte-identical to gem_classic. Now honors the type:
        # "13612" = mean of 1/3/6/12m returns (Keller/Keuning style);
        # otherwise the lookback_months list (multi_lookback) or scalar.
        if self.momentum_type == "13612":
            lbs = [1, 3, 6, 12]
        else:
            lbs = (
                list(self.lookback_months)
                if isinstance(self.lookback_months, (list, tuple))
                else [self.lookback_months]
            )
        # AUDIT FIX 2026-10-12: skip_month (gem_dual_12_1) was stored but
        # never used — the "12,1" mode ran plain 12m momentum. With the
        # skip, momentum is measured from (lb+1) months ago to 1 month ago,
        # avoiding short-term reversal contamination. On month-end data the
        # skip is 1 month-end observation (was 21 daily steps).
        skip_m = 1 if self.skip_month else 0
        rets = []
        for lb in lbs:
            if len(me) < lb + skip_m + 1:
                return -np.inf
            rets.append(me.iloc[-1 - skip_m] / me.iloc[-1 - skip_m - lb] - 1.0)
        return float(np.mean(rets))

    def _compute_trend_filter(self, series: pd.Series) -> pd.Series:
        if self.trend_filter == "sma_10m":
            sma = series.rolling(10 * 21).mean()
            return series > sma
        elif self.trend_filter == "sma_200d":
            sma = series.rolling(200).mean()
            return series > sma
        return pd.Series(True, index=series.index)

    def run(self, S: pd.DataFrame) -> AlgoResult:
        """
        HAA-style: filter S to universe, monthly EOM signals + daily fixed-shares drift
        Intra-month trend filter override (sell if SMA cross mid-month)
        """
        # Filter S to only required tickers (exact HAA style)
        S = S.reindex(columns=self.universe).sort_index().ffill()

        # Find first date where all prices exist for this strategy
        valid_start = S.dropna(how="any").index.min()
        if pd.isna(valid_start):
            raise ValueError("No overlapping history for all required tickers")
        S = S.loc[valid_start:]  # plot & compute only from here onward

        # Monthly rebalance dates (last trading day of month)
        # NB: resample('ME') drops months ending on weekends/holidays;
        # groupby(to_period) keeps the last trading day of every month.
        _s_valid = S.dropna(how="all")
        monthly_dates = _s_valid.groupby(_s_valid.index.to_period("M")).tail(1).index

        B_monthly = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)

        # Sahm gate (#78): defensive only when the absolute-momentum trigger
        # fires AND the Sahm Rule signals a recession.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(monthly_dates)

        # Pre-compute trend filter for every day
        trend_series = {}
        if self.trend_filter:
            for asset in [self.us]:
                if asset in S.columns:
                    trend_series[asset] = self._compute_trend_filter(S[asset])

        for t in monthly_dates:
            hist = S.loc[:t]
            _lb = self.lookback_months
            max_lb = (max(_lb) if isinstance(_lb, (list, tuple)) else _lb) * 21
            if len(hist) < max_lb + 10:
                continue

            mom_us = self._compute_momentum(hist[self.us], t)
            mom_dev = self._compute_momentum(hist[self.developed], t) if self.developed else -np.inf
            mom_em = self._compute_momentum(hist[self.emerging], t) if self.emerging else -np.inf
            mom_tbill = self._compute_momentum(hist[self.tbill], t)

            trend_pass = trend_series.get(self.us, pd.Series(True)).loc[t] if self.trend_filter else True

            vol_scale = 1.0
            if self.vol_target:
                recent_vol = hist[self.us].pct_change().rolling(252).std().iloc[-1] * np.sqrt(252)
                vol_scale = self.vol_target / recent_vol if recent_vol > 0 else 1.0
                vol_scale = np.clip(vol_scale, 0.2, 2.0)

            target_weights = pd.Series(0.0, index=self.universe)

            is_defensive = self.absolute_on == "us_only" and (mom_us <= mom_tbill or not trend_pass)
            if sahm_gate and is_defensive:
                # #78: gate the defensive trigger on the Sahm Rule.
                is_defensive = bool(sahm_trig.get(t, False))

            if is_defensive:
                w = vol_scale / len(self.bonds) if self.bonds else 0
                for b in self.bonds:
                    target_weights[b] = w
            else:
                # AUDIT FIX 2026-10-12: gem_3way_equity (equity_mode="3way")
                # previously ignored self.emerging entirely — the mode was
                # labeled "3-Way Equity (US / Dev ex-US / EM)" but ran 2-way.
                # Now selects the strongest of US / developed / EM by the
                # same momentum score when equity_mode == "3way".
                if self.equity_mode == "3way" and self.emerging:
                    cands = {self.us: mom_us, self.developed: mom_dev, self.emerging: mom_em}
                    best = max(cands, key=lambda k: cands[k])
                    target_weights[best] = vol_scale
                elif mom_us > mom_dev:
                    target_weights[self.us] = vol_scale
                else:
                    target_weights[self.developed] = vol_scale

            B_monthly.loc[t] = target_weights

        # Daily fixed-shares drift with intra-month trend override
        X_daily = S.pct_change().add(1.0).fillna(1.0)
        B_daily = pd.DataFrame(0.0, index=S.index, columns=self.universe)

        current_target = pd.Series(0.0, index=self.universe)
        for dt in S.index:
            if dt in B_monthly.index:
                current_target = B_monthly.loc[dt]

            # Intra-month trend override (sell if trend fails mid-month)
            if self.trend_filter:
                trend_pass_today = trend_series.get(self.us, pd.Series(True)).loc[dt]
                if not trend_pass_today:
                    current_target = pd.Series(0.0, index=self.universe)
                    w = 1.0 / len(self.bonds) if self.bonds else 0
                    for b in self.bonds:
                        current_target[b] = w

            drifted = current_target * X_daily.loc[dt]
            total = drifted.sum()
            gross = current_target.sum()
            if total > 0 and gross > 0:
                # AUDIT FIX 2026-10-13: preserve the target gross exposure.
                # The old `drifted / total` renormalized every day to sum
                # 1.0, which silently erased vol_scale (0.2-2.0x) and made
                # gem_vol_target_10 byte-identical to gem_classic. Drift is
                # still accounted for via the relative weights; gross stays
                # at the intended vol_scale (1.0 for all other modes, so
                # their economics are unchanged).
                B_daily.loc[dt] = drifted / total * gross  # renormalization (matches HAA drift)
            else:
                B_daily.loc[dt] = current_target

        return AlgoResult(X_daily, B_daily)


# =============================================================================
# Plotting & summary (plots start from valid_start date)
# =============================================================================


def plot_gem_dashboard(equity, benchmark, daily_rets, weights, label="GEM"):
    plt.figure(figsize=(15, 12))
    gs = gridspec.GridSpec(4, 1, height_ratios=[2.5, 1.2, 1.6, 2.0])

    ax1 = plt.subplot(gs[0])
    ax1.plot(equity, label=f"{label} (Final: {equity.iloc[-1]:.2f}x)", color='navy', lw=2)
    ax1.plot(benchmark.reindex(equity.index), label="SPY", color='gray', ls='--', alpha=0.7)
    ax1.set_yscale('log')
    ax1.set_title(f"{label} Strategy (from first complete price date)", fontsize=14, fontweight='bold')
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    ax2 = plt.subplot(gs[1], sharex=ax1)
    dd = (equity / equity.cummax() - 1) * 100
    ax2.fill_between(dd.index, dd, 0, color='crimson', alpha=0.3)
    ax2.set_title("Drawdown (%)")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.grid(True, alpha=0.3)

    ax3 = plt.subplot(gs[2], sharex=ax1)
    vol = daily_rets.rolling(252).std() * np.sqrt(252) * 100
    ax3.plot(vol, color='orange', lw=1.5)
    ax3.set_title("Rolling 1-Year Volatility (%)")
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax3.grid(True, alpha=0.3)

    ax4 = plt.subplot(gs[3])
    weights.plot.area(ax=ax4, stacked=True, alpha=0.8, cmap='tab10')
    ax4.set_ylim(0, 1)
    ax4.set_title("Asset Allocation")
    ax4.legend(loc='center left', bbox_to_anchor=(1.01, 0.5), fontsize=8)

    plt.tight_layout()
    plt.show()


from taa_common.metrics import compute_perf_summary


def print_performance_summary(equity, daily_rets, label="GEM"):
    cagr, max_dd, vol, sharpe = compute_perf_summary(equity, daily_rets)
    print("-" * 60)
    print(f"PERFORMANCE SUMMARY: {label}")
    print("-" * 60)
    print(f"Period:         {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:    {equity.iloc[-1]:.2f}x")
    print(f"CAGR:           {cagr:8.2%}")
    print(f"Max Drawdown:   {max_dd:8.2%}")
    print(f"Volatility:     {vol:8.2%}")
    print(f"Sharpe Ratio:   {sharpe:8.2f}")
    print("-" * 60 + "\n")


# =============================================================================
# Main – run all variants
# =============================================================================


def main():
    all_tickers = set(["SPY"])
    for cfg in GEM_MODE_REGISTRY.values():
        all_tickers.add(cfg["us"])
        if cfg["developed"] is not None:
            all_tickers.add(cfg["developed"])
        if cfg["emerging"] is not None:
            all_tickers.add(cfg["emerging"])
        all_tickers.add(cfg["tbill"])
        bonds = cfg["bonds"]
        if bonds is not None:
            if isinstance(bonds, list):
                all_tickers.update(b for b in bonds if b is not None)
            else:
                all_tickers.add(bonds)

    all_tickers.discard(None)

    print(f"Downloading data for {len(all_tickers)} tickers...")
    prices = yf.download(
        sorted(all_tickers),
        start="2000-01-01",
        auto_adjust=True,
        progress=True,
    )["Close"].ffill()

    benchmark = prices[GEM_MODE_REGISTRY["gem_classic"]["tickers"]["us"]]

    for mode in GEM_MODE_REGISTRY:
        print(f"\n{'=' * 60}")
        print(f"Running {mode}: {GEM_MODE_REGISTRY[mode]['label']}")
        print(f"{'=' * 60}")

        strat = GEMExact.from_registry(mode)
        try:
            res = strat.run(prices)
            daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + daily_rets).cumprod()

            bench_aligned = benchmark.reindex(equity.index).ffill()
            bench_aligned = bench_aligned / bench_aligned.iloc[0]

            print_performance_summary(equity, daily_rets, strat.label)
            plot_gem_dashboard(equity, bench_aligned, daily_rets, res.B, strat.label)

        except Exception as e:
            print(f"Error in {mode}: {e}\n")


if __name__ == "__main__":
    main()
