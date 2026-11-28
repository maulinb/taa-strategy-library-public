#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Community post (the buildable spec): QuantSeeker, "Can Bond
    Volatility Improve a 60/40 Portfolio?", 2026-10-04 (free, full text
    read and verified 2026-10-22).
    URL: https://www.quantseeker.com/p/can-bond-volatility-improve-a-6040
    Literature copy: docs/literature/web/quantseeker-vxtlt-overlay/
    (source.md + page-text.md).
  - Underlying paper: Siddartha Kodithyala & Riccardo Rebonato (2026),
    "Can one volatility-manage fixed-income portfolios?", SSRN Working
    Paper 7526798 (Date Written: September 23, 2026). SSRN abstract
    RETRIEVED 2026-10-22 and saved at
    docs/literature/kodithyala_rebonato_2026_abstract.html; the PDF
    itself could NOT be downloaded (anonymous Delivery.cfm returns a
    JavaScript challenge page -- see docs/literature/DOWNLOAD_LOG.md).
    Abstract claims (verbatim substance): changes in implied Treasury
    volatility contain short-horizon information about Treasury
    returns, usable out-of-sample across the yield curve; the authors
    adapt/extend Moreira & Muir's (2017) volatility-managed portfolio
    construction to US fixed income, recover the positive alpha found
    in equities, and find volatility-managed Sharpe ratios
    significantly higher than buy-and-hold for EVERY maturity; much
    lower leverage than the equity version, strictly no-peek-ahead,
    no severe drawdowns, survives realistic and conservative
    transaction costs. Keywords: Volatility-managed Portfolios, US
    Treasuries, MOVE Index, Equity Exposure Hedging.
    Sample/mechanics as reported by the QuantSeeker post: the paper
    studies CHANGES in the MOVE Index against constant-maturity
    zero-coupon Treasury portfolios, Apr 1988 - May 2026: increases in
    implied bond volatility predict LOWER next-day Treasury returns,
    decreases predict higher returns; the effect is strongest for
    large changes and negative across maturities (weaker at the
    long end).
  - This is NOT an exact replication of the paper (the post says so
    itself): the post replaces MOVE with VXTLT (Cboe's TLT-options
    implied-vol index) and the paper's Treasury portfolios with TLT,
    and uses only the risk-reduction side of the signal. We replicate
    THE POST (execution variant (a), below), plus a labeled MOVE
    variant that moves back toward the paper's original index.
  - RULE (verbatim from the post):
      Base: 60% SPY / 40% TLT, rebalanced monthly.
      Daily signal: dVXTLT_t = VXTLT_t - VXTLT_{t-1};
        z_t = (dVXTLT_t - mu_{t-1}) / sigma_{t-1}, where mu/sigma are
        the EXPANDING mean/SD of daily dVXTLT estimated using ONLY
        information through t-1; first 252 trading days are burn-in.
      When z_t > c for c in {1, 1.5, 2}: the TLT sleeve moves to cash
        for the next session; otherwise it holds TLT.
      Cash earns DTB3 - 50bp, floored at 0. Cost: 2.5bp per TLT
        transaction. No leverage, no shorting.
      Three execution variants in the post: (a) close-signal,
        close-to-close (research version, "not strictly tradable" --
        the signal uses the official close); (b) close-signal, next-day
        open-to-close (tradable; overnight TLT exposure retained);
        (c) 15:45 ET intraday signal, close-to-close (needs 5-min
        VXTLT, May 2020+ only). WE BUILD (a): signal at close t sets
        the bond sleeve for session t+1 (full close-to-close return).
  - CLAIMED (post, variant (a), Dec 2013 - Sep 2026, net of costs):
      baseline 60/40: CAGR 8.99%, Sharpe 0.68, MaxDD about -27%.
      c=1: CAGR 10.40%, Sharpe 0.80, MaxDD about -25%.
      Variant (b), c=2: CAGR 10.55%, Sharpe 0.82 (gain concentrated
      in 2020 -- disclosed in the post). Variant (c), c=1 (May 2020+):
      CAGR 6.84% -> 8.54%, Sharpe 0.36 -> 0.50, MaxDD -27% -> -25%.
      All 9 threshold x execution overlays beat their baseline on
      CAGR, Sharpe AND MaxDD net of costs.
  - OUR DEVIATIONS (all labeled):
    D1 VXTLT source: official Cboe index-history CSV (2004-01-02 ->),
       not FirstRate Data (the post's vendor) and not Yahoo (Yahoo
       serves only 1d/5d windows for ^VXTLT via yfinance -- verified
       2026-10-22). Values are the same Cboe index.
    D2 Estimation anchor: the post's data start is not stated, but its
       Dec 2013 evaluation start after a 252d burn-in implies data
       from about Dec 2012. We anchor VXTLT estimation at the first
       obs on/after 2012-12-01 (2012-12-03); the first z (and the
       evaluation start for all VXTLT modes + the control) is
       2013-12-04. Using the full Cboe history (from 2004) would give
       different z-scores; run_validation() prints that variant as a
       sensitivity (it is NOT a mode).
    D3 Prices: Yahoo adjusted closes for SPY/TLT (total return). The
       post uses FirstRate Data prices; dividend treatment is not
       stated. Adjusted closes are the repo convention.
    D4 Cash accrual: (DTB3/100 - 0.005) floored at 0, accrued at
       annual/252 per trading day, DTB3 forward-filled over weekends/
       holidays (FRED DTB3 is a business-day series). The post does
       not state the day-count; /252 is our convention.
    D5 Costs: 2.5bp charged on the bond sleeve's value at each
       exposure toggle (TLT->cash or cash->TLT), i.e. 5bp of the
       sleeve per round trip. Monthly rebalances are NOT charged
       (the post states the 2.5bp "for each TLT transaction" in the
       overlay context; whether its monthly rebalances were charged
       is unstated). Consecutive signal days are ONE episode (no
       daily re-charge).
    D6 sigma uses the sample SD (ddof=1); the post does not specify.
    D7 MOVE modes (LABELED DEVIATION): ^MOVE in place of VXTLT, same
       rule/thresholds. MOVE is the PAPER's original index but NOT the
       post's instrument: it is a yield-vol index across 2y/5y/10y/30y
       Treasuries, not a TLT-options index, and TLT is the long end
       where the paper's effect is weakest. Yahoo's ^MOVE history
       starts 2002-11-12 (the index itself: 1988), so MOVE modes
       evaluate from Nov 2003 (after burn-in) -- the longer-history
       look the dossier asked for, still 15 years short of the
       paper's 1988 start.
    D8 Sharpe: ours is the daily excess-over-DTB3 Sharpe x sqrt(252);
       the post's Sharpe convention is unstated. run_validation()
       also prints the total-return (rf=0) Sharpe for comparison.
  - VALIDATION: see WHERE TO FIND RESULTS (filled from our run).
  - PROMOTION (2026-10-22, at Maulin's direction -- the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_vxtlt_overlay.py to this root
    file. Promotion changes are plumbing only -- no rule, threshold,
    universe, or cadence changes; the strategy is DAILY by design and
    variant (a)'s close-signal -> next-session timing is preserved
    EXACTLY (no silent lag changes):
    (1) SELF_LOADING + DATA_SOURCES declared; the strategy self-loads
        data/vxtlt_overlay_cache.csv via ensure_cache (registration
        "vxtlt_overlay_cache.csv" -> data/pull_vxtlt_overlay.py was
        already in data/ensure_cache.py from the sandbox build) and
        ignores the runner's panel.
    (2) from_registry / __init__ copy the registry dict (.copy(),
        incl. the nested tickers dict) -- the sandbox aliased it.
    (3) RUNNER ENCODING: the sandbox returned only its own equity
        (OverlayResults.equity). The root file additionally returns
        B and X so the runner's (B.shift(1) * (X - 1)).sum(axis=1)
        accounting reproduces the standalone equity EXACTLY (asserted
        in tests/test_vxtlt_overlay.py): B holds the EFFECTIVE
        decision-date weights (drifted 60/40 values after each close's
        month-end rebalance, bond sleeve split TLT vs the DTB3 cash
        column by the NEXT session's signal state), and X carries the
        2.5bp toggle cost (D5) inside the held bond asset's gross
        relative on toggle days (X = (1 - cost) * (1 + r_asset) that
        day), because the engine charges the cost on the sleeve's
        principal, which a pure weights encoding cannot express.
        X["DTB3"] is the synthetic cash gross relative
        (1 + floored (DTB3 - 50bp)/252 accrual), not a price ratio of
        the rate series. Standalone equity/returns are unchanged.

ALGORITHM INTUITION:
  The LEVEL of bond volatility is a poor timer (vol-managed bond
  portfolios historically disappoint); the CHANGE is the signal. A
  large one-day jump in implied Treasury vol marks a rates shock --
  dealers re-hedging, duration supply hitting a thin market -- and
  the post/paper find the following day's Treasury returns are
  systematically poor: the shock is not fully priced in one session.
  The overlay does not forecast stocks or rates direction; it simply
  steps the 40% bond sleeve aside for one session after an unusually
  large vol spike and steps back in when the spike signal clears.
  The bet: one-day continuation of poor Treasury returns after
  extreme dVXTLT days is large enough, on the ~40% sleeve, to move
  whole-portfolio Sharpe by ~0.1.

WHEN IT WORKS:
  Stressed bond-market episodes with multi-day aftershocks: 2020
  (COVID rates dislocation) and 2022 (inflation-shock repricing) are
  the post's named contributors; a vol spike that unfolds over
  several sessions gives the one-day rule repeated chances to be in
  cash on the bad days. Clustered, grinding bond selloffs (not
  one-day air pockets) are the friendly regime.

WHEN IT DOESN'T:
  One-day V-shaped vol spikes that fully reverse overnight: the rule
  is in cash for exactly the rebound session and pays 5bp of sleeve
  per round trip for the privilege. Calm rates regimes: the signal
  rarely fires, so the overlay is just the 60/40 minus occasional
  whipsaw costs. Stock-driven crashes where Treasuries rally (the
  classic flight-to-quality the post flags as the surprising case):
  a VXTLT spike during an equity panic can coincide with STRONG
  next-day TLT returns, and the overlay forgoes the hedge exactly
  when the 60/40 needs it.

PAPER-UNIQUE ITEMS:
  - The signal is the z-scored daily CHANGE in implied bond vol,
    standardized against its own expanding history -- not the vol
    level (cf. strategy_vixmanaged.py / the Schwarz vol work, which
    scale EQUITY exposure on VIX levels). No other library strategy
    gates a bond sleeve on d(implied vol).
  - One-day holding logic: the position is re-decided every close;
    there is no state beyond yesterday's z.
  - Only the risk-reduction side is used: the paper also ADDS
    Treasury exposure after large vol declines; the post (and we)
    deliberately stay unlevered and never exceed 40% TLT.
  - The host is a plain 60/40 and only its bond sleeve moves; the
    equity leg is never touched.

DRAWDOWN ANATOMY (OBSERVED in our run, 2026-10-22; claim window
  2013-12-04 -> 2026-09-30 unless noted):
  - The worst drawdown for BOTH the control and every overlay is the
    2022 rates bear, not 2020: peak 2021-12-27 -> trough Oct 2022,
    control -27.65% (trough 2022-10-20, recovered 2024-09-12) vs
    vxtlt_c1 -25.24% (trough 2022-10-14, recovered 2024-06-04).
    Mechanism: 2022 was a grinding, clustered bond selloff -- repeated
    dVXTLT spikes kept the sleeve in cash on 14% of 2022 days,
    shaving 2.4pp off the trough and pulling recovery ~3 months
    earlier. This is the friendly regime working as designed.
    [observed]
  - 2020 COVID: the 60/40's portfolio drawdown was comparatively
    shallow (TLT first rallied), so 2020 does not appear among the
    top-3 drawdown episodes for either control or overlay -- yet
    2020 is c1's best sub-period (CAGR 23.14% vs control 18.67%):
    the sleeve was in cash on 34% of Feb-Apr 2020 days, dodging
    TLT's mid-March liquidity-crisis air pocket (worst TLT days of
    the whole window: 2020-03-17 -6.67%, 03-18 -5.64%, 03-10 -5.13%).
    Mechanism: the gain is bond-sleeve crash avoidance inside a
    portfolio whose equity leg drove the headline drawdown. [observed]
  - Signal quality, direct: across the claim window, TLT's mean daily
    return on the 329 days c1 sat in cash was -0.146%, vs +0.024% on
    held days. The z-gate is selecting genuinely bad TLT days, not
    merely cutting volatility exposure. [observed]
  - Second episode: Dec 2024 -> Apr 2025 (tariff shock): control
    -12.74% (peak 2024-12-06 -> trough 2025-04-08) vs c1 -11.04%,
    recovered ~1 week earlier. Same mechanism, smaller dose. [observed]
  - MOVE modes (labeled): on their own 2003-2026 window the worst
    episode is the GFC (control peak 2007-12-06 -> trough 2009-03-09,
    -31.40%); move_c1 made it WORSE (-32.61% full-window MaxDD) --
    during an equity-led crisis with flight-to-quality, stepping out
    of TLT after vol spikes forgoes the hedge. Consistent with the
    WHEN IT DOESN'T case. [observed]

WHERE TO FIND RESULTS:
  - Root file: strategy_vxtlt_overlay.py (this file); run it
    standalone for the full validation printout. Sandbox build
    retained as the build record:
    research/sandbox/sandbox_strategy_vxtlt_overlay.py (standalone
    numbers identical -- promotion was plumbing only, see SOURCE).
  - Spec: docs/specs/strategy_vxtlt_overlay.md. CI test:
    tests/test_vxtlt_overlay.py.
  - Paper map: strategy_vxtlt_overlay / the 7 mode names in
    data/paper_algorithm_map.csv (key on the name, NOT the row
    number). NOTE: the paper-map rows, the regenerated
    docs/PAPER_ALGORITHM_MAP.md, the README mode count, and the
    research/sandbox/PROMOTED.md entry are shared-file updates made
    by the coordinator at promotion commit time -- they are NOT part
    of this file.
  - Data: data/vxtlt_overlay_cache.csv via data/ensure_cache.py
    (builder data/pull_vxtlt_overlay.py: Yahoo SPY/TLT/^MOVE + Cboe
    VXTLT + FRED DTB3; the CSV itself is gitignored, the builder is
    the committed artifact).
  - Literature: docs/literature/web/quantseeker-vxtlt-overlay/
    (source.md claims ledger + page-text.md full post text). The
    underlying SSRN paper's abstract is saved at
    docs/literature/kodithyala_rebonato_2026_abstract.html; its PDF
    was NOT downloadable (see docs/literature/DOWNLOAD_LOG.md,
    2026-10-22 entry).
  - Our numbers (run 2026-10-22; Sharpe = daily excess over DTB3,
    D8; costs 2.5bp/toggle, D5):
    CLAIM WINDOW 2013-12-04 -> 2026-09-30 (post: Dec 2013 - Sep 2026):
      vx6040_control  8.82% / 0.67 / -27.65%   (claimed 8.99 / 0.68 / ~-27)
      vxtlt_c1       10.20% / 0.78 / -25.24%   (claimed 10.40 / 0.80 / ~-25)
      vxtlt_c15       9.65% / 0.74 / -26.24%   (no per-cell claim printed)
      vxtlt_c2        9.79% / 0.74 / -25.48%   (variant (b) c=2 claimed
                                                 10.55 / 0.82 -- different
                                                 execution, reference only)
      c=1 deltas vs control: CAGR +1.38pp (claimed +1.41pp), Sharpe
      +0.12 (claimed +0.12), MaxDD +2.41pp (claimed ~+2pp). ALL THREE
      thresholds beat the control on CAGR, Sharpe AND MaxDD -- the
      post's "all variants beat baseline" claim holds for variant (a).
      Switches: c1 544 toggles (bond sleeve in cash 10.2% of days);
      zero-cost c1 would be 10.67% / 0.82 -- costs drag ~0.47pp/yr.
    FULL WINDOW 2013-12-04 -> 2026-10-22: control 8.96% / 0.68 /
      -27.65%; c1 10.33% / 0.79 / -25.24%; c15 9.79% / 0.75 / -26.24%;
      c2 9.93% / 0.76 / -25.48%.
    RUNNER VALIDATION (run_all_strategies.py --strategy
      strategy_vxtlt_overlay, 2026-10-22, exit 0, all 7 modes OK,
      0 omitted): runner reproduces standalone CAGR and MaxDD
      EXACTLY on every mode (full window: control 8.96% / -27.65%,
      c1 10.33% / -25.24%, c15 9.79% / -26.24%, c2 9.93% / -25.48%;
      MOVE window: c1 7.59% / -32.61%, c15 8.12% / -31.52%,
      c2 8.51% / -27.57%). Runner Sharpe prints (0.84 / 0.96 /
      0.91 / 0.92; MOVE 0.70 / 0.75 / 0.79) use the runner's
      total-return Sharpe convention, not the standalone
      excess-over-DTB3 Sharpe — disclosed, not a discrepancy.
    SUB-PERIODS (control -> c1, CAGR): 2013-2019 10.77% -> 11.61%;
      2020 18.67% -> 23.14%; 2021-2022 -5.90% -> -3.83%; 2023-2026
      11.48% -> 12.52%. The variant-(a) edge is NOT only 2020: c1
      beats the control in all four sub-periods (the post's
      2020-concentration caveat was about variant (b)).
    SENSITIVITY (D2): z-scores from the FULL Cboe history (2004 ->),
      claim window: c1 9.73% / 0.74 / -25.15%, c15 9.76% / 0.74,
      c2 9.67% / 0.74 -- still beats the control on all three
      metrics, but the c1 edge roughly halves (Sharpe delta +0.07
      vs +0.12). The headline is somewhat sensitive to the
      estimation anchor; the direction is not.
    MOVE MODES (LABELED DEVIATION D7) -- DO NOT REPLICATE:
      Own window 2003-11-13 -> 2026-10-22 vs same-window control
      (8.35% / 0.64 / -31.40%): move_c1 7.59% / 0.57 / -32.61%
      (WORSE on all three), move_c15 8.12% / 0.62 / -31.52% (worse),
      move_c2 8.51% / 0.65 / -27.57% (return ~control, MaxDD +3.84pp
      better). On the Dec-2013+ claim window: c1 7.56% / 0.56 and
      c15 8.44% / 0.63 both UNDERPERFORM the 8.82% / 0.67 control;
      c2 8.85% / 0.67 matches it with MaxDD -23.75%. Mechanism:
      dMOVE is a yield-vol blend across 2y-30y; the paper's effect
      lives in constant-maturity Treasury portfolios and is weakest
      at the long end (TLT) -- swapping VXTLT (TLT-options vol) for
      MOVE breaks the instrument match that makes the post's
      version work. The MOVE gate at c=2 is a drawdown reducer,
      not a return enhancer, on this host.
  - VERDICT (2026-10-22): VALIDATED for the post's VXTLT variant (a)
    -- ours vs claimed deltas match to ~0.03pp CAGR / 0.00 Sharpe,
    all thresholds beat the control on all three metrics, and the
    mechanism diagnostic (TLT -0.146%/day on cash days vs +0.024%
    on held days) confirms the signal selects bad bond days.
    The labeled MOVE variant is MIXED/NEGATIVE (kept as the
    documented deviation the dossier asked for; NOT evidence
    against the paper, whose portfolios are not TLT). Caveat:
    variant (a) is the post's research execution (signal and trade
    at the same close); the tradable variants (b)/(c) were not
    built (no open/intraday VXTLT data in the repo).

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

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from taa_common.metrics import perf_stats  # noqa: E402

