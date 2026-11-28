#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lazy portfolios on the standard registry path.

SOURCE
------
Original research (Maulin, Jan 2026). 163 static allocation portfolios
defined in lazy_portfolios.py — equal-weight baskets, classic 60/40 variants,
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
portfolio definition. Each portfolio is measured over its OWN common
valid window — the first date every one of its holdings has data —
never over the module-wide union panel's window: LazyPortfolioAlgo
subsets the handed panel to the portfolio's holdings before any trim
(prepare_panel / run in lp_algo.py). (Panel-window fix, Nov 2026:
before the fix, the runner's union panel was trimmed whole, so every
portfolio's track record started at the union's latest inception —
RSSY, 2024-05-29 — and headline figures described that 2.45-year
window instead of the portfolio's own history; e.g. 60/40 Classic
printed 11.78% CAGR over 2024-05-29 -> 2026-11-13 vs 8.11% over its
own history from 2007-04-10. Figures from pre-fix runs are superseded.
Reconciled Nov 2026 from PRs #181 (this in-algo subset, kept) and #184
(runner-side PANEL_UNIVERSE, NOT carried over: redundant — the in-algo
subset already scopes both the runner prepare_panel path and direct
run() callers, so a runner-side subset would change nothing; see
docs/specs/strategy_lazy.md §7.)
One portfolio (Stocks/Bonds 40/60 Leveraged) uses a
zero-yield CASH leg, synthesized as a constant-1.0 price series by
LazyPortfolioAlgo (lp_algo.py) so the documented 40/40/20 weights are what
the backtest actually runs — matching the pre-consolidation bespoke block.
(D15 fix, Nov 2026: the leg used to be dropped by init_weights and the rest
renormalized to 50/50 TLT/UPRO; the runner's post-run CASH synthesis was too
late to prevent that. Cash is zero-yield by source specification, NOT BIL —
BIL would pay T-bill yield and change the documented allocation.)

DRAWDOWN ANATOMY
----------------
Varies by portfolio; see individual results. Equity-heavy variants tracked
the 2022 drawdown; bond-heavy variants were hit by the rate shock.

WHERE TO FIND RESULTS
---------------------
Full library run CSV, "Lazy: <name>" rows. lazy_portfolios.py holds the
portfolio definitions and descriptions.

MAINTENANCE NOTE FOR AI AGENTS
------------------------------
Identical contract wording in every file: modifying logic / thresholds /
universe / rebalance / data MUST update the matching sections above; stale
docs are worse than no docs; mark "needs review" over wrong.

Consolidation note (2026-10-15): lazy portfolios moved from the bespoke
runner block to the standard MODE_REGISTRY path. LAZY_MODE_REGISTRY is
built from lazy_portfolios.py at import. The "Lazy: <name>" label format is
preserved via LABEL_FORMAT so historical results stay comparable.

EXTENDED MODES — Ivy Portfolio_ext / Ivy Portfolio Variation_ext /
Ivy Variation_ext (Nov 24, 2026, defensive-extension program, pushed
to the honest limit; audit
.../defensive_extension_audit_2026-11-24.md §5):
  SOURCE: same definitions as the canonical Ivy portfolios
  (lazy_portfolios.py, untouched). Labeled proxy modes, NOT replacements:
  the originals (VXUS/BND, 2011-01-28; attempt-37 6.52%/-27.65%,
  6.87%/-27.61%, 6.87%/-27.61%) are unchanged.
  Proxies: VXUS -> VEU at the same weights (20%/15%/15%), BND -> AGG
  at the same weights. VEU incepted 2007-03-08; AGG 2003-09-29 — both
  AGG and BND track the Bloomberg US Aggregate Bond index, and
  same-phase AGG vs BND is identical to 0.01pp (verified Nov 24, 2026).
  VEU binds, so all three start 2007-03-08 and return to the GFC set.
  Steps: VEU alone -> 2007-04-10 (BND binds); +AGG -> 2007-03-08 (VEU
  binds — the honest limit with ETF proxies; VEU->VGTSX would go
  further but VGTSX is a mutual fund, not an ETF, and is not taken).
  Fidelity: overlap corr VEU/VXUS 0.9957; CAGR VEU 6.15% vs VXUS 6.02%
  (+0.13pp/yr). VEU lacks VXUS's small-cap (~6-10% of VXUS) — small at
  total-return level. Swapping VXUS -> VEU changes the published
  holdings definition of three named portfolios; note Faber's ORIGINAL
  Ivy used VEU, so the swap arguably restores the original. BND -> AGG
  changes only the bond provider (Vanguard -> iShares) at the same index.
  PROMINENT: the MaxDD jump vs the 2011 originals (-27% -> -45/-46%)
  is the GFC entering the window, NOT proxy error; the further
  deepening vs the BND versions (-45.14% -> -46.21% Ivy, -44.75% ->
  -45.83% Variations) is a REBALANCE-PHASE shift from the earlier
  start (annual rebalances land ~23 trading days earlier), NOT
  AGG-vs-BND error (same-phase AGG vs BND identical to 0.01pp).
  Validation (runner path, prepare_panel -> algo.run, re-verified
  Nov 24, 2026): Ivy Portfolio_ext 6.17%/0.43/-46.21%;
  Ivy Portfolio Variation_ext and Ivy Variation_ext 6.44%/0.45/-45.83%,
  all 2007-03-08 -> 2026-11-23.
  WHERE TO FIND RESULTS: paper map rows (portfolio:Ivy Portfolio_ext,
  portfolio:Ivy Portfolio Variation_ext, portfolio:Ivy Variation_ext);
  full library run CSV.

EXTENDED MODES — Batch B (Nov 25, 2026, low-drawdown extension program;
audit .../lowdd_ext_audit_2026-11-25.md §3):
  Six fund-stitch modes + three GC=F All Weather modes, all as labeled
  overlays in this file's registry (lazy_portfolios.py untouched):
  - US 60/40 (PortfolioDB)_ext — SPY -> VFINX (same index, +0.00pp/yr),
    IEF -> VFITX (ER gap -0.30pp/yr). Start 1991-10-28 [VFITX binds].
    8.72%/0.86/-29.36% (1991-10-28 -> 2026-11-23). Overlap vs original
    (2002-07-30 -> 2026-11-23): 8.34% vs 8.48% (-0.14pp CAGR); MaxDD
    -29.36% vs -26.96% (-2.40pp deeper, same GFC trough Mar 9, 2009;
    annual-rebalance phase shift from the earlier start + measured
    leg costs, disclosed not hidden).
  - 60/40 Variation_ext — VTI -> VFINX (DIFFERENT-index labeled proxy:
    CRSP Total Market vs S&P 500, -0.31pp/yr, TE 2.4%/yr), BND -> VBMFX
    (same index, -0.07pp/yr). Start 1986-12-11 [VBMFX binds].
    8.71%/0.89/-29.52%. Overlap: +0.09pp CAGR, MaxDD -0.39pp.
  - 50/50 Balanced_ext — same swaps as 60/40 Variation_ext. Start
    1986-12-11 [VBMFX binds]. 8.41%/0.93/-26.45%. Overlap: +0.08pp
    CAGR, MaxDD -0.45pp.
  - Larry Portfolio Variation_ext — VTI -> VFINX (proxy, see above),
    IEF -> VFITX. Start 1991-10-28 [VFITX binds]. 7.13%/1.13/-16.80%.
    Overlap: -0.27pp CAGR; MaxDD +3.45pp SHALLower (same Oct 2022
    trough; annual-rebalance phase shift).
  - Stocks/Bonds 40/60_ext — VTI -> VFINX (proxy), BND -> VBMFX. Start
    1986-12-11 [VBMFX binds]. 7.72%/1.05/-22.17%. Overlap: -0.04pp
    CAGR, MaxDD -0.22pp.
  - Larry Portfolio_ext — VTI -> VFINX (proxy), IEF -> VFITX. Start
    1991-10-28 [VFITX binds]. 6.78%/1.19/-16.18%. Overlap: -0.28pp
    CAGR; MaxDD +3.81pp SHALLower (same Oct 2022 trough; phase shift).
  - All Weather_ext_gcf / Ray Dalio All Weather_ext_gcf / All Weather
    Variation_ext_gcf — VTI -> VFINX (proxy), TLT -> VUSTX (same index,
    +0.06pp/yr), IEF -> VFITX, DBC -> PCRIX (DIFFERENT-index labeled
    proxy, -0.53pp/yr, TE 10.3%/yr), gold = GC=F chain-linked splice
    into GLD (GC=F returns before 2004-11-18, GLD prices after; spliced
    series is bit-identical to GLD from the seam on, verified max|diff|
    0.0). Start 2002-07-01 [PCRIX binds]. 7.06%/0.97/-22.85%,
    6.93%/0.94/-22.71%, 7.42%/0.99/-22.25% (all -> 2026-11-23).
    Overlap vs originals (2006-02-06 -> 2026-11-23): -0.12pp, -0.08pp,
    -0.13pp CAGR; MaxDD +1.12pp, +1.53pp, +1.06pp shallower (same
    Oct 20, 2022 trough).
  Bar (T1 precedent, 0.3pp overlap CAGR): all nine PASS. All overlap
  MaxDD gaps are disclosed above; none is hidden in the headline.
  Throttle: lazy portfolios default to 1.0 (no throttle) — no map
  addition needed. WHERE TO FIND RESULTS: paper map rows
  (portfolio:<name>_ext for each of the nine); full library run CSV.

EXTENDED MODES — LBMA (Nov 25, 2026, low-drawdown extension program;
the 11 gold-bound modes held from batch B, 10 built here — the 11th,
an All Weather variant, is already covered by the _ext_gcf trio):
  Ten labeled overlays in this file's registry (lazy_portfolios.py
  untouched), all annual rebalance (rebalance_period 252), same
  weights as the base. Gold leg = LBMA daily-fix chain-linked splice
  into GLD via taa_common.ext_splice.splice_gold_lbma_to_gld: LBMA
  returns before the seam 2004-11-18 (GLD's first valid date), GLD's
  own prices after; bit-identical to GLD from the seam on (verified
  max|diff| 0.0; pre-seam returns match LBMA to 2.2e-16). Source:
  data/gold_lbma_daily.csv, daily LBMA fixes 1968-04-01 -> 2026-11-24
  (GoldPrice.com, CC BY 4.0), supplied by Maulin.
  - Golden Ratio_ext_lbma — VTI 50 / TLT 30 / GLD 20. VTI -> VFINX
    (proxy), TLT -> VUSTX. Start 1986-05-19 [VUSTX binds].
  - Desert Portfolio_ext_lbma — VTI 40 / TLT 30 / GLD 30. VTI ->
    VFINX (proxy), TLT -> VUSTX. Start 1986-05-19 [VUSTX binds].
  - Golden Ratio Variation_ext_lbma — VTI 45 / TLT 35 / GLD 20.
    VTI -> VFINX (proxy), TLT -> VUSTX. Start 1986-05-19 [VUSTX binds].
  - Desert Portfolio Variation_ext_lbma — VTI 35 / TLT 35 / GLD 30.
    VTI -> VFINX (proxy), TLT -> VUSTX. Start 1986-05-19 [VUSTX binds].
  - Desert Variation_ext_lbma — VTI 35 / TLT 35 / GLD 30. VTI ->
    VFINX (proxy), TLT -> VUSTX. Start 1986-05-19 [VUSTX binds].
  - Permanent Variation_ext_lbma — VTI 30 / TLT 25 / SHY 20 / GLD 25.
    VTI -> VFINX (proxy), TLT -> VUSTX, SHY -> VFISX. Start
    1991-10-28 [VFISX binds].
  - Permanent Portfolio Variation_ext_lbma — VTI 30 / TLT 20 / SHY 25
    / GLD 25. VTI -> VFINX (proxy), TLT -> VUSTX, SHY -> VFISX.
    Start 1991-10-28 [VFISX binds].
  - Permanent Portfolio_ext_lbma — VTI 25 / TLT 25 / SHY 25 / GLD 25.
    VTI -> VFINX (proxy), TLT -> VUSTX, SHY -> VFISX. Start
    1991-10-28 [VFISX binds].
  - Permanent Portfolio ETF_ext_lbma — same 25/25/25/25. VTI -> VFINX
    (proxy), TLT -> VUSTX, SHY -> VFISX. Start 1991-10-28
    [VFISX binds].
  - Harry Browne Permanent_ext_lbma — same 25/25/25/25. VTI -> VFINX
    (proxy), TLT -> VUSTX, SHY -> VFISX. Start 1991-10-28
    [VFISX binds].
  Measured overlap costs (data/taa_prices.csv total-return legs, audit
  2026-11-25 §3.2): VTI -> VFINX is a DIFFERENT-index LABELED PROXY
  (CRSP Total Market vs S&P 500; -0.31pp/yr, TE 2.4%/yr) — never called
  a splice. TLT -> VUSTX same index +0.06pp/yr. SHY -> VFISX same
  exposure, different fund, +0.18pp/yr. LBMA gold pre-seam leg is gross
  spot: +0.41pp/yr vs GLD on the overlap = exactly GLD's 0.40%
  expense ratio (the post-seam leg is net of the fee). Monthly-return
  corr LBMA vs GLD 0.979; daily corr 0.67 — LBMA-fix timing vs the US
  close, which washes out at monthly frequency (what the annual-
  rebalance lazy modes are driven by); disclose both.
  Bar (pre-registered): overlap-window (the original's window) CAGR
  within 0.3pp of the original's runner figure.
  TRIAL (runner FILE_FILTER trial, run 3, Nov 25, 2026; 197 ran, 0
  omitted, 0 failures; total-return legs, daily basis; MaxDD-m in
  parens; overlap = _ext vs original on the original's window
  2004-11-18 -> 2026-11-23; all 10 originals bit-identical to
  attempt-39): Golden Ratio_ext_lbma 8.95%/0.926/-24.46% (-22.70%)
  (1986-05-19 -> 2026-11-23); overlap 8.91% vs 9.03% (-0.11pp) PASS.
  Desert Portfolio_ext_lbma 8.49%/0.936/-22.64% (-21.35%); overlap
  8.85% vs 8.97% (-0.12pp) PASS. Golden Ratio Variation_ext_lbma
  8.70%/0.957/-24.27% (-22.93%); overlap 8.55% vs 8.65% (-0.10pp)
  PASS. Desert Portfolio Variation_ext_lbma 8.22%/0.949/-23.18%
  (-21.57%); overlap 8.47% vs 8.57% (-0.10pp) PASS. Desert
  Variation_ext_lbma 8.22%/0.949/-23.18% (-21.57%); overlap 8.47%
  vs 8.57% (-0.10pp) PASS. Permanent Variation_ext_lbma 7.58%/1.048/
  -19.32% (-17.98%); overlap 7.54% vs 7.53% (+0.01pp) PASS.
  Permanent Portfolio Variation_ext_lbma 7.46%/1.056/-17.96%
  (-16.84%); overlap 7.47% vs 7.46% (+0.01pp) PASS. Permanent
  Portfolio_ext_lbma 7.17%/1.061/-18.53% (-17.05%); overlap 7.06%
  vs 7.05% (+0.01pp) PASS. Permanent Portfolio ETF_ext_lbma
  7.17%/1.061/-18.53% (-17.05%); overlap 7.06% vs 7.05% (+0.01pp)
  PASS. Harry Browne Permanent_ext_lbma 7.17%/1.061/-18.53%
  (-17.05%); overlap 7.06% vs 7.05% (+0.01pp) PASS. Overlap MaxDD
  gaps (disclosed, phase shift not proxy error): same Oct 20, 2022
  trough except Golden Ratio_ext_lbma, whose overlap MaxDD trough is
  the GFC (Nov 20, 2008) while the original's is 2022.
  WHERE TO FIND RESULTS: paper map rows (portfolio:<name>_ext_lbma
  for each of the ten); full library run CSV.
"""

import numpy as np
import pandas as pd

from lazy_portfolios import portfolios as _portfolios
from lp_algo import LazyPortfolioAlgo
from taa_common.ext_splice import splice_gold_lbma_to_gld

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Union of tickers used by the 158 lazy portfolios (lazy_portfolios.py); all verified present in data/taa_prices.csv. 'CASH' legs excluded (synthesized as 1.0 by LazyPortfolioAlgo, not a price ticker).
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
        "GC=F",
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
        "PCRIX",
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
        "VBMFX",
        "VBR",
        "VEA",
        "VEU",
        "VFINX",
        "VFISX",
        "VFITX",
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
        "VUSTX",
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


def _splice_gold_gcf_to_gld(panel: pd.DataFrame) -> pd.DataFrame:
    """Chain-link GC=F gold-futures returns into the GLD column (returns space).

    Seam = GLD's first valid date, 2004-11-18 (audit §3.1 rule 2 +
    strategy_smartstack.py ``_splice_returns`` precedent). From the seam
    onward the column IS GLD's own prices (bit-identical to the original
    on the overlap); before the seam it is GLD's seam close walked
    backward with GC=F daily returns, so there is no jump at the seam.
    GC=F first valid 2000-08-30 (in-panel); the spliced column is NaN
    before that. Occasional missing GC=F prints are forward-filled
    (last settlement carried) before chaining. The ``GC=F`` column is
    dropped — the mode holds the spliced GLD leg, not the future itself.
    """
    if "GC=F" not in panel.columns or "GLD" not in panel.columns:
        raise ValueError("GC=F->GLD splice needs both 'GC=F' and 'GLD' columns in the panel")
    panel = panel.copy()
    gld = panel["GLD"]
    gcf = panel["GC=F"].ffill()
    seam = gld.first_valid_index()
    if seam is None:
        raise ValueError("GLD has no valid prices in the panel")
    gcf0 = gcf.first_valid_index()
    if gcf0 is None:
        raise ValueError("GC=F has no valid prices in the panel")
    i_seam = panel.index.get_loc(seam)
    i_gcf0 = panel.index.get_loc(gcf0)
    out = gld.copy()
    # Backward chain: out[i] = GLD[seam] * factor[i] / factor[seam], where
    # factor is the cumprod of (1 + GC=F daily return); NaN returns
    # (first print only, after the ffill) count as 0.
    factor = (1.0 + gcf.pct_change(fill_method=None).fillna(0.0)).cumprod()
    out.iloc[i_gcf0:i_seam] = gld.iloc[i_seam] * factor.iloc[i_gcf0:i_seam] / factor.iloc[i_seam]
    out.iloc[:i_gcf0] = np.nan
    panel["GLD"] = out
    return panel.drop(columns=["GC=F"])


# ──────────────────────────────────────────────────────────────────────────────
# Registry: one entry per lazy portfolio.
# Built from portfolios.py so the definitions stay in one place.
# ──────────────────────────────────────────────────────────────────────────────
LAZY_MODE_REGISTRY = {}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "LazyPortfolio": [
        "MATANA",
        "FANG Plus",
        "Nasdaq-100",
        "Tech Stocks Dividend",
        "S&P 500",
        "Total Stock Market",
        "Warren Buffett's 90/10",
        "Stocks/Bonds 80/20",
        "Stocks/Bonds 40/60 Leveraged",
        "Second Grader Starter",
        "Simple Path to Wealth",
        "Dividend-Paying Stocks",
        "Bogleheads Four-fund",
        "Ray Dalio All Weather 2x Leveraged",
        "Ginger Ale Portfolio",
        "Ray Dalio All Weather",
        "Stocks/Bonds 60/40",
        "PortfoliosLab Trends",
        "Bogleheads Three-fund",
        "FAANG",
        "FANG",
        "Crypto",
        "Golden Butterfly",
        "Dividend Income",
        "Bill Bernstein No Brainer",
        "Stocks/Bonds 40/60",
        "Stocks/Bonds 20/80",
        "Rick Ferri Core Four",
        "Paul Merriman Ultimate",
        "7Twelve",
        "FAAMG",
        "Gyroscopic Investing Desert",
        "David Swensen Lazy Portfolio",
        "Cloud Computing Stocks",
        "Growth Portfolio",
        "David Swensen Yale Endowment",
        "Gone Fishin' Portfolio",
        "Scott Burns Couch Portfolio",
        "Conservative Portfolio",
        "Income Portfolio",
        "Bill Schultheis Coffee House Portfolio",
        "Moderate Portfolio",
        "Bill Bernstein Coward's Portfolio",
        "Larry Swedroe Simple Portfolio",
        "Scott Burns Margaritaville Portfolio",
        "FundAdvice Ultimate Buy & Hold Portfolio",
        "Alpha Architect Robust Portfolio",
        "Aronson Family Taxable Portfolio",
        "Pinwheel Portfolio",
        "Richer Retirement Portfolio",
        "Mebane Faber Ivy Portfolio",
        "Larry Swedroe Minimize FatTails Portfolio",
        "Roger Gibson Five Asset Portfolio",
        "Tim Maurer Simple Money Portfolio",
        "Roger Gibson Talmud Portfolio",
        "Frank Armstrong's Ideal Index Portfolio",
        "Bob Clyatt Sandwich Portfolio",
        "Pinwheel",
        "All Weather",
        "Permanent Portfolio",
        "Golden Ratio",
        "Desert Portfolio",
        "Larry Portfolio",
        "Robust",
        "Ivy Portfolio",
        "Coffeehouse",
        "Core Four",
        "Ultimate Buy & Hold",
        "Global Market Portfolio",
        "60/40 Classic",
        "50/50 Balanced",
        "80/20 Aggressive",
        "Two Fund Portfolio",
        "Three Fund Portfolio",
        "Four Fund Portfolio",
        "Five Fund Portfolio",
        "One Fund Portfolio",
        "60/40 Global",
        "Small-Cap Value Tilt",
        "Factor Tilt Portfolio",
        "Permanent Portfolio ETF",
        "Pinwheel ETF",
        "100% Stocks",
        "100% Bonds",
        "Two Fund",
        "Harry Browne Permanent",
        "Permanent Portfolio Variation",
        "All Seasons",
        "Desert Portfolio Variation",
        "Golden Butterfly Variation",
        "Pinwheel Variation",
        "All Weather Variation",
        "Coffeehouse Variation",
        "Core Four Variation",
        "Ivy Portfolio Variation",
        "Robust Variation",
        "Larry Portfolio Variation",
        "60/40 Variation",
        "70/30 Variation",
        "90/10 Variation",
        "Global Market Variation",
        "Three Fund Variation",
        "Four Fund Variation",
        "Small-Cap Value Tilt Variation",
        "Factor Tilt Variation",
        "Permanent Variation",
        "All Seasons Variation",
        "Desert Variation",
        "Golden Ratio Variation",
        "Ultimate Buy & Hold Variation",
        "7Twelve Variation",
        "Five Fund Variation",
        "Ivy Variation",
        "Global Market Variation 55/45",
        "Global Market 50/50",
        "Three Fund 50/30/20",
        "Four Fund 45/25/20/10",
        "United States 60/40 Portfolio (PortfolioDB)",
        "Paul Merriman 4-Fund Portfolio (US)",
        "Bogleheads Four Fund Portfolio (PortfolioDB)",
        "Bogleheads Three Fund Portfolio (PortfolioDB)",
        "David Swensen Lazy Portfolio (PortfolioDB)",
        "Rick Ferri Core Four (PortfolioDB)",
        "JL Collins Wealth Preservation Portfolio",
        "Andrew Tobias Portfolio",
        "Bill Bernstein No Brainer (PortfolioDB)",
        "Bill Bernstein Coward's Portfolio (PortfolioDB)",
        "Frank Armstrong Ideal Index Portfolio (PortfolioDB)",
        "Gone Fishin' Portfolio (PortfolioDB)",
        "AAII Aggressive Investor Model",
        "AAII Moderate Investor Model",
        "AAII Conservative Investor Model",
        "Neapolitan Portfolio",
        "Factor Tank Portfolio",
        "Ben Felix Model Portfolio (US)",
        "Return Stacked Quartet",
        "SWAN + Gold",
        "Vigorous Value Portfolio",
        "Rob Arnott Portfolio",
        "RAFI Conservative Portfolio",
        "RAFI Moderate Portfolio",
        "RAFI Aggressive Portfolio",
        "All Asset No Authority Portfolio",
        "Bogleheads 2-Fund Portfolio",
        "John's High Dividend Pie",
        "Sample Retirement Portfolio",
        "The 1 Portfolio Better Than Yours (Racela/WCI)",
        "Tom's Tail Risk Portfolio (OptimizedPortfolio)",
        "Emergency Fund Replacement (OptimizedPortfolio)",
        "PSLDX Replication (OptimizedPortfolio)",
        "Return Stacked Quad Core (OptimizedPortfolio)",
        "M1 Improved Ultra Aggressive Pie (OptimizedPortfolio)",
        "M1 Improved Aggressive Pie (OptimizedPortfolio)",
        "M1 Improved Moderately Aggressive Pie (OptimizedPortfolio)",
        "M1 Improved Moderate Pie (OptimizedPortfolio)",
        "M1 Improved Moderately Conservative Pie (OptimizedPortfolio)",
        "M1 Improved Conservative Pie (OptimizedPortfolio)",
        "M1 Improved Ultra Conservative Pie (OptimizedPortfolio)",
        "WCI New Asset Allocation 2026 (White Coat Investor)",
        "Weird Portfolio (Value Stock Geek)",
        "Weird Portfolio Five-Fund Variation (Value Stock Geek)",
        "DGRO/SCHD/VYMI Dividend Pie",
        "Cullen Roche GFAP (Global Financial Asset Portfolio)",
    ],
}
for _name, _cfg in _portfolios.items():
    LAZY_MODE_REGISTRY[_name] = {
        "weights": dict(_cfg["weights"]),
        "rebalance_period": _cfg.get("default_rebalance", 63),
        "tickers": list(_cfg["tickers"]),
        "description": _cfg.get("description", ""),
    }
del _name, _cfg

# Extended-window VEU/AGG-proxy Ivy modes (Nov 24, 2026, defensive-extension
# program, pushed to the honest limit; audit
# .../defensive_extension_audit_2026-11-24.md §5).
# VXUS (incepted 2011-01-28, held 20%/15%/15% in the three Ivy definitions)
# is replaced by VEU (2007-03-08); BND (2007-04-10) is replaced by AGG
# (2003-09-29) — both track the Bloomberg US Aggregate Bond index, and
# same-phase AGG vs BND is identical to 0.01pp (verified Nov 24, 2026:
# 6.1353% vs 6.1355% CAGR, -45.15% vs -45.14% MaxDD on the 2007-04-10
# window), so the bond proxy is honest. VEU then binds: all three start
# 2007-03-08 and return to the GFC set. Steps: VEU alone -> 2007-04-10
# (BND binds); +AGG -> 2007-03-08 (VEU binds — the honest limit with
# ETF proxies; VEU->VGTSX would go further but VGTSX is a mutual fund,
# not an ETF, and is not taken). The canonical definitions in
# lazy_portfolios.py are UNTOUCHED — these are labeled proxy modes in
# this file's registry overlay only.
#   - MaxDD deepening vs the BND versions (-45.14% -> -46.21% Ivy,
#     -44.75% -> -45.83% Variations) is a REBALANCE-PHASE shift from
#     the earlier start (annual rebalances land ~23 trading days
#     earlier), NOT proxy error — same-phase AGG vs BND is identical
#     (see above). The GFC entering the window is what deepens MaxDD
#     vs the 2011 originals (-27% -> -45%); that part is a window
#     effect, not proxy error either (overlap corr VEU/VXUS 0.9957,
#     +0.13pp/yr).
#   - VEU lacks VXUS's small-cap (~6-10% of VXUS) — small at total-return
#     level.
#   - Swapping VXUS -> VEU changes the published holdings definition;
#     note Faber's ORIGINAL Ivy used VEU, so the swap arguably restores
#     the original — still labeled a proxy here, originals unchanged.
#   - BND -> AGG changes the bond holding's provider (Vanguard -> iShares)
#     at the same index and weights; labeled, originals unchanged.
_LAZY_EXT_BASES = {
    "Ivy Portfolio_ext": "Ivy Portfolio",
    "Ivy Portfolio Variation_ext": "Ivy Portfolio Variation",
    "Ivy Variation_ext": "Ivy Variation",
}
_LAZY_EXT_PROXY = {"VXUS": "VEU", "BND": "AGG"}
for _ext_name, _base_name in _LAZY_EXT_BASES.items():
    _base = LAZY_MODE_REGISTRY[_base_name]
    LAZY_MODE_REGISTRY[_ext_name] = {
        "weights": {_LAZY_EXT_PROXY.get(_t, _t): _w for _t, _w in _base["weights"].items()},
        "rebalance_period": _base["rebalance_period"],
        "tickers": [_LAZY_EXT_PROXY.get(_t, _t) for _t in _base["tickers"]],
        "description": (
            _base["description"] + " EXTENDED-WINDOW PROXY (Nov 24, 2026): VXUS replaced by VEU "
            "and BND by AGG (same weights); window starts 2007-03-08 (VEU "
            "binds). Labeled proxy mode — the canonical definition is unchanged."
        ),
    }
MODES["LazyPortfolio"] += list(_LAZY_EXT_BASES)
del _ext_name, _base_name, _base, _LAZY_EXT_BASES, _LAZY_EXT_PROXY

# Extended-window fund-stitch / GC=F modes (Nov 25, 2026, low-drawdown
# extension program, batch B; audit
# .../lowdd_ext_audit_2026-11-25.md §3, implementation plan
# .../lowdd_ext_implementation_plan_2026-11-25.md).
# Same-index mutual-fund splices (audit §3.1 rules 1-3): SPY -> VFINX
# (both S&P 500, +0.00pp/yr overlap CAGR), IEF -> VFITX (7-10y Treasury,
# ER gap -0.30pp/yr), TLT -> VUSTX (long Treasury, +0.06pp/yr),
# BND -> VBMFX (Bloomberg US Aggregate, -0.07pp/yr on the 2007-04-10
# overlap). Seam = the ETF's first valid date in each case; returns
# chain-linked, no jump. VTI -> VFINX is a DIFFERENT-index LABELED PROXY
# (VTI tracks the CRSP US Total Market, VFINX the S&P 500; overlap
# 2001-06-15 -> 2026-11-23: corr 0.992, CAGR diff -0.31pp/yr, TE
# 2.4%/yr) — never called a splice. DBC -> PCRIX is a DIFFERENT-index
# LABELED PROXY (commodity baskets: DBC tracks DBIQ Optimum Yield,
# PCRIX tracks the Bloomberg Commodity index; overlap CAGR diff
# -0.53pp/yr, TE 10.3%/yr) — never called a splice. Gold in the All
# Weather trio is the GC=F chain-linked splice (see
# _splice_gold_gcf_to_gld): GC=F returns before GLD's first valid date
# 2004-11-18, GLD's own prices after — the modes are named _ext_gcf and
# reproduce the originals to the digit on the overlap except for the
# PCRIX commodity leg (and the VTI -> VFINX proxy leg where it applies).
# Overlap costs measured from data/taa_prices.csv (total-return legs).
# The canonical definitions in lazy_portfolios.py are UNTOUCHED — these
# are labeled modes in this file's registry overlay only. New starts
# (binder in brackets): US 60/40 (PortfolioDB)_ext 1991-10-28 [VFITX];
# 60/40 Variation_ext, 50/50 Balanced_ext, Stocks/Bonds 40/60_ext
# 1986-12-11 [VBMFX]; Larry Portfolio Variation_ext, Larry Portfolio_ext
# 1991-10-28 [VFITX]; All Weather_ext_gcf, Ray Dalio All Weather_ext_gcf,
# All Weather Variation_ext_gcf 2002-07-01 [PCRIX].
_LAZY_EXT_B = {
    "United States 60/40 Portfolio (PortfolioDB)_ext": (
        "United States 60/40 Portfolio (PortfolioDB)",
        {"SPY": "VFINX", "IEF": "VFITX"},
        False,
    ),
    "60/40 Variation_ext": (
        "60/40 Variation",
        {"VTI": "VFINX", "BND": "VBMFX"},
        False,
    ),
    "50/50 Balanced_ext": (
        "50/50 Balanced",
        {"VTI": "VFINX", "BND": "VBMFX"},
        False,
    ),
    "Larry Portfolio Variation_ext": (
        "Larry Portfolio Variation",
        {"VTI": "VFINX", "IEF": "VFITX"},
        False,
    ),
    "Stocks/Bonds 40/60_ext": (
        "Stocks/Bonds 40/60",
        {"VTI": "VFINX", "BND": "VBMFX"},
        False,
    ),
    "Larry Portfolio_ext": (
        "Larry Portfolio",
        {"VTI": "VFINX", "IEF": "VFITX"},
        False,
    ),
    "All Weather_ext_gcf": (
        "All Weather",
        {"VTI": "VFINX", "TLT": "VUSTX", "IEF": "VFITX", "DBC": "PCRIX"},
        True,
    ),
    "Ray Dalio All Weather_ext_gcf": (
        "Ray Dalio All Weather",
        {"VTI": "VFINX", "TLT": "VUSTX", "IEF": "VFITX", "DBC": "PCRIX"},
        True,
    ),
    "All Weather Variation_ext_gcf": (
        "All Weather Variation",
        {"VTI": "VFINX", "TLT": "VUSTX", "IEF": "VFITX", "DBC": "PCRIX"},
        True,
    ),
}
for _ext_name, (_base_name, _proxy, _gcf) in _LAZY_EXT_B.items():
    _base = LAZY_MODE_REGISTRY[_base_name]
    _note = (
        " EXTENDED-WINDOW _ext (Nov 25, 2026, lowdd batch B): "
        + ", ".join(f"{_o} replaced by {_n}" for _o, _n in _proxy.items())
        + " at the same weights"
        + (
            "; gold leg is a GC=F chain-linked splice into GLD (GC=F returns before 2004-11-18, GLD prices after)"
            if _gcf
            else ""
        )
        + ". Labeled _ext mode — the canonical definition is unchanged."
    )
    LAZY_MODE_REGISTRY[_ext_name] = {
        "weights": {_proxy.get(_t, _t): _w for _t, _w in _base["weights"].items()},
        "rebalance_period": _base["rebalance_period"],
        "tickers": [_proxy.get(_t, _t) for _t in _base["tickers"]],
        "description": _base["description"] + _note,
    }
MODES["LazyPortfolio"] += list(_LAZY_EXT_B)
del _ext_name, _base_name, _proxy, _gcf, _base, _note, _LAZY_EXT_B

# Extended-window LBMA-gold modes (Nov 25, 2026, low-drawdown extension
# program; the gold-bound modes held from batch B — the LBMA leg now
# exists as data/gold_lbma_daily.csv + taa_common.ext_splice).
# Same (base, proxy-dict, lbma-flag) shape as _LAZY_EXT_B; the flag
# means the gold leg is the LBMA daily-fix chain-linked splice into
# GLD (splice_gold_lbma_to_gld, seam 2004-11-18), NOT the GC=F splice
# of the _ext_gcf trio. VTI -> VFINX is a DIFFERENT-index LABELED
# PROXY (CRSP Total Market vs S&P 500; -0.31pp/yr, TE 2.4%/yr) — never
# called a splice. TLT -> VUSTX is the same index (+0.06pp/yr).
# SHY -> VFISX is the same exposure, different fund (+0.18pp/yr).
# The pre-seam LBMA leg is gross spot (+0.41pp/yr vs GLD = the GLD
# fee). Measured overlap costs: audit 2026-11-25 §3.2. The canonical
# definitions in lazy_portfolios.py are UNTOUCHED — these are labeled
# modes in this file's registry overlay only. New starts (binder in
# brackets): Golden/Desert family 1986-05-19 [VUSTX]; Permanent
# family 1991-10-28 [VFISX].
_LAZY_EXT_LBMA = {
    "Golden Ratio_ext_lbma": (
        "Golden Ratio",
        {"VTI": "VFINX", "TLT": "VUSTX"},
        True,
    ),
    "Desert Portfolio_ext_lbma": (
        "Desert Portfolio",
        {"VTI": "VFINX", "TLT": "VUSTX"},
        True,
    ),
    "Golden Ratio Variation_ext_lbma": (
        "Golden Ratio Variation",
        {"VTI": "VFINX", "TLT": "VUSTX"},
        True,
    ),
    "Desert Portfolio Variation_ext_lbma": (
        "Desert Portfolio Variation",
        {"VTI": "VFINX", "TLT": "VUSTX"},
        True,
    ),
    "Desert Variation_ext_lbma": (
        "Desert Variation",
        {"VTI": "VFINX", "TLT": "VUSTX"},
        True,
    ),
    "Permanent Variation_ext_lbma": (
        "Permanent Variation",
        {"VTI": "VFINX", "TLT": "VUSTX", "SHY": "VFISX"},
        True,
    ),
    "Permanent Portfolio Variation_ext_lbma": (
        "Permanent Portfolio Variation",
        {"VTI": "VFINX", "TLT": "VUSTX", "SHY": "VFISX"},
        True,
    ),
    "Permanent Portfolio_ext_lbma": (
        "Permanent Portfolio",
        {"VTI": "VFINX", "TLT": "VUSTX", "SHY": "VFISX"},
        True,
    ),
    "Permanent Portfolio ETF_ext_lbma": (
        "Permanent Portfolio ETF",
        {"VTI": "VFINX", "TLT": "VUSTX", "SHY": "VFISX"},
        True,
    ),
    "Harry Browne Permanent_ext_lbma": (
        "Harry Browne Permanent",
        {"VTI": "VFINX", "TLT": "VUSTX", "SHY": "VFISX"},
        True,
    ),
}
for _ext_name, (_base_name, _proxy, _lbma) in _LAZY_EXT_LBMA.items():
    _base = LAZY_MODE_REGISTRY[_base_name]
    _note = (
        " EXTENDED-WINDOW _ext_lbma (Nov 25, 2026, lowdd LBMA): "
        + ", ".join(f"{_o} replaced by {_n}" for _o, _n in _proxy.items())
        + " at the same weights"
        + (
            "; gold leg is an LBMA daily-fix chain-linked splice into GLD "
            "(LBMA returns before 2004-11-18, GLD prices after; pre-seam "
            "leg is gross spot, +0.41pp/yr vs GLD = the GLD fee)"
            if _lbma
            else ""
        )
        + ". Labeled _ext_lbma mode — the canonical definition is unchanged."
    )
    LAZY_MODE_REGISTRY[_ext_name] = {
        "weights": {_proxy.get(_t, _t): _w for _t, _w in _base["weights"].items()},
        "rebalance_period": _base["rebalance_period"],
        "tickers": [_proxy.get(_t, _t) for _t in _base["tickers"]],
        "description": _base["description"] + _note,
    }
MODES["LazyPortfolio"] += list(_LAZY_EXT_LBMA)
del _ext_name, _base_name, _proxy, _lbma, _base, _note, _LAZY_EXT_LBMA


class LazyPortfolio(LazyPortfolioAlgo):
    """Lazy static-allocation portfolio on the registry path."""

    # Preserve the historical "Lazy: <name>" label format.
    LABEL_FORMAT = "Lazy: {mode}"

    @classmethod
    def from_registry(cls, mode, **kwargs):
        cfg = LAZY_MODE_REGISTRY[mode]
        obj = cls(cfg["weights"], cfg["rebalance_period"])
        obj._lazy_mode = mode
        return obj

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # _ext_gcf modes hold the GC=F chain-linked GLD leg: splice before
        # the base class subsets to the portfolio's holdings (which would
        # drop the GC=F input column first).
        if getattr(self, "_lazy_mode", "").endswith("_ext_gcf"):
            panel = _splice_gold_gcf_to_gld(panel)
        # _ext_lbma modes hold the LBMA chain-linked GLD leg: same
        # position, same reason (the splice needs the raw GLD column,
        # which the base-class subset keeps — GLD is a holding — but the
        # splice must run before the common-valid trim, or the pre-seam
        # leg would be trimmed away at GLD's 2004 inception).
        if getattr(self, "_lazy_mode", "").endswith("_ext_lbma"):
            panel = splice_gold_lbma_to_gld(panel)
        return super().prepare_panel(panel)

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct callers bypass prepare_panel: splice here when the raw
        # GC=F column is still present. On the runner path prepare_panel
        # already spliced and GC=F is gone, so this is a no-op there.
        if getattr(self, "_lazy_mode", "").endswith("_ext_gcf") and "GC=F" in S.columns:
            S = _splice_gold_gcf_to_gld(S)
        # Direct callers bypass prepare_panel: splice here when the panel
        # still carries RAW GLD (first valid 2004-11-18, GLD's inception).
        # On the runner path prepare_panel already spliced, so GLD is
        # valid from the 1980 panel start and this is a no-op there.
        if getattr(self, "_lazy_mode", "").endswith("_ext_lbma") and "GLD" in S.columns:
            _gld_first = S["GLD"].first_valid_index()
            if _gld_first is not None and _gld_first >= pd.Timestamp("2004-11-18"):
                S = splice_gold_lbma_to_gld(S)
        return super().run(S, n_jobs=n_jobs, log_progress=log_progress)

    def required_tickers(self):
        """Tickers needed for this portfolio (feeds runner discovery)."""
        return list(self.target_weights.index)
