#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Site: BestFolio blog, "How to Add Gold and Managed Futures Without Giving
    Up Your Equity Upside" (the SmartStack(TM) return-stacking overlay engine).
  - URL: https://bestfolio.app/blog/smartstack-return-stacking-without-giving-up-equity
  - Published: 2026-04-10; updated 2026-10-18 (backtest cards rerun Oct 15,
    2026; managed-futures history pre-KMLM switched to the BTOP 50 index with
    DBMF from 2019). Page captured 2026-10-21 into
    docs/literature/web/bestfolio-smartstack/.
  - Status: practitioner source / LABELED RECONSTRUCTION. The article
    publishes the exact 5-step overlay ladder and the four card numbers, but
    NOT the base strategies' exact ticker universes, so the four base
    strategies below are our labeled reconstructions of BestFolio's HAA,
    VAA-G4, ADM and Composite Momentum variants.
  - Inspiration cited by the article: Quantica Capital (Zurich), Mar 2026
    research note "If You Can't Beat It, Stack It: How Portable Alpha
    Overlays May Enhance Equity Returns" (stacking gold + managed futures on
    the S&P 500 added ~+5.2%/yr and ~+1.7%/yr respectively over ten years).
  - What we implemented: the article's 5-step priority ladder, applied
    monthly to the base strategy's allocation: (1) return-stacked ETFs where
    a purpose-built product exists (LQD -> RSBT); (2) 3x leveraged ETFs at
    1/3 weight (SPY -> UPRO, QQQ -> TQQQ, TLT -> TMF); (3) 2x leveraged ETFs
    at 1/2 weight (VNQ -> URE, VEA -> EFO); (4) synthetic overlay (keep the
    base position at full weight and add a managed-futures overlay on top)
    for assets with no leveraged equivalent (DBC, AGG, BND, and by our
    labeled extension: EFA, EEM, IWM, VWO, SCZ, TIP, IEF, GLD); (5) cash
    (BIL, SHY) passes through unchanged. Every unit of capital freed by steps
    2-3 is split 50/50 into GLD (gold) and KMLM (managed futures).
  - Our deviations (all labeled in code):
    (D1) Base strategies are reconstructions: HAA = ETF G9/T4 (SPY, QQQ,
    IWM, VEA, VWO, VNQ, DBC, IEF, TLT; top-4 by 13612U; TIP canary scored
    not held; defensive best-of BIL/IEF) matching the article's "dynamic
    nine-asset rotation"; VAA-G4 = G4/T1 (offensive SPY/VEA/VWO/AGG, top-1 by
    13612W, breadth B=4 -> 100% best defensive bond SHY/IEF/LQD by 13612W);
    ADM = Accelerating Dual Momentum (SPY vs SCZ by avg 1/3/6m momentum,
    winner if >0 else best 1m of TLT/TIP); Composite Momentum = BestFolio's
    own published rule (top-4 by 8m momentum of SPY/QQQ/EFA/EEM/VNQ/GLD/TLT/
    IEF, SPY 200d-SMA gate -> 60% IEF + 40% GLD) matching
    strategy_compositemomentum.py's composite_standard mode.
    (D2) BTOP 50 index history is not freely downloadable, so the
    pre-KMLM managed-futures chain is: KMLM (2020-12+) <- DBMF (2019-05+)
    <- RYMFX (Rydex Managed Futures Strategy Fund, 2007-02+, monthly std
    ~2.6% — CTA-like; labeled BTOP50 substitute). This is the same
    substitution the repo's grdg sandbox builder documents for its
    pre-2019 DBMF sleeve (data/pull_grdg_inputs.py).
    (D3) RSBT starts 2023-02; pre-inception we use a labeled substitute:
    50% LQD + 50% managed-futures chain (captures RSBT's bonds+MF semantics).
    (D4) Leveraged ETFs pre-inception use labeled underlying-x-multiple
    proxies resampled from DAILY returns (captures volatility decay, ignores
    expense ratios): 3x SPY/QQQ/TLT, 2x VNQ/VEA. URE/EFO real data comes
    from data/smartstack_ure_efo_daily.csv (builder registered in
    data/ensure_cache.py).
    (D5) Gold pre-GLD (2004-11) uses GC=F futures (labeled).
    (D6) Sharpe reported vs zero; the article's current cards measure Sharpe
    above cash.
  - Validation: measured (our window) vs the article's current cards
    (full-history, ~Oct 18 2026): HAA SmartStack 18.4%/-22.7%/1.05 (Std
    16.4%/-19.5%/1.10); VAA-G4 SmartStack 18.7%/-18.8%/0.93 (Std
    16.0%/-20.9%/0.92); ADM SmartStack 15.9%/-28.3%/0.82 (Std
    15.7%/-25.8%/0.85); Composite Momentum SmartStack 16.1%/-36.4%/0.86
    (Std 12.4%/-20.3%/0.90). See __main__ smoke output + WHERE TO FIND
    RESULTS. Expect PARTIAL at best: our bases are reconstructions, so
    absolute levels will differ; the informative check is the DELTA
    (SmartStack minus Standard) direction.
  - Smoke run 2026-10-21 (monthly-rebalanced, Sharpe vs zero; MF chain =
    KMLM <- DBMF <- RYMFX):
    smartstack_haa 2008-07-31->2026-10-31 (220m): base 12.65%/1.24/-10.82%
    vs stack 13.90%/1.05/-15.93% (dCAGR +1.25pp vs publ +2.0pp; dSharpe
    -0.20 vs -0.05; MaxDD deeper in both) — matches the article's "trade,
    not a free lunch".
    smartstack_vaag4 same window: base 8.86%/0.71/-24.90% vs stack
    7.24%/0.51/-31.92% (dCAGR -1.62pp vs publ +2.7pp) — DIVERGES: our
    Keller-faithful recon parks 100% in AGG (top-1 offensive) through
    2008-2009, so the step-4 MF overlay runs at full intensity in the
    crisis; BestFolio's VAA-G4 instead goes fully defensive ("sidestepped
    2008 and 2022 almost entirely"), idling the overlay. Base-recon
    difference, not an overlay bug.
    smartstack_adm 2008-06-30->2026-10-31 (221m): base 13.88%/0.98/-24.83%
    vs stack 15.24%/0.90/-24.05% (dCAGR +1.36pp vs publ +0.2pp; dSharpe
    -0.09 vs -0.03) — direction matches.
    smartstack_compmom 2007-03-31->2026-10-31 (236m): base
    5.82%/0.67/-19.57% vs stack 7.70%/0.63/-27.07% (dCAGR +1.87pp vs publ
    +3.7pp; dSharpe -0.04 vs publ -0.04 EXACT) — matches the "leverage
    tax" story (monthly sampling understates intra-month 3x-ETF
    drawdowns, so our -27.07% vs their -36.4%).
    Ladder mechanics unit-checked (SPY 100% -> UPRO 1/3 + GLD 1/3 + MF 1/3;
    DBC 50%/BIL 50% -> DBC .5 + MF overlay .5 + BIL .5 passthrough;
    LQD -> RSBT same weight).
  - Re-verified 2026-11-11 for promotion (cached data only, no FMP; window
    extended one month, through 2026-11-30; same code, same chains):
    smartstack_haa 2008-07-31->2026-11-30 (221m): base 12.43%/1.22/-10.82%
    vs stack 13.49%/1.02/-15.93% (dCAGR +1.06pp vs publ +2.0pp; dSharpe
    -0.21 vs -0.05).
    smartstack_vaag4 same window (221m): base 8.72%/0.70/-24.90% vs stack
    6.62%/0.48/-31.92% (dCAGR -2.10pp vs publ +2.7pp) — STILL DIVERGES,
    same documented base-recon reason (see KNOWN DISCREPANCY below).
    smartstack_adm 2008-06-30->2026-11-30 (222m): base 13.68%/0.97/-24.83%
    vs stack 14.79%/0.87/-24.05% (dCAGR +1.11pp vs publ +0.2pp; dSharpe
    -0.10 vs -0.03).
    smartstack_compmom 2007-03-31->2026-11-30 (237m): base
    5.74%/0.66/-19.57% vs stack 7.26%/0.60/-27.07% (dCAGR +1.52pp vs publ
    +3.7pp; dSharpe -0.06 vs publ -0.04 — the Oct 21 smoke's exact -0.04
    match moved with the extra month of data).
    The extra month moves each delta by <=0.5pp; the verdict is unchanged.
  - KNOWN DISCREPANCY (VAA-G4 delta, NOT a code bug — do not "fix" the
    overlay to chase it): our Keller-faithful VAA-G4 recon holds 100% AGG
    (top-1 offensive) through 2008-2009, so the step-4 synthetic MF overlay
    runs at full intensity through the crisis and the stack LOSES 2.10pp
    CAGR vs its base (6.62% vs 8.72%), while the article's VAA-G4 card
    GAINS 2.7pp (18.7% vs 16.0%) because BestFolio's VAA-G4 goes fully
    defensive in 2008/2022, idling the overlay. The divergence is a
    base-recon difference (their defensive rule is unpublished), not an
    overlay-engine defect: the same engine adds +1.06pp / +1.11pp / +1.52pp
    on the other three bases. Verdict: PARTIAL — overlay engine validated
    and 3-of-4 delta patterns match; absolute levels not comparable
    (unpublished base universes).
  - EXTENDED PROXY MODE (defensive-extension program, Nov 24, 2026):
    smartstack_haa_ext — same HAA G9/T4 recon with VEA->EFA only, BIL
    kept; EFA has no leveraged equivalent in the ladder, so it takes the
    step-4 synthetic MF overlay (keep full weight + add MF on top)
    instead of VEA's 2x-at-1/2 (EFO) treatment. Window 2008-07-31 ->
    2007-02-28. Re-verified runner-path (Nov 24 panel): 13.58% / 0.95 /
    -15.92% (2007-02-28 -> 2026-11-30) vs original 13.22% / 0.97 /
    -15.93% on its 2008-07-31 window; overlap-window cost nil (13.22%
    vs 13.22%). The BIL->VFISX variant was NOT attempted: it crashes
    KeyError 'BIL' on the hardcoded defensive fallback (and would change
    the cash leg's meaning — VFISX is not in _CASH_LIKE, so it would gain
    a leveraged MF overlay on defensive months instead of passing
    through clean).