ensure_cache("vxtlt_overlay_cache.csv")

DATA_DIR = os.path.join(REPO_ROOT, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# single cache CSV data/vxtlt_overlay_cache.csv (builder
# data/pull_vxtlt_overlay.py, registered in data/ensure_cache.py:
# SPY/TLT/^MOVE from Yahoo, VXTLT from Cboe's official index-history
# CSV, DTB3 from FRED). SELF_LOADING (declare-then-use exempt); the
# runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["vxtlt_overlay_cache.csv"],
}

# --------------------------------------------------------------------------
# Rule parameters (from the post; see SOURCE)
# --------------------------------------------------------------------------
BURN_IN = 252  # trading days of dVXTLT before the first z
COST_PER_TLT_TXN = 0.00025  # 2.5bp per TLT transaction (on the sleeve)
CASH_SPREAD = 0.005  # cash earns DTB3 - 50bp, floored at 0
W_EQUITY = 0.60
W_BOND = 0.40
VXTLT_EST_START = "2012-12-01"  # D2: estimation anchor for VXTLT modes
CLAIM_END = "2026-09-30"  # post's sample end (Dec 2013 - Sep 2026)


# ============================================================
# MODE REGISTRY
# ============================================================
VXTLT_MODE_REGISTRY = {
    "vx6040_control": {
        "label": "Control: plain 60/40 SPY/TLT, monthly rebalance, no overlay (the claim is relative to this)",
        "vol_index": "^VXTLT",
        "threshold": None,
        "est_start": VXTLT_EST_START,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^VXTLT", "cash": "DTB3"},
        "citation": "QuantSeeker (2026-10-04) baseline: CAGR 8.99%, Sharpe 0.68, MaxDD ~-27% (Dec 2013 - Sep 2026).",
    },
    "vxtlt_c1": {
        "label": "VXTLT overlay, z > 1.0: TLT sleeve to cash next session",
        "vol_index": "^VXTLT",
        "threshold": 1.0,
        "est_start": VXTLT_EST_START,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^VXTLT", "cash": "DTB3"},
        "citation": "QuantSeeker (2026-10-04) variant (a), c=1: CAGR "
        "10.40%, Sharpe 0.80, MaxDD ~-25% vs 8.99%/0.68/~-27% "
        "baseline (Dec 2013 - Sep 2026, net of costs).",
    },
    "vxtlt_c15": {
        "label": "VXTLT overlay, z > 1.5: TLT sleeve to cash next session",
        "vol_index": "^VXTLT",
        "threshold": 1.5,
        "est_start": VXTLT_EST_START,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^VXTLT", "cash": "DTB3"},
        "citation": "QuantSeeker (2026-10-04) variant (a), c=1.5: one of "
        "the 9 overlays reported to beat baseline on CAGR, "
        "Sharpe and MaxDD (no per-threshold numbers printed "
        "for (a) c=1.5 in the free text).",
    },
    "vxtlt_c2": {
        "label": "VXTLT overlay, z > 2.0: TLT sleeve to cash next session",
        "vol_index": "^VXTLT",
        "threshold": 2.0,
        "est_start": VXTLT_EST_START,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^VXTLT", "cash": "DTB3"},
        "citation": "QuantSeeker (2026-10-04) variant (a), c=2 (variant "
        "(b) c=2 printed: CAGR 10.55%, Sharpe 0.82 -- "
        "different execution, reference only).",
    },
    "move_c1": {
        "label": "LABELED DEVIATION (D7): ^MOVE overlay, z > 1.0, longer history (paper's original index, not VXTLT)",
        "vol_index": "^MOVE",
        "threshold": 1.0,
        "est_start": None,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^MOVE", "cash": "DTB3"},
        "citation": "Deviation from the post: Kodithyala & Rebonato "
        "(2026) study dMOVE (Apr 1988 - May 2026). Yahoo "
        "^MOVE starts 2002-11-12; modes evaluate from the "
        "first post-burn-in z (Nov 2003).",
    },
    "move_c15": {
        "label": "LABELED DEVIATION (D7): ^MOVE overlay, z > 1.5, longer history (paper's original index, not VXTLT)",
        "vol_index": "^MOVE",
        "threshold": 1.5,
        "est_start": None,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^MOVE", "cash": "DTB3"},
        "citation": "Deviation from the post: see move_c1.",
    },
    "move_c2": {
        "label": "LABELED DEVIATION (D7): ^MOVE overlay, z > 2.0, longer history (paper's original index, not VXTLT)",
        "vol_index": "^MOVE",
        "threshold": 2.0,
        "est_start": None,
        "tickers": {"equity": "SPY", "bond": "TLT", "vol_index": "^MOVE", "cash": "DTB3"},
        "citation": "Deviation from the post: see move_c1.",
    },
}

MODE_REGISTRY = VXTLT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VxtltOverlay": ["vx6040_control", "vxtlt_c1", "vxtlt_c15", "vxtlt_c2", "move_c1", "move_c15", "move_c2"]}


# ============================================================
# DATA + SIGNAL
# ============================================================
_PANEL_CACHE = None


def _get_panel() -> pd.DataFrame:
    """Daily panel from data/vxtlt_overlay_cache.csv: SPY, TLT (Yahoo
    adjusted closes), VXTLT (Cboe), MOVE (Yahoo ^MOVE), DTB3 (FRED, %).
    Index normalized to datetime64[ns], tz-naive (repo convention)."""
    global _PANEL_CACHE
    if _PANEL_CACHE is not None:
        return _PANEL_CACHE
    px = pd.read_csv(os.path.join(DATA_DIR, "vxtlt_overlay_cache.csv"), parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    px = px[~px.index.duplicated(keep="first")]
    for col in ("VXTLT", "MOVE", "DTB3"):
        px[col] = px[col].ffill()
    _PANEL_CACHE = px
    return px


def _zscores(vol: pd.Series) -> pd.Series:
    """z_t = (dVOL_t - mu_{t-1}) / sigma_{t-1}; mu/sigma are the
    EXPANDING mean/SD of daily changes estimated through t-1 ONLY
    (the .shift(1) is the no-lookahead guarantee), sample SD (ddof=1,
    D6). NaN until BURN_IN changes have been observed through t-1."""
    delta = vol.diff()
    mu = delta.expanding().mean().shift(1)
    sd = delta.expanding().std(ddof=1).shift(1)
    cnt = delta.expanding().count().shift(1)
    z = (delta - mu) / sd
    z[cnt < BURN_IN] = np.nan
    return z


# ============================================================
# BACKTEST ENGINE (variant (a): close signal -> next session)
# ============================================================
@dataclass
class OverlayResults:
    equity: pd.Series  # daily equity, starts at 1.0 on eval start
    returns: pd.Series  # daily portfolio returns
    in_cash: pd.Series  # True on days the bond sleeve held cash
    z: pd.Series  # z-scores on the trading calendar
    n_switches: int = 0  # exposure toggles (each charged 2.5bp, D5)
    mode: str = ""
    # Runner encoding (promotion, see SOURCE note (3)): B = effective
    # decision-date weights over [SPY, TLT, DTB3(cash)]; X = gross
    # relatives with the toggle cost folded into the held bond asset
    # on toggle days. (B.shift(1) * (X - 1)).sum(axis=1) reproduces
    # `returns` exactly.
    B: pd.DataFrame = None
    X: pd.DataFrame = None


def _run_overlay(panel: pd.DataFrame, vol_col: str, threshold, est_start=None, cost=COST_PER_TLT_TXN) -> OverlayResults:
    cal = panel.index
    vol = panel[vol_col]
    if est_start is not None:
        vol = vol.loc[vol.index >= pd.Timestamp(est_start)]
    z = _zscores(vol).reindex(cal)
    eval_start = z.first_valid_index()
    if eval_start is None:
        raise ValueError(f"No valid z for {vol_col} (burn-in never met)")

    px = panel.loc[eval_start:]
    z = z.loc[eval_start:]
    active = (z > threshold).fillna(False).astype(bool) if threshold is not None else pd.Series(False, index=px.index)
    # Exposure for session s is decided by the signal at close s-1:
    in_cash = active.shift(1, fill_value=False).astype(bool)
    in_cash.iloc[0] = False

    r_spy = px["SPY"].pct_change(fill_method=None).fillna(0.0)
    r_tlt = px["TLT"].pct_change(fill_method=None).fillna(0.0)
    cash_daily = (px["DTB3"] / 100.0 - CASH_SPREAD).clip(lower=0.0) / 252.0

    idx = px.index
    is_month_end = pd.Series(
        [idx[i].to_period("M") != idx[i + 1].to_period("M") for i in range(len(idx) - 1)] + [False], index=idx
    )

    spy_v, bond_v = W_EQUITY, W_BOND
    eq = np.empty(len(idx))
    eq[0] = 1.0
    prev_cash = False
    n_switches = 0
    # Runner encoding state: B_rows[i] = decision-date weights at the
    # close of day i (post month-end rebalance, bond sleeve assigned to
    # the asset the NEXT session will hold); toggle_days records
    # (day_i, held-asset column) for the X cost fold-in.
    B_rows = np.zeros((len(idx), 3))
    toggle_days = []

    def _b_row(i, sv, bv):
        total = sv + bv
        nxt_cash = bool(in_cash.iloc[i + 1]) if i + 1 < len(idx) else bool(in_cash.iloc[i])
        row = [sv / total, 0.0, 0.0]
        row[2 if nxt_cash else 1] = bv / total
        return row

    B_rows[0] = _b_row(0, spy_v, bond_v)
    for i in range(1, len(idx)):
        cash_today = bool(in_cash.iloc[i])
        if cash_today != prev_cash:
            bond_v *= 1.0 - cost  # transaction at the prior close
            n_switches += 1
            toggle_days.append((i, "DTB3" if cash_today else "TLT"))
            prev_cash = cash_today
        spy_v *= 1.0 + r_spy.iloc[i]
        bond_v *= 1.0 + (cash_daily.iloc[i] if cash_today else r_tlt.iloc[i])
        eq[i] = spy_v + bond_v
        if is_month_end.iloc[i] and i < len(idx) - 1:
            total = spy_v + bond_v
            spy_v, bond_v = W_EQUITY * total, W_BOND * total
        B_rows[i] = _b_row(i, spy_v, bond_v)
    equity = pd.Series(eq, index=idx, name="equity")
    returns = equity.pct_change(fill_method=None).fillna(0.0)
    # Lookahead self-check: the cash held on day i must equal the
    # signal state at close i-1, exactly (no same-day signal use).
    assert (in_cash.iloc[1:].to_numpy() == active.iloc[:-1].to_numpy()).all(), (
        "in_cash is not the 1-day lag of the signal -- LOOKAHEAD"
    )

    # Runner encoding (promotion note (3)): gross relatives from the
    # same return series the engine traded on; the 2.5bp toggle cost
    # is folded into the held bond asset's gross relative on toggle
    # days so runner accounting reproduces the engine equity exactly.
    B = pd.DataFrame(B_rows, index=idx, columns=["SPY", "TLT", "DTB3"])
    X = pd.DataFrame({"SPY": 1.0 + r_spy, "TLT": 1.0 + r_tlt, "DTB3": 1.0 + cash_daily}, index=idx)
    for _i, _col in toggle_days:
        X.iloc[_i, X.columns.get_loc(_col)] *= 1.0 - cost
    return OverlayResults(
        equity=equity, returns=returns, in_cash=in_cash.astype(bool), z=z, n_switches=n_switches, B=B, X=X
    )


def _stats(equity: pd.Series, panel: pd.DataFrame) -> dict:
    r = equity.pct_change(fill_method=None).dropna()
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    rf_d = panel["DTB3"].reindex(r.index).ffill() / 100.0 / 252.0
    ex = r - rf_d.fillna(0.0)
    # PAPER-CONVENTION: excess over cash, not library canonical
    sharpe = float(ex.mean() / ex.std() * np.sqrt(252)) if ex.std() > 0 else np.nan
    return {
        "cagr": s["CAGR"],
        "sharpe": sharpe,
        "sharpe_total": s["Sharpe"],
        "vol": s["Vol"],
        "maxdd": s["MaxDD"],
        "start": equity.index[0],
        "end": equity.index[-1],
    }


def _window(equity: pd.Series, start=None, end=None) -> pd.Series:
    eq = equity
    if start is not None:
        eq = eq.loc[eq.index >= pd.Timestamp(start)]
    if end is not None:
        eq = eq.loc[eq.index <= pd.Timestamp(end)]
    return eq / eq.iloc[0]


# ============================================================
# STRATEGY CLASS
# ============================================================
class VxtltOverlay(Algo):
    """Delta-VXTLT (or labeled Delta-MOVE) gate on the 60/40 bond sleeve."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # cache via ensure_cache (see DATA_SOURCES). PIT_MANAGED_UNIVERSE
    # retained from the sandbox build (the evaluation window is managed
    # by the strategy's own burn-in, not the common panel period).
    SELF_LOADING = True
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, vol_index="^VXTLT", threshold=1.0, est_start=VXTLT_EST_START, mode="vxtlt_c1", **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.vol_index = vol_index
        self.threshold = threshold
        self.est_start = est_start
        self.mode = mode
        cfg = VXTLT_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        self.config = cfg
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VxtltOverlay":
        key = mode if mode in VXTLT_MODE_REGISTRY else mode.lower()
        if key not in VXTLT_MODE_REGISTRY:
            raise ValueError(f"Unknown vxtlt overlay mode: {mode}")
        cfg = VXTLT_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return VxtltOverlay(
            vol_index=cfg["vol_index"], threshold=cfg["threshold"], est_start=cfg["est_start"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> OverlayResults:
        panel = _get_panel()
        col = "VXTLT" if self.vol_index == "^VXTLT" else "MOVE"
        res = _run_overlay(panel, col, self.threshold, est_start=self.est_start)
        res.mode = self.mode
        return res


__all__ = ["VxtltOverlay", "VXTLT_MODE_REGISTRY", "MODE_REGISTRY", "OverlayResults", "run_validation"]


# ============================================================
# VALIDATION
# ============================================================
def run_validation() -> dict:
    panel = _get_panel()
    out = {}
    runs = {}
    for mode in VXTLT_MODE_REGISTRY:
        runs[mode] = VxtltOverlay.from_registry(mode).run()
        runs[mode + "_full"] = _stats(runs[mode].equity, panel)

    print("=" * 78)
    print("Delta-VXTLT 60/40 overlay -- validation")
    print(
        "Post claims (variant (a), Dec 2013 - Sep 2026, net of costs): "
        "baseline 8.99% / 0.68 / ~-27%; c=1 10.40% / 0.80 / ~-25%"
    )
    print("=" * 78)

    print("\n--- CLAIM WINDOW (ours: eval start -> 2026-09-30) ---")
    print(f"{'mode':<16} {'CAGR':>8} {'Sharpe':>7} {'Sh(tot)':>8} {'Vol':>7} {'MaxDD':>8} {'%cash':>6} {'switch':>7}")
    claim = {}
    for mode in ("vx6040_control", "vxtlt_c1", "vxtlt_c15", "vxtlt_c2"):
        eqw = _window(runs[mode].equity, end=CLAIM_END)
        s = _stats(eqw, panel)
        claim[mode] = s
        frac = float(runs[mode].in_cash.loc[:CLAIM_END].mean())
        print(
            f"{mode:<16} {s['cagr']:>+8.2%} {s['sharpe']:>7.2f} "
            f"{s['sharpe_total']:>8.2f} {s['vol']:>7.2%} "
            f"{s['maxdd']:>8.2%} {frac:>6.1%} "
            f"{runs[mode].n_switches:>7d}"
        )
    out["claim_window"] = claim

    print("\n--- FULL WINDOW (each mode's own eval start -> latest) ---")
    for mode in VXTLT_MODE_REGISTRY:
        s = runs[mode + "_full"]
        frac = float(runs[mode].in_cash.mean())
        print(
            f"{mode:<16} {s['start'].date()} -> {s['end'].date()}  "
            f"CAGR {s['cagr']:+.2%}  Sharpe {s['sharpe']:.2f} "
            f"(total {s['sharpe_total']:.2f})  MaxDD {s['maxdd']:.2%}  "
            f"%cash {frac:.1%}  switches {runs[mode].n_switches}"
        )

    print("\n--- MOVE modes on the claim window (Dec 2013+ slice) ---")
    vx_start = runs["vx6040_control"].equity.index[0]
    for mode in ("move_c1", "move_c15", "move_c2"):
        eqw = _window(runs[mode].equity, start=vx_start, end=CLAIM_END)
        s = _stats(eqw, panel)
        print(f"{mode:<16} CAGR {s['cagr']:+.2%}  Sharpe {s['sharpe']:.2f} MaxDD {s['maxdd']:.2%}")

    print("\n--- MOVE modes vs a control on their OWN window (2003-11-13 -> latest) ---")
    mctl = _stats(_run_overlay(panel, "MOVE", None).equity, panel)
    print(f"  control (MOVE window): CAGR {mctl['cagr']:+.2%}  Sharpe {mctl['sharpe']:.2f}  MaxDD {mctl['maxdd']:.2%}")
    for mode in ("move_c1", "move_c15", "move_c2"):
        s = runs[mode + "_full"]
        print(
            f"  {mode:<10} delta vs control: CAGR "
            f"{s['cagr'] - mctl['cagr']:+.2%}  Sharpe "
            f"{s['sharpe'] - mctl['sharpe']:+.2f}  MaxDD "
            f"{s['maxdd'] - mctl['maxdd']:+.2%}"
        )
    out["move_window_control"] = mctl

    print("\n--- MECHANISM: TLT return on vxtlt_c1 cash days vs held days (claim window) ---")
    r_tlt_all = panel["TLT"].pct_change(fill_method=None)
    ic1 = runs["vxtlt_c1"].in_cash.loc[:CLAIM_END]
    r_on = r_tlt_all.reindex(ic1.index)
    print(
        f"  cash days: n={int(ic1.sum())}, TLT mean "
        f"{r_on[ic1].mean():+.4%}/day; held days: TLT mean "
        f"{r_on[~ic1].mean():+.4%}/day"
    )

    print("\n--- SUB-PERIODS: control vs vxtlt_c1 (CAGR / Sharpe) ---")
    for a, b, lab in [
        ("2013-12-01", "2019-12-31", "2013-2019"),
        ("2020-01-01", "2020-12-31", "2020"),
        ("2021-01-01", "2022-12-31", "2021-2022"),
        ("2023-01-01", "2026-09-30", "2023-2026"),
    ]:
        row = []
        for mode in ("vx6040_control", "vxtlt_c1"):
            eqw = _window(runs[mode].equity, start=a, end=b)
            s = _stats(eqw, panel)
            row.append(f"{mode}: {s['cagr']:+.2%} / {s['sharpe']:.2f}")
        print(f"  {lab:<10} " + "   ".join(row))

    print("\n--- vxtlt_c1 days-in-cash by year ---")
    ic = runs["vxtlt_c1"].in_cash
    by_year = ic.groupby(ic.index.year).mean()
    print("  " + "  ".join(f"{y}: {v:.0%}" for y, v in by_year.items()))

    print("\n--- SENSITIVITY D2: VXTLT z from FULL Cboe history (2004 ->), claim window ---")
    for c, lab in [(1.0, "fullhist_c1"), (1.5, "fullhist_c15"), (2.0, "fullhist_c2")]:
        res = _run_overlay(panel, "VXTLT", c, est_start=None)
        eqw = _window(res.equity, start=vx_start, end=CLAIM_END)
        s = _stats(eqw, panel)
        print(f"  {lab:<14} CAGR {s['cagr']:+.2%}  Sharpe {s['sharpe']:.2f} MaxDD {s['maxdd']:.2%}")
        out[lab] = s

    print("\n--- SENSITIVITY: zero transaction costs, claim window ---")
    for c, lab in [(1.0, "vxtlt_c1"), (2.0, "vxtlt_c2")]:
        res = _run_overlay(panel, "VXTLT", c, est_start=VXTLT_EST_START, cost=0.0)
        eqw = _window(res.equity, end=CLAIM_END)
        s = _stats(eqw, panel)
        print(f"  {lab} (cost=0) CAGR {s['cagr']:+.2%}  Sharpe {s['sharpe']:.2f}  MaxDD {s['maxdd']:.2%}")

    ctl, c1 = claim["vx6040_control"], claim["vxtlt_c1"]
    beats = all(
        claim[m]["sharpe"] > ctl["sharpe"] and claim[m]["cagr"] > ctl["cagr"]
        for m in ("vxtlt_c1", "vxtlt_c15", "vxtlt_c2")
    )
    print("\n--- VERDICT INPUTS ---")
    print(
        f"  c=1 Sharpe delta vs control: {c1['sharpe'] - ctl['sharpe']:+.2f} "
        f"(claimed +0.12); CAGR delta: {c1['cagr'] - ctl['cagr']:+.2%} "
        f"(claimed +1.41pp); MaxDD delta: "
        f"{c1['maxdd'] - ctl['maxdd']:+.2%} (claimed ~+2pp)"
    )
    print(
        f"  all three VXTLT thresholds beat control on CAGR+Sharpe "
        f"in claim window: {beats} (post claims all 9 variants do)"
    )
    out["verdict_inputs"] = {
        "beats_all": beats,
        "c1_sharpe_delta": c1["sharpe"] - ctl["sharpe"],
        "c1_cagr_delta": c1["cagr"] - ctl["cagr"],
    }
    return out


# ============================================================
if __name__ == "__main__":
    _panel = _get_panel()
    print("Post (Dec 2013 - Sep 2026): baseline 8.99%/0.68/~-27%; variant (a) c=1 10.40%/0.80/~-25%.")
    for _mode in VXTLT_MODE_REGISTRY:
        _res = VxtltOverlay.from_registry(_mode).run()
        _s = _stats(_res.equity, _panel)
        print(
            f"{_mode}: {_s['start'].date()} -> {_s['end'].date()}  "
            f"CAGR {_s['cagr']:+.2%}  Sharpe {_s['sharpe']:.2f}  "
            f"MaxDD {_s['maxdd']:.2%}  %cash "
            f"{float(_res.in_cash.mean()):.1%}  "
            f"switches {_res.n_switches}"
        )
    print()
    run_validation()