ALGORITHM INTUITION:
  Return stacking (portable alpha for retail): instead of FUNDING
  diversification by selling what works, keep the base strategy's exposure
  intact and LAYER diversifiers on top using capital-efficient instruments.
  Holding UPRO at 33% gives ~100% S&P exposure for 33% of the capital; the
  freed 67% buys gold + managed futures. The bet: gold and managed futures
  have positive expected return with low/negative correlation to the base
  TAA strategy (Quantica's 2026 finding), so stacking raises CAGR without a
  proportional rise in risk. The base strategy supplies regime-awareness;
  the overlay supplies persistent diversifying return streams.

WHEN IT WORKS:
  When the base strategy is risk-on through equity bull markets (the freed
  capital compounds in gold/MF on top of full equity exposure) and when gold
  or managed futures trend (2019-2024 for both). Works best when the base
  already has a defensive mode, so the overlay's extra gross exposure is not
  running at full intensity through bear markets (the article's explanation
  for VAA-G4 being the cleanest win: CAGR +2.7pp AND shallower drawdown).

WHEN IT DOESN'T:
  Choppy markets where leveraged-ETF volatility decay eats the freed-capital
  funding (the "leverage tax" — Composite Momentum's drawdown stretching to
  -36.4% on the article's cards); V-shaped reversals that whipsaw managed
  futures (the article cites 2025); gold's own brutal regimes (1990s); rate
  shocks where the synthetic MF overlay on the bond sleeve correlates with
  the base (2022). The overlay ADDS gross exposure, so in correlated crashes
  it deepens the drawdown unless the base is already defensive.

PAPER-UNIQUE ITEMS:
  - The 5-step priority ladder as a mechanical capital-funding rule:
    return-stacked ETF > 3x-at-1/3 > 2x-at-1/2 > synthetic MF overlay >
    cash passthrough, with freed capital ALWAYS split 50/50 GLD/KMLM.
  - Application of stacking on top of DYNAMIC TAA bases (not just the S&P
    500 as in Quantica's paper).
  - The labeled proxy chain discipline: real ETF where it exists,
    underlying-multiple daily-resampled proxies pre-inception, BTOP50 ->
    DBMF -> KMLM chain for managed futures (ours: naive-TSMOM -> DBMF ->
    KMLM, labeled).
  - Replication status: labeled reconstruction; base universes not published.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. Expect the overlay to deepen the base's drawdown in
    the crash leg: stacked equity exposure (UPRO/TQQQ at fractional weight)
    falls ~3x the daily move while gold/MF overlays only partially offset;
    the article notes -36.4% for Composite Momentum SmartStack vs -20.3%
    standard, "the leverage tax from the 3x ETFs showing up in the worst-
    case episodes". [reported by source; to verify in our run]
  - Episode: 2022 rate shock. Synthetic MF overlay on bond sleeves (IEF/
    TLT/TIP kept at full weight + MF on top) likely correlates with the
    base's bond drawdown; MF whipsawed. [inferred from strategy type]
  - Episode: Mar 2020 V-reversal. Managed futures whipsawed by the sharp
    reversal; gold spiked then faded. [inferred; article cites 2025 as the
    analogous MF whipsaw]
  - Lesson (source): SmartStack works best when the base already has a
    defensive mode; the extra return costs extra drawdown otherwise.

WHERE TO FIND RESULTS:
  - Root file: strategy_smartstack.py (this file; promoted 2026-11-11).
    Paper-map row added by the promotion coordinator (not in this file's
    change set); spec: docs/specs/strategy_smartstack.md.
  - Sandbox source: research/sandbox/sandbox_strategy_smartstack.py
    (validation origin; kept for provenance).
  - Source page/PDF: docs/literature/web/bestfolio-smartstack/ (source.md
    + page text; PDF best-effort).
  - Data cache: data/smartstack_ure_efo_daily.csv (builder
    data/pull_smartstack_ure_efo.py, registered in data/ensure_cache.py).
  - Smoke output: run `python3 strategy_smartstack.py` from the repo root;
    measured base-vs-stack stats print per mode, plus the AlgoResult
    equity check and the B/X rebuild check (returns rebuilt from .B/.X
    must match the mode's own returns).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections; stale docs are worse than no docs; mark "needs review" over wrong.
  Specifically: ladder step changes -> ALGORITHM INTUITION + PAPER-UNIQUE
  ITEMS; new proxy in a chain -> SOURCE deviations (D1-D6) + this note's
  chain description; base-strategy rule change -> SOURCE (D1) and the mode's
  registry citation; new validation run -> WHERE TO FIND RESULTS. The
  article's cards are re-run by BestFolio periodically — if their numbers
  move, update SOURCE, don't silently keep stale card figures.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file lives at <root>/; repo root is HERE (the sandbox copy lived at
# <root>/research/sandbox/ and computed two levels up — do not copy that).
REPO = HERE
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402  (runner B/X contract)

# Linked data cache: URE/EFO daily closes (missing from taa_prices.csv).
# Fails loudly naming the builder if the cache cannot be produced.
URE_EFO_CACHE = ensure_cache("smartstack_ure_efo_daily.csv")

DATA_DIR = os.path.join(REPO, "data")
SHARED_PRICES = os.path.join(DATA_DIR, "taa_prices.csv")

# Declare-then-use (Oct 17, 2026): every root strategy module must declare
# its data sources or the runner fails loudly. run() self-loads the two
# CSVs below and ignores the runner panel (SELF_LOADING, prometheustrend
# precedent), so the yahoo/fmp/fred lists are empty.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["smartstack_ure_efo_daily.csv", "taa_prices.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals. Labeled reconstructions of BestFolio's four base variants; the
# article does not publish their exact universes (see SOURCE D1).
# ---------------------------------------------------------------------------
SMARTSTACK_MODE_REGISTRY = {
    "smartstack_haa": {
        "label": "SmartStack over HAA (ETF G9/T4 recon)",
        "base": "haa_g9",
        "tickers": {
            "offensive": ["SPY", "QQQ", "IWM", "VEA", "VWO", "VNQ", "DBC", "IEF", "TLT"],
            "canary": "TIP",
            "defensive": ["BIL", "IEF"],
            "gold": "GLD",
            "mf_etf": "KMLM",
        },
        "top_n": 4,
        "citation": (
            "BestFolio SmartStack (2026) over HAA; base = labeled recon of "
            "BestFolio's 'dynamic nine-asset rotation' HAA (ETF G9/T4, "
            "13612U, TIP canary, best-of BIL/IEF defense)."
        ),
    },
    "smartstack_vaag4": {
        "label": "SmartStack over VAA-G4 (recon)",
        "base": "vaa_g4",
        "tickers": {
            "offensive": ["SPY", "VEA", "VWO", "AGG"],
            "defensive_bonds": ["SHY", "IEF", "LQD"],
            "gold": "GLD",
            "mf_etf": "KMLM",
        },
        "citation": (
            "BestFolio SmartStack (2026) over VAA-G4; base = labeled recon "
            "(G4/T1, 13612W, breadth B=4 -> best defensive bond)."
        ),
    },
    "smartstack_adm": {
        "label": "SmartStack over Accelerating Dual Momentum (recon)",
        "base": "adm",
        "tickers": {
            "risky": ["SPY", "SCZ"],
            "defensive": ["TLT", "TIP"],
            "gold": "GLD",
            "mf_etf": "KMLM",
        },
        "citation": (
            "BestFolio SmartStack (2026) over ADM; base = Accelerating Dual "
            "Momentum recon (SPY vs SCZ avg 1/3/6m; else best 1m TLT/TIP)."
        ),
    },
    "smartstack_compmom": {
        "label": "SmartStack over Composite Momentum (recon)",
        "base": "compmom",
        "tickers": {
            "funds": ["SPY", "QQQ", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"],
            "canary": "SPY",
            "def_bond": "IEF",
            "def_gold": "GLD",
            "mf_etf": "KMLM",
        },
        "top_n": 4,
        "mom_months": 8,
        "sma_days": 200,
        "citation": (
            "BestFolio SmartStack (2026) over Composite Momentum; base = "
            "BestFolio's published rule (top-4 by 8m momentum, SPY 200d gate "
            "-> 60% IEF + 40% GLD)."
        ),
    },
    # Extended-window proxy mode (defensive-extension program, Nov 24 2026):
    # same HAA G9/T4 recon with VEA->EFA only, BIL kept (the BIL->VFISX
    # variant crashes KeyError 'BIL' on the hardcoded defensive fallback
    # and is NOT attempted). EFA has no leveraged equivalent in the
    # article's ladder, so it takes the labeled step-4 synthetic
    # managed-futures overlay (keep full weight + add MF on top) instead
    # of VEA's 2x-at-1/2 (EFO) treatment. Window extends 2008-07-31 ->
    # 2007-02-28. Original smartstack_haa untouched.
    "smartstack_haa_ext": {
        "label": "SmartStack over HAA (ETF G9/T4 recon) — extended proxy (EFA for VEA)",
        "base": "haa_g9",
        "tickers": {
            "offensive": ["SPY", "QQQ", "IWM", "EFA", "VWO", "VNQ", "DBC", "IEF", "TLT"],
            "canary": "TIP",
            "defensive": ["BIL", "IEF"],
            "gold": "GLD",
            "mf_etf": "KMLM",
        },
        "top_n": 4,
        "citation": (
            "BestFolio SmartStack (2026) over HAA — EXTENDED PROXY mode "
            "(Nov 24, 2026): same labeled HAA G9/T4 recon with VEA->EFA "
            "only, BIL kept; EFA takes the step-4 synthetic MF overlay "
            "(no leveraged equivalent); window from 2007-02-28 vs "
            "2008-07-31 for the original."
        ),
    },
}

MODE_REGISTRY = SMARTSTACK_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "SmartStack": ["smartstack_haa", "smartstack_vaag4", "smartstack_adm", "smartstack_compmom", "smartstack_haa_ext"]
}

# ---------------------------------------------------------------------------
# Overlay ladder maps (article steps 1-3). Steps 4-5 handled in code.
# ---------------------------------------------------------------------------
_LADDER_3X = {"SPY": "UPRO", "QQQ": "TQQQ", "TLT": "TMF"}  # 1/3 weight
_LADDER_2X = {"VNQ": "URE", "VEA": "EFO"}  # 1/2 weight
_LADDER_STACKED = {"LQD": "RSBT"}  # same weight
_CASH_LIKE = {"BIL", "SHY"}  # passthrough
# Every other base holding (DBC, AGG, BND, TIP, IEF, EFA, EEM, IWM, VWO,
# SCZ, GLD, ...) has no leveraged equivalent in the article's ladder ->
# synthetic overlay: keep full weight + add same weight of managed futures
# (our labeled extension of the article's step-4 examples DBC/AGG/BND).


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def _load_daily(tickers):
    """Daily adjusted closes for ``tickers`` from the shared price cache."""
    df = pd.read_csv(SHARED_PRICES, index_col=0, parse_dates=True, usecols=["Date"] + list(tickers))
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[~df.index.isna()].sort_index()
    df.index = df.index.tz_localize(None)
    return df


def _load_ure_efo():
    df = pd.read_csv(URE_EFO_CACHE, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[~df.index.isna()].sort_index()
    df.index = df.index.tz_localize(None)
    return df


def _month_end(daily):
    m = daily.resample("ME").last()
    m.index = m.index.tz_localize(None)
    return m


def _splice_returns(real_ret, proxy_ret):
    """Monthly return series: real where available, else the labeled proxy."""
    out = proxy_ret.copy()
    mask = real_ret.notna()
    out[mask] = real_ret[mask]
    return out


def _leveraged_proxy_from_daily(underlying_daily_ret, multiple):
    """Labeled pre-inception proxy for a leveraged ETF: underlying daily
    return x multiple, compounded to month-end. Captures volatility decay;
    ignores expense ratios (labeled)."""
    px = (1.0 + multiple * underlying_daily_ret.fillna(0.0)).cumprod()
    m = px.resample("ME").last()
    return m.pct_change(fill_method=None)


def _build_chains(daily):
    """Build every instrument chain used by the ladder as a MONTHLY RETURN
    series (spliced real + labeled proxies). NaN is preserved wherever no
    data exists — never silently filled — so the valid window is computed
    honestly downstream."""
    chains = {}
    ret_d = daily.pct_change(fill_method=None)

    # --- Gold: GLD, else GC=F futures (labeled) ---
    gold_ret_m = _month_end(daily[["GLD", "GC=F"]]).pct_change(fill_method=None)
    chains["GOLD"] = _splice_returns(gold_ret_m["GLD"], gold_ret_m["GC=F"])

    # --- Managed futures: KMLM <- DBMF <- RYMFX (labeled BTOP50 substitute)
    # RYMFX = Rydex Managed Futures Strategy Fund (mutual fund, 2007-02+).
    # Same substitution the repo's grdg builder documents for its pre-2019
    # DBMF sleeve: daily BTOP50 values are not freely downloadable.
    mf_ret_m = _month_end(daily[["KMLM", "DBMF", "RYMFX"]]).pct_change(fill_method=None)
    mf_ret = _splice_returns(mf_ret_m["KMLM"], mf_ret_m["DBMF"])
    chains["MF"] = _splice_returns(mf_ret, mf_ret_m["RYMFX"])

    # --- RSBT: real <- 50% LQD + 50% MF substitute (labeled) ---
    rsbt_ret_m = _month_end(daily[["RSBT", "LQD"]]).pct_change(fill_method=None)
    mf_aligned = chains["MF"].reindex(rsbt_ret_m.index)
    rsbt_proxy = 0.5 * rsbt_ret_m["LQD"] + 0.5 * mf_aligned
    chains["RSBT"] = _splice_returns(rsbt_ret_m["RSBT"], rsbt_proxy)

    # --- 3x: real <- underlying x3 (labeled) ---
    for lev, under in [("UPRO", "SPY"), ("TQQQ", "QQQ"), ("TMF", "TLT")]:
        real_m = _month_end(daily[[lev]]).pct_change(fill_method=None)[lev]
        proxy_m = _leveraged_proxy_from_daily(ret_d[under], 3.0)
        proxy_m = proxy_m.reindex(real_m.index)
        chains[lev] = _splice_returns(real_m, proxy_m)

    # --- 2x: real (own cache) <- underlying x2 (labeled) ---
    ure_efo = _load_ure_efo()
    for lev, under in [("URE", "VNQ"), ("EFO", "VEA")]:
        real_m = _month_end(ure_efo[[lev]]).pct_change(fill_method=None)[lev]
        proxy_m = _leveraged_proxy_from_daily(ret_d[under], 2.0)
        proxy_m = proxy_m.reindex(real_m.index)
        chains[lev] = _splice_returns(real_m, proxy_m)

    return chains


# ---------------------------------------------------------------------------
# Base strategies (labeled reconstructions; month-end signals, no lookahead)
# ---------------------------------------------------------------------------
def _mom_13612U(px_m):
    r = [px_m.pct_change(m, fill_method=None) for m in (1, 3, 6, 12)]
    return (r[0] + r[1] + r[2] + r[3]) / 4.0


def _mom_13612W(px_m):
    r1 = px_m.pct_change(1, fill_method=None)
    r3 = px_m.pct_change(3, fill_method=None)
    r6 = px_m.pct_change(6, fill_method=None)
    r12 = px_m.pct_change(12, fill_method=None)
    return 12 * r1 + 4 * r3 + 2 * r6 + r12


def _base_haa_g9(px_m, cfg):
    """ETF G9/T4 recon: top-4 offensive by 13612U; TIP canary (scored, not
    held); defensive = best 13612U of BIL/IEF if >0 else BIL."""
    off = cfg["tickers"]["offensive"]
    canary = cfg["tickers"]["canary"]
    defs = cfg["tickers"]["defensive"]
    top_n = cfg["top_n"]
    mom_o = _mom_13612U(px_m[off])
    mom_c = _mom_13612U(px_m[[canary]])[canary]
    mom_d = _mom_13612U(px_m[defs])
    cols = sorted(set(off) | set(defs))
    B = pd.DataFrame(0.0, index=px_m.index, columns=cols)
    for t in px_m.index:
        if mom_o.loc[t].isna().any() or pd.isna(mom_c.loc[t]):
            continue  # warmup: no signal yet -> no weights (no zero-fill)
        cm = mom_c.loc[t]
        if cm <= 0:  # canary bad -> defensive
            dm = mom_d.loc[t].dropna()
            pick = dm.idxmax() if not dm.empty and dm.max() > 0 else "BIL"
            B.loc[t, pick] = 1.0
            continue
        top = mom_o.loc[t].dropna().nlargest(top_n).index.tolist()
        if not top:
            B.loc[t, "BIL"] = 1.0
            continue
        B.loc[t, top] = 1.0 / len(top)
    return B


def _base_vaa_g4(px_m, cfg):
    """VAA-G4 recon: 13612W breadth; num_bad >= 4 -> 100% best defensive
    bond; else top-1 offensive."""
    off = cfg["tickers"]["offensive"]
    defs = cfg["tickers"]["defensive_bonds"]
    mom = _mom_13612W(px_m[off + defs])
    cols = sorted(set(off) | set(defs))
    B = pd.DataFrame(0.0, index=px_m.index, columns=cols)
    for t in px_m.index:
        mo = mom.loc[t, off]
        md = mom.loc[t, defs]
        if mo.isna().any() or md.isna().any():
            continue
        num_bad = int((mo <= 0).sum())
        if num_bad >= 4:
            B.loc[t, md.idxmax()] = 1.0
        else:
            B.loc[t, mo.idxmax()] = 1.0
    return B


def _base_adm(px_m, cfg):
    """Accelerating Dual Momentum recon: avg 1/3/6m momentum, SPY vs SCZ;
    winner if >0 else best 1m of TLT/TIP. Single asset."""
    risky = cfg["tickers"]["risky"]
    defs = cfg["tickers"]["defensive"]
    px = px_m[risky + defs]
    r1, r3, r6 = (
        px.pct_change(1, fill_method=None),
        px.pct_change(3, fill_method=None),
        px.pct_change(6, fill_method=None),
    )
    score = (r1 + r3 + r6) / 3.0
    cols = sorted(set(risky) | set(defs))
    B = pd.DataFrame(0.0, index=px_m.index, columns=cols)
    for t in px_m.index:
        s = score.loc[t, risky]
        if s.isna().any():
            continue
        winner = s.idxmax()
        if s[winner] > 0:
            B.loc[t, winner] = 1.0
        else:
            d1 = r1.loc[t, defs]
            if d1.isna().any():
                continue
            B.loc[t, d1.idxmax()] = 1.0
    return B


def _base_compmom(px_m, px_d, cfg):
    """Composite Momentum recon (BestFolio's published rule): SPY 200d-SMA
    gate -> top-4 by 8m momentum; else 60% IEF + 40% GLD."""
    funds = cfg["tickers"]["funds"]
    canary = cfg["tickers"]["canary"]
    top_n = cfg["top_n"]
    mom_m = cfg["mom_months"]
    sma_d = cfg["sma_days"]
    mom = px_m[funds].pct_change(mom_m, fill_method=None)
    sma = px_d[canary].rolling(sma_d, min_periods=sma_d).mean()
    sma_m = _month_end(sma.to_frame("sma"))["sma"]
    close_m = _month_end(px_d[[canary]])[canary]
    gate = close_m > sma_m
    cols = sorted(set(funds))
    B = pd.DataFrame(0.0, index=px_m.index, columns=cols)
    for t in px_m.index:
        if pd.isna(gate.get(t)) or mom.loc[t].isna().any():
            continue
        if gate.loc[t]:
            top = mom.loc[t].dropna().nlargest(top_n).index.tolist()
            B.loc[t, top] = 1.0 / len(top)
        else:
            B.loc[t, cfg["tickers"]["def_bond"]] = 0.60
            B.loc[t, cfg["tickers"]["def_gold"]] = 0.40
    return B


_BASE_BUILDERS = {
    "haa_g9": lambda px_m, px_d, cfg: _base_haa_g9(px_m, cfg),
    "vaa_g4": lambda px_m, px_d, cfg: _base_vaa_g4(px_m, cfg),
    "adm": lambda px_m, px_d, cfg: _base_adm(px_m, cfg),
    "compmom": _base_compmom,
}


# ---------------------------------------------------------------------------
# Overlay ladder
# ---------------------------------------------------------------------------
def apply_smartstack_ladder(base_w):
    """Apply the article's 5-step ladder to one month's base weight dict.

    Returns a dict of chain/ticker -> weight. Weights may sum above 1.0
    (that is the point of stacking). Freed capital from steps 2-3 is split
    50/50 into GOLD and MF chains."""
    out = {}
    freed = 0.0
    for ticker, w in base_w.items():
        if w == 0:
            continue
        if ticker in _LADDER_3X:
            out[_LADDER_3X[ticker]] = out.get(_LADDER_3X[ticker], 0.0) + w / 3.0
            freed += w * 2.0 / 3.0
        elif ticker in _LADDER_2X:
            out[_LADDER_2X[ticker]] = out.get(_LADDER_2X[ticker], 0.0) + w / 2.0
            freed += w / 2.0
        elif ticker in _LADDER_STACKED:
            out[_LADDER_STACKED[ticker]] = out.get(_LADDER_STACKED[ticker], 0.0) + w
        elif ticker in _CASH_LIKE:
            out[ticker] = out.get(ticker, 0.0) + w
        else:
            # Step 4 (labeled extension): no leveraged equivalent -> keep
            # the base position and add a managed-futures overlay on top.
            out[ticker] = out.get(ticker, 0.0) + w
            out["MF"] = out.get("MF", 0.0) + w
    out["GOLD"] = out.get("GOLD", 0.0) + freed / 2.0
    out["MF"] = out.get("MF", 0.0) + freed / 2.0
    return out



def _valid_return_mask(base_weights, chain_returns):
    """Return dates with a prior-month base signal and current overlay data.

    Portfolio returns at date t use weights decided at t-1. The validity
    gate must therefore shift the base-signal mask by one month while
    checking that the gold and managed-futures returns exist at t.
    """
    base_signal = base_weights.abs().sum(axis=1) > 0
    overlay_ok = chain_returns["GOLD"].notna() & chain_returns["MF"].notna()
    return base_signal.shift(1, fill_value=False) & overlay_ok


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class SmartStack(Algo):
    """BestFolio SmartStack(TM) return-stacking overlay engine (2026).

    Applies the article's 5-step priority ladder to a reconstructed base
    TAA strategy, monthly. See module docstring for the full spec.

    run() returns an AlgoResult (the runner's B/X contract): B is the
    STACKED weight frame (ladder legs + passthrough tickers; rows sum
    above 1.0 by design — that is the point of stacking) and X is 1 +
    the monthly return of each stacked leg, so the runner's
    (B.shift(1) * (X - 1)).sum(axis=1) reproduces the standalone stacked
    returns exactly. A leading row at the month-end before the valid
    window carries the real prior-month weights, so B.shift(1) at the
    first valid month uses them (prometheus/trinitypub precedent). The
    base-vs-stack diagnostics ride along as attributes (B_base, B_stack,
    equity_base, equity_stack, port_ret, base_port_ret).
    """

    SELF_LOADING = True  # run() self-loads its CSVs; runner panel ignored.

    def __init__(self, mode="smartstack_haa", **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode.lower()
        if self.mode not in SMARTSTACK_MODE_REGISTRY:
            raise ValueError(f"Unknown SmartStack mode: {mode}")
        self.config = SMARTSTACK_MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SmartStack":
        key = mode.lower()
        if key not in SMARTSTACK_MODE_REGISTRY:
            raise ValueError(f"Unknown SmartStack mode: {mode}")
        kwargs.pop("mode", None)
        return SmartStack(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        # Universe: base tickers + everything the chains need.
        need = set()
        for v in cfg["tickers"].values():
            need.update(v if isinstance(v, list) else [v])
        need.update(
            [
                "SPY",
                "QQQ",
                "TLT",
                "VNQ",
                "VEA",
                "LQD",
                "KMLM",
                "DBMF",
                "RYMFX",
                "RSBT",
                "GLD",
                "GC=F",
                "DBC",
                "UPRO",
                "TQQQ",
                "TMF",
            ]
        )
        need = sorted(need)
        daily = _load_daily(need)
        px_m = _month_end(daily)

        base_w = _BASE_BUILDERS[cfg["base"]](px_m, daily, cfg)

        chains = _build_chains(daily)
        chain_rets = pd.DataFrame(chains)

        # Stacked weights per month (columns = chains + passthrough tickers).
        stack_cols = sorted(set(chain_rets.columns) | set(base_w.columns))
        B_stack = pd.DataFrame(0.0, index=px_m.index, columns=stack_cols)
        for t in px_m.index:
            row = base_w.loc[t]
            if row.abs().sum() == 0:
                continue
            sw = apply_smartstack_ladder(row[row != 0].to_dict())
            for k, v in sw.items():
                B_stack.loc[t, k] = v

        # Monthly returns: base uses month-end closes; stack uses chains for
        # ladder legs and month-end closes for passthrough tickers.
        base_rets = px_m.pct_change(fill_method=None)
        stack_rets = chain_rets.copy()
        for c in base_w.columns:
            if c not in stack_rets.columns:
                stack_rets[c] = px_m[c].pct_change(fill_method=None)

        # Signal at month-end t is held over t -> t+1 (no lookahead).
        port_base = (base_w.shift(1) * base_rets).sum(axis=1)
        port_stack = (B_stack.shift(1) * stack_rets.reindex(columns=B_stack.columns)).sum(axis=1)

        # Valid return start: the PRIOR month has a base signal and current
        # gold/MF chain returns exist. This matches B.shift(1) execution.
        valid = _valid_return_mask(base_w, chain_rets)
        first = valid[valid].index[0] if valid.any() else None
        if first is None:
            raise ValueError("No valid start date: insufficient data.")

        B_base = base_w.loc[first:]
        B_stack_full = B_stack
        B_stack = B_stack.loc[first:]
        equity_base = (1.0 + port_base.loc[first:].fillna(0.0)).cumprod()
        equity_stack = (1.0 + port_stack.loc[first:].fillna(0.0)).cumprod()
        # Guard: no NaN inside the valid window (a silent data hole would
        # masquerade as zero return via fillna above).
        if equity_base.isna().any() or equity_stack.isna().any():
            raise ValueError("NaN in equity inside the valid window.")

        # RUNNER ENCODING (full B/X, not synthetic single-column): B is the
        # stacked weight frame and X is 1 + each stacked leg's monthly
        # return, so the runner rebuilds the standalone stacked returns
        # exactly. One leading row at the month-end before `first` carries
        # the real prior-month weights, so B.shift(1) at `first` uses them
        # (prometheus/trinitypub precedent — without it the runner would
        # drop a nonzero first month). X is filled to 1.0 (flat) wherever
        # a leg return is missing; a missing leg contributes 0 either way
        # (skipna in the runner, fillna(0) in the standalone series above),
        # so the fill changes no return and only keeps X fully finite.
        first_pos = px_m.index.get_loc(first)
        if first_pos == 0:
            raise ValueError("No pre-window month for the B/X leading row.")
        prev = px_m.index[first_pos - 1]
        B_r = B_stack_full.loc[prev:].copy()
        X_r = (1.0 + stack_rets.reindex(columns=B_r.columns)).loc[prev:].fillna(1.0)
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.B_base = B_base
        res.B_stack = B_stack
        res.equity_base = equity_base
        res.equity_stack = equity_stack
        res.port_ret = port_stack.loc[first:]
        res.base_port_ret = port_base.loc[first:]
        res.decision_weights = B_stack
        res.equity_curve = equity_stack
        self._last_result = res
        return res


__all__ = ["SmartStack", "SMARTSTACK_MODE_REGISTRY", "MODE_REGISTRY", "apply_smartstack_ladder"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    PUBLISHED = {
        # article cards, ~Oct 18 2026 (Sharpe measured above cash there)
        "smartstack_haa": {"std": (16.4, 1.10, -19.5), "stack": (18.4, 1.05, -22.7)},
        "smartstack_vaag4": {"std": (16.0, 0.92, -20.9), "stack": (18.7, 0.93, -18.8)},
        "smartstack_adm": {"std": (15.7, 0.85, -25.8), "stack": (15.9, 0.82, -28.3)},
        "smartstack_compmom": {"std": (12.4, 0.90, -20.3), "stack": (16.1, 0.86, -36.4)},
    }

    def _stats(eq):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
        r = eq.pct_change(fill_method=None).dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _mode in SMARTSTACK_MODE_REGISTRY:
        _algo = SmartStack.from_registry(_mode)
        _res = _algo.run()
        _cb, _sb, _db = _stats(_res.equity_base)
        _cs, _ss, _ds = _stats(_res.equity_stack)
        _pub = PUBLISHED[_mode]
        _w0 = _res.equity_base.index[0].date()
        _w1 = _res.equity_base.index[-1].date()
        # Runner-contract checks: AlgoResult equity must equal the
        # standalone stack equity, and returns rebuilt from .B/.X (the
        # runner's formula) must match the mode's own port_ret.
        _rebuilt = (_res.B.shift(1) * (_res.X - 1)).sum(axis=1).dropna()
        _own = _res.port_ret
        _common = _rebuilt.index.intersection(_own.index)
        _bx_diff = float((_rebuilt.loc[_common] - _own.loc[_common]).abs().max())
        print(f"\n{_mode}  window {_w0} -> {_w1} (n={len(_res.equity_base)}m)")
        print(
            f"  base (ours) : CAGR={_cb:6.2%} Sharpe={_sb:5.2f} MaxDD={_db:7.2%} "
            f"| published Std: {_pub['std'][0]:5.1f}%/{_pub['std'][1]:.2f}/{_pub['std'][2]:5.1f}%"
        )
        print(
            f"  stack (ours): CAGR={_cs:6.2%} Sharpe={_ss:5.2f} MaxDD={_ds:7.2%} "
            f"| published Stk: {_pub['stack'][0]:5.1f}%/{_pub['stack'][1]:.2f}/{_pub['stack'][2]:5.1f}%"
        )
        print(f"  delta ours (stack-base): dCAGR={_cs - _cb:+.2%} dSharpe={_ss - _sb:+.2f} dMaxDD={_ds - _db:+.2%}")
        _pc, _ps = _pub["stack"][0] - _pub["std"][0], _pub["stack"][1] - _pub["std"][1]
        print(f"  delta publ (stack-std) : dCAGR={_pc:+.1f}pp dSharpe={_ps:+.2f}")
        print(
            f"  B/X check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_res.equity_stack.iloc[-1]:.4f}; "
            f"rebuilt-vs-own max|diff|={_bx_diff:.2e} (must be ~0)"
        )
    print("\nNote: our Sharpe is vs zero; the article's cards measure Sharpe above cash.")
    print("Base strategies are labeled reconstructions (article omits exact universes),")
    print("so compare DELTAS, not absolute levels.")
